"""Song-level key estimation from chord sequences, validated on McGill Billboard.

Each song becomes four 12-bin pitch-class features (sums normalised to 1):
``tone`` (chord tones sounding), ``root`` (chord roots), ``first`` and ``last`` (root one-hots).
Consecutive identical chords are collapsed first, so both corpora count chord *changes*.

A model is a pair of 48-dim templates (major, minor) relative to the tonic. A song is scored
against all 24 rotations by Pearson correlation; the best rotation wins. ``margin`` = best minus
second-best score is the confidence.

Models compared: Krumhansl–Kessler and Temperley (tone block only), and ``learned``
(all four blocks, mean feature vectors of McGill songs per mode, 5-fold CV for evaluation).

Usage: ``uv run python -m hs.build.key_estimate`` (validate on McGill + estimate Chordonomicon)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from hs.build.parse_chords import Chord, parse_chordonomicon, parse_harte

PC_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
NOTE_PC = {n: i for i, n in enumerate(PC_NAMES)} | {
    "Db": 1, "D#": 3, "Gb": 6, "G#": 8, "A#": 10, "Cb": 11, "Fb": 4, "E#": 5, "B#": 0,
}  # fmt: skip

KK_MAJOR = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
KK_MINOR = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
TEMPERLEY_MAJOR = [
    0.748,
    0.060,
    0.488,
    0.082,
    0.670,
    0.460,
    0.096,
    0.715,
    0.104,
    0.366,
    0.057,
    0.400,
]
TEMPERLEY_MINOR = [
    0.712,
    0.084,
    0.474,
    0.618,
    0.049,
    0.460,
    0.105,
    0.747,
    0.404,
    0.067,
    0.133,
    0.330,
]

BLOCKS = ("tone", "root", "first", "last")
DATA = Path("data/interim")
# Margin below which a key is flagged low-confidence (keeps ~80% of McGill at ~91% tonic accuracy).
# Songs are flagged, never dropped: low confidence is more common in later decades and in
# metal/electronic/rap, so excluding them would bias trends (see docs/validation/key_estimation.md).
LOW_CONF_MARGIN = 0.387


# ---------------------------------------------------------------- features


def collapse(chords: list[Chord]) -> list[Chord]:
    out: list[Chord] = []
    for c in chords:
        if not out or c != out[-1]:
            out.append(c)
    return out


def features(chords: list[Chord], weights: list[float] | None = None) -> np.ndarray | None:
    """48-dim feature vector [tone|root|first|last], each block summing to 1. None if empty."""
    if weights is None:
        chords = collapse(chords)
        weights = [1.0] * len(chords)
    if not chords:
        return None
    tone, root = np.zeros(12), np.zeros(12)
    for c, w in zip(chords, weights, strict=True):
        for pc in c.pcs:
            tone[pc] += w
        root[c.root] += w
    first, last = np.zeros(12), np.zeros(12)
    first[chords[0].root] = 1
    last[chords[-1].root] = 1
    return np.concatenate([tone / tone.sum(), root / root.sum(), first, last])


def rotate(vec48: np.ndarray, k: int) -> np.ndarray:
    """Rotate each 12-bin block so that pitch class k moves to index 0."""
    return np.concatenate([np.roll(vec48[i * 12 : (i + 1) * 12], -k) for i in range(4)])


# ---------------------------------------------------------------- models


@dataclass
class KeyModel:
    name: str
    major: np.ndarray  # 48-dim template relative to tonic (NaN blocks are ignored)
    minor: np.ndarray
    block_weights: tuple[float, float, float, float] = (1.0, 0.0, 0.0, 0.0)

    def _mask_weights(self) -> np.ndarray:
        return np.repeat(np.array(self.block_weights), 12)

    def scores(self, X: np.ndarray) -> np.ndarray:
        """X: (n, 48) features -> (n, 24) scores; columns 0–11 major on tonic k, 12–23 minor."""
        w = self._mask_weights()
        keep = w > 0
        out = np.empty((len(X), 24))
        for mode_i, tmpl in enumerate((self.major, self.minor)):
            for k in range(12):
                # template for tonic k = template rotated forward by k in every block
                t = np.concatenate([np.roll(tmpl[i * 12 : (i + 1) * 12], k) for i in range(4)])
                out[:, mode_i * 12 + k] = _weighted_corr(X[:, keep], t[keep], w[keep])
        return out

    def predict(self, X: np.ndarray) -> pd.DataFrame:
        S = self.scores(X)
        order = np.argsort(-S, axis=1)
        best, second = order[:, 0], order[:, 1]
        rows = np.arange(len(X))
        return pd.DataFrame(
            {
                "est_tonic": best % 12,
                "est_mode": np.where(best < 12, "major", "minor"),
                "key_score": S[rows, best],
                "key_margin": S[rows, best] - S[rows, second],
            }
        )


def _weighted_corr(X: np.ndarray, t: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Weighted Pearson correlation of each row of X with template t."""
    w = w / w.sum()
    xm = X - (X * w).sum(axis=1, keepdims=True)
    tm = t - (t * w).sum()
    num = (xm * tm * w).sum(axis=1)
    den = np.sqrt((xm**2 * w).sum(axis=1) * (tm**2 * w).sum())
    return np.divide(num, den, out=np.zeros(len(X)), where=den > 0)


def _pad(tone12: list[float]) -> np.ndarray:
    return np.concatenate([np.asarray(tone12, float), np.zeros(36)])


KK = KeyModel("krumhansl_kessler", _pad(KK_MAJOR), _pad(KK_MINOR))
TEMPERLEY = KeyModel("temperley", _pad(TEMPERLEY_MAJOR), _pad(TEMPERLEY_MINOR))


def fit_learned(
    X: np.ndarray, tonic: np.ndarray, mode: np.ndarray, block_weights=(1.0, 1.0, 0.5, 0.5)
) -> KeyModel:
    """Templates = mean tonic-relative feature vector of training songs in each mode."""
    rel = np.stack([rotate(x, int(k)) for x, k in zip(X, tonic, strict=True)])
    major = rel[mode == "major"].mean(axis=0)
    minor = rel[mode == "minor"].mean(axis=0)
    return KeyModel("learned", major, minor, tuple(block_weights))


def _candidates(X: np.ndarray) -> np.ndarray:
    """(n, 48) -> (n, 24, 98): tonic-relative features in a major or minor slot + mode bias."""
    n = len(X)
    out = np.zeros((n, 24, 98))
    for k in range(12):
        rel = np.stack([rotate(x, k) for x in X])
        out[:, k, :48] = rel
        out[:, 12 + k, 48:96] = rel
    out[:, :12, 96] = 1.0
    out[:, 12:, 97] = 1.0
    return out


@dataclass
class LogitKeyModel:
    """Conditional logit over the 24 keys: score(key) = w · features rotated to that tonic.

    Learns how much each tonic-relative tone/root/first/last bin counts, so it can use
    'songs start and end on the tonic' cues that template correlation cannot.
    """

    w: np.ndarray
    name: str = "logit"

    def scores(self, X: np.ndarray) -> np.ndarray:
        return _candidates(X) @ self.w

    def predict(self, X: np.ndarray) -> pd.DataFrame:
        S = self.scores(X)
        P = np.exp(S - S.max(axis=1, keepdims=True))
        P /= P.sum(axis=1, keepdims=True)
        order = np.argsort(-P, axis=1)
        rows = np.arange(len(X))
        best, second = order[:, 0], order[:, 1]
        return pd.DataFrame(
            {
                "est_tonic": best % 12,
                "est_mode": np.where(best < 12, "major", "minor"),
                "key_score": P[rows, best],
                "key_margin": P[rows, best] - P[rows, second],
            }
        )


def fit_logit(X: np.ndarray, tonic: np.ndarray, mode: np.ndarray, l2: float = 1.0) -> LogitKeyModel:
    from scipy.optimize import minimize

    C = _candidates(X)
    y = tonic.astype(int) + np.where(mode == "minor", 12, 0)
    rows = np.arange(len(X))

    def loss(w):
        S = C @ w
        S -= S.max(axis=1, keepdims=True)
        P = np.exp(S)
        Z = P.sum(axis=1, keepdims=True)
        P /= Z
        nll = -(S[rows, y] - np.log(Z[:, 0])).sum() + 0.5 * l2 * (w @ w)
        grad = -(C[rows, y] - (P[:, :, None] * C).sum(axis=1)).sum(axis=0) + l2 * w
        return nll, grad

    res = minimize(loss, np.zeros(C.shape[2]), jac=True, method="L-BFGS-B")
    return LogitKeyModel(res.x)


# ---------------------------------------------------------------- McGill ground truth


def mcgill_truth(
    min_share: float = 2 / 3,
) -> tuple[pd.DataFrame, dict[int, list[Chord]], dict[int, list[float]]]:
    songs = pd.read_parquet(DATA / "mcgill_songs.parquet")
    songs = songs[songs["has_annotation"] & ~songs["is_duplicate"]].copy()
    ch = pd.read_parquet(DATA / "mcgill_chords.parquet")
    ch = ch[ch["id"].isin(songs["id"]) & ~ch["chord"].isin(["N", "X", "&pause"])].copy()
    ch["parsed"] = ch["chord"].map(parse_harte)
    ch["tonic_pc"] = ch["tonic"].map(NOTE_PC)

    seqs = {sid: list(g["parsed"]) for sid, g in ch.groupby("id")}
    durs = {sid: list(g["dur_s"].clip(lower=1e-3)) for sid, g in ch.groupby("id")}

    rows = []
    for sid, g in ch.groupby("id"):
        opening = int(g["tonic_pc"].iloc[0])
        main = int(g.groupby("tonic_pc")["dur_s"].sum().idxmax())
        on_tonic = g[g["parsed"].map(lambda c: c.root) == g["tonic_pc"]]["parsed"]
        n_maj = sum(c.triad in ("maj", "aug") for c in on_tonic)
        n_min = sum(c.triad in ("min", "dim") for c in on_tonic)
        share = n_maj / (n_maj + n_min) if n_maj + n_min else np.nan
        mode = "major" if share >= min_share else "minor" if share <= 1 - min_share else "ambiguous"
        rows.append(
            {"id": sid, "tonic_open": opening, "tonic_main": main, "mode": mode,
             "major_share": share, "modulates": g["tonic_pc"].nunique() > 1}
        )  # fmt: skip
    truth = songs[["id", "title", "artist", "chart_year"]].merge(pd.DataFrame(rows), on="id")
    return truth, seqs, durs


# ---------------------------------------------------------------- evaluation


def error_type(est_t: int, est_m: str, true_t: int, true_m: str) -> str:
    d = (est_t - true_t) % 12
    if d == 0:
        return "correct" if est_m == true_m or true_m == "ambiguous" else "parallel"
    if true_m == "major" and est_m == "minor" and d == 9:
        return "relative"
    if true_m == "minor" and est_m == "major" and d == 3:
        return "relative"
    if d in (5, 7) and (est_m == true_m or true_m == "ambiguous"):
        return "fifth"
    return "other"


MIREX_WEIGHT = {"correct": 1.0, "fifth": 0.5, "relative": 0.3, "parallel": 0.2, "other": 0.0}


def evaluate(pred: pd.DataFrame, truth: pd.DataFrame) -> dict:
    df = pd.concat([truth.reset_index(drop=True), pred.reset_index(drop=True)], axis=1)
    df["tonic_ok_main"] = df["est_tonic"] == df["tonic_main"]
    df["tonic_ok_either"] = df["tonic_ok_main"] | (df["est_tonic"] == df["tonic_open"])
    df["err"] = [
        error_type(a, b, c, d)
        for a, b, c, d in zip(
            df["est_tonic"], df["est_mode"], df["tonic_main"], df["mode"], strict=True
        )
    ]
    clear = df[df["mode"] != "ambiguous"]
    return {
        "n": len(df),
        "tonic_acc": round(df["tonic_ok_main"].mean(), 4),
        "tonic_acc_either": round(df["tonic_ok_either"].mean(), 4),
        "key_acc_clear_mode": round((clear["err"] == "correct").mean(), 4),
        "mirex_score_clear_mode": round(clear["err"].map(MIREX_WEIGHT).mean(), 4),
        "errors_clear_mode": clear["err"].value_counts().to_dict(),
        "tonic_acc_modulating": round(df.loc[df["modulates"], "tonic_ok_either"].mean(), 4),
        "tonic_acc_minor": round(clear.loc[clear["mode"] == "minor", "tonic_ok_main"].mean(), 4),
    }, df


def cross_validate(fitter, X, truth, folds=5, seed=0) -> pd.DataFrame:
    """Out-of-fold predictions. Trains only on clear-mode songs; predicts every song."""
    rng = np.random.default_rng(seed)
    fold = rng.integers(0, folds, len(X))
    clear = (truth["mode"] != "ambiguous").to_numpy()
    tonic, mode = truth["tonic_main"].to_numpy(), truth["mode"].to_numpy()
    preds = []
    for f in range(folds):
        tr = (fold != f) & clear
        p = fitter(X[tr], tonic[tr], mode[tr]).predict(X[fold == f])
        p.index = np.flatnonzero(fold == f)
        preds.append(p)
    return pd.concat(preds).sort_index()


def calibration(df: pd.DataFrame, keep=(1.0, 0.95, 0.9, 0.8, 0.7, 0.6, 0.5)) -> list[dict]:
    """Tonic accuracy when keeping only the most confident share of songs (by key_margin)."""
    out = []
    for k in keep:
        cut = df["key_margin"].quantile(1 - k) if k < 1 else -np.inf
        kept = df[df["key_margin"] >= cut]
        clear_ok = kept.loc[kept["mode"] != "ambiguous", "err"] == "correct"
        out.append(
            {"keep_share": k, "min_margin": None if k == 1 else round(float(cut), 4),
             "tonic_acc": round(kept["tonic_ok_main"].mean(), 4),
             "key_acc_clear": round(clear_ok.mean(), 4)}
        )  # fmt: skip
    return out


# ---------------------------------------------------------------- Chordonomicon


def chordonomicon_features() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    df = pd.read_parquet(DATA / "chordonomicon.parquet", columns=["id", "chords"])
    X = np.full((len(df), 48), np.nan)
    n = np.zeros(len(df), dtype=int)
    for i, s in enumerate(df["chords"]):
        cs = [c for t in s.split() if t[0] != "<" and (c := parse_chordonomicon(t)) is not None]
        f = features(cs)
        if f is not None:
            X[i] = f
            n[i] = len(collapse(cs))
    return df["id"].to_numpy(), X, n


def main() -> None:
    truth, seqs, durs = mcgill_truth()
    X = np.stack([features(seqs[i]) for i in truth["id"]])
    Xdur = np.stack([features(seqs[i], durs[i]) for i in truth["id"]])

    report: dict = {
        "mcgill_songs": len(truth),
        "mode_counts": truth["mode"].value_counts().to_dict(),
        "modulating": int(truth["modulates"].sum()),
    }
    results, evals = {}, {}
    for m in (KK, TEMPERLEY):  # fixed profiles: no training, so no CV needed
        results[m.name], evals[m.name] = evaluate(m.predict(X), truth)

    report["template_grid"] = {}
    for bw in [(1, 0, 0, 0), (1, 1, 0, 0), (1, 1, 0.5, 0.5)]:
        r, df = evaluate(
            cross_validate(lambda a, b, c, bw=bw: fit_learned(a, b, c, bw), X, truth), truth
        )
        report["template_grid"][str(bw)] = r["tonic_acc"]
        if r["tonic_acc"] > results.get("learned_template", {}).get("tonic_acc", -1):
            results["learned_template"], evals["learned_template"] = r, df
            results["learned_template"]["block_weights"] = bw

    report["logit_grid"] = {}
    best_l2 = None
    for l2 in (0.03, 0.1, 0.3, 1.0, 3.0):
        r, df = evaluate(
            cross_validate(lambda a, b, c, l2=l2: fit_logit(a, b, c, l2), X, truth), truth
        )
        report["logit_grid"][str(l2)] = r["tonic_acc"]
        if r["tonic_acc"] > results.get("learned_logit", {}).get("tonic_acc", -1):
            results["learned_logit"], evals["learned_logit"], best_l2 = r, df, l2
    results["learned_logit"]["l2"] = best_l2
    results["learned_logit_duration_weighted"], _ = evaluate(
        cross_validate(lambda a, b, c: fit_logit(a, b, c, best_l2), Xdur, truth), truth
    )
    report["models"] = results

    chosen = max(["krumhansl_kessler", "temperley", "learned_template", "learned_logit"],
                 key=lambda k: results[k]["tonic_acc"])  # fmt: skip
    report["chosen_model"] = chosen
    report["calibration_chosen_cv"] = calibration(evals[chosen])
    evals[chosen].to_parquet(DATA / "mcgill_key_eval.parquet", index=False)

    clear = (truth["mode"] != "ambiguous").to_numpy()
    tonic, mode = truth["tonic_main"].to_numpy(), truth["mode"].to_numpy()
    args = (X[clear], tonic[clear], mode[clear])
    if chosen == "learned_logit":
        final = fit_logit(*args, best_l2)
        np.savez(DATA / "key_model.npz", kind="logit", w=final.w)
    elif chosen == "learned_template":
        final = fit_learned(*args, results[chosen]["block_weights"])
        np.savez(DATA / "key_model.npz", kind="template", major=final.major, minor=final.minor)
    else:
        final = KK if chosen == "krumhansl_kessler" else TEMPERLEY

    ids, CX, n = chordonomicon_features()
    ok = ~np.isnan(CX).any(axis=1)
    keys = pd.DataFrame({"id": ids[ok], "n_changes": n[ok]}).join(final.predict(CX[ok]))
    keys["est_tonic_name"] = keys["est_tonic"].map(lambda k: PC_NAMES[k])
    keys["key_low_conf"] = keys["key_margin"] < LOW_CONF_MARGIN
    keys.to_parquet(DATA / "chordonomicon_keys.parquet", index=False)
    report["chordonomicon"] = {
        "songs_keyed": int(ok.sum()),
        "minor_share": round((keys["est_mode"] == "minor").mean(), 4),
        "low_conf_share": round(keys["key_low_conf"].mean(), 4),
        "tonic_counts": keys["est_tonic_name"].value_counts().to_dict(),
        "margin_quantiles": keys["key_margin"]
        .quantile([0.05, 0.1, 0.2, 0.3, 0.5])
        .round(4)
        .to_dict(),
    }
    (DATA / "key_report.json").write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
