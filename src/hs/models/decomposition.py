"""P14: decompose decade-to-decade change into genre-mix and artist-turnover parts.

Both decompositions work on per-song decade means (the population-average view, as in the P13
headline) and add up exactly to the observed change.

**Genre shift-share** (between decades 0 and 1, genre shares s, genre means m):

    ΔM = Σ s0·Δm          within-genre change (mix held at decade 0)
       + Σ Δs·m0          genre-mix change (means held at decade 0)
       + Σ Δs·Δm          interaction

**Artist turnover** (Melitz–Polanec). Stayers S have songs in both decades, exiters X only in
decade 0, entrants E only in decade 1; s = song shares within a decade:

    ΔM = (M_S1 − M_S0)          stayers: change among continuing artists
       + s_E1·(M_E1 − M_S1)     entry: newcomers differ from continuing artists
       + s_X0·(M_S0 − M_X0)     exit: leavers differed from continuing artists

Songs without an artist ID would be left out of the turnover split; in the 1955–2022
window there are none (every dated song carries its Spotify artist ID).

Uncertainty: Poisson bootstrap over artists (each artist's songs reweighted together), 95%
percentile intervals.

Output: ``data/processed/models/decomposition.parquet``, ``docs/models/decomposition.md`` tables,
figures in ``docs/models/figures/``.

Usage: ``uv run python -m hs.models.decomposition``
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from hs.models.trends import MEASURES, YEAR_MAX, YEAR_MIN

SONGS = Path("data/processed/songs.parquet")
OUT = Path("data/processed/models")
N_BOOT = 200
PAIRS = [(1950, 1960), (1960, 1970), (1970, 1980), (1980, 1990), (1990, 2000), (2000, 2010),
         (2010, 2020), (1970, 2020)]  # fmt: skip


def load() -> pd.DataFrame:
    d = pd.read_parquet(SONGS, columns=["id", "year", "artist_key", "genre_group", *MEASURES])
    d = d[d["year"].between(YEAR_MIN, YEAR_MAX)].copy()
    d["decade"] = (d["year"] // 10 * 10).astype(int)
    d["genre"] = d["genre_group"].fillna("unknown").astype(str)
    d["has_artist"] = d["artist_key"].notna()
    d["artist"] = d["artist_key"].fillna("song_" + d["id"].astype(str))
    return d


# ---------------------------------------------------------------------------- core formulas


def shift_share(cells: pd.DataFrame, d0: int, d1: int, groups: list[str] | None = None) -> dict:
    """cells: index (decade, genre) with columns n (weight) and s (weighted sum of y)."""

    def side(dec: int) -> tuple[pd.Series, pd.Series]:
        c = cells.xs(dec, level="decade")
        if groups is not None:
            c = c[c.index.isin(groups)]
        return c["n"] / c["n"].sum(), c["s"] / c["n"]

    s0, m0 = side(d0)
    s1, m1 = side(d1)
    g = s0.index.union(s1.index)
    s0, s1 = s0.reindex(g, fill_value=0), s1.reindex(g, fill_value=0)
    # a genre missing in one decade: use the other decade's mean (contributes via mix only)
    m0, m1 = m0.reindex(g), m1.reindex(g)
    m0, m1 = m0.fillna(m1), m1.fillna(m0)
    dm, ds = m1 - m0, s1 - s0
    return {"total": float((s1 * m1).sum() - (s0 * m0).sum()), "within": float((s0 * dm).sum()),
            "mix": float((ds * m0).sum()), "interaction": float((ds * dm).sum())}  # fmt: skip


def turnover(art: pd.DataFrame, d0: int, d1: int) -> dict:
    """art: index (decade, artist) with n and s. Melitz–Polanec split of the change in means."""
    a0, a1 = art.xs(d0, level="decade"), art.xs(d1, level="decade")
    stay = a0.index.intersection(a1.index)

    def mean(a: pd.DataFrame) -> float:
        return float(a["s"].sum() / a["n"].sum()) if a["n"].sum() > 0 else np.nan

    S0, S1 = a0.loc[stay], a1.loc[stay]
    X0, E1 = a0.drop(stay), a1.drop(stay)
    m_s0, m_s1, m_x0, m_e1 = mean(S0), mean(S1), mean(X0), mean(E1)
    sh_e1 = E1["n"].sum() / a1["n"].sum()
    sh_x0 = X0["n"].sum() / a0["n"].sum()
    stayers = m_s1 - m_s0 if len(stay) else 0.0
    entry = sh_e1 * (m_e1 - m_s1) if len(stay) else mean(a1) - mean(a0)
    exit_ = sh_x0 * (m_s0 - m_x0) if len(stay) else 0.0
    return {"total": mean(a1) - mean(a0), "stayers": stayers, "entry": entry, "exit": exit_,
            "share_stayer_songs_d0": 1 - sh_x0, "share_stayer_songs_d1": 1 - sh_e1,
            "n_stayers": len(stay)}  # fmt: skip


# ---------------------------------------------------------------------------- bootstrap


def _cells(d: pd.DataFrame, y: str, w: np.ndarray, by: list[str]) -> pd.DataFrame:
    x = d.assign(_w=w, _s=w * d[y].to_numpy())
    c = x.groupby(by, observed=True)[["_w", "_s"]].sum()
    return c.rename(columns={"_w": "n", "_s": "s"})


def run(d: pd.DataFrame, n_boot: int = N_BOOT, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    codes, _ = pd.factorize(d["artist"])
    known = d["has_artist"].to_numpy()
    rows = []
    for rep in range(n_boot + 1):  # rep 0 = point estimate
        w = np.ones(len(d)) if rep == 0 else rng.poisson(1.0, codes.max() + 1)[codes].astype(float)
        for y in MEASURES:
            ok = d[y].notna().to_numpy()
            dy, wy = d[ok], w[ok]
            gc = _cells(dy, y, wy, ["decade", "genre"])
            ac = _cells(dy[known[ok]], y, wy[known[ok]], ["decade", "artist"])
            named = [g for g in gc.index.get_level_values("genre").unique() if g != "unknown"]
            for d0, d1 in PAIRS:
                base = {"rep": rep, "measure": y, "d0": d0, "d1": d1}
                for k, v in shift_share(gc, d0, d1).items():
                    rows.append({**base, "split": "genre", "part": k, "value": v})
                for k, v in shift_share(gc, d0, d1, named).items():
                    rows.append({**base, "split": "genre_known_only", "part": k, "value": v})
                for k, v in turnover(ac, d0, d1).items():
                    rows.append({**base, "split": "artist", "part": k, "value": v})
        if rep % 25 == 0:
            print(f"  bootstrap {rep}/{n_boot}", flush=True)
    return pd.DataFrame(rows)


def summarise(r: pd.DataFrame) -> pd.DataFrame:
    keys = ["measure", "d0", "d1", "split", "part"]
    est = r[r["rep"] == 0].set_index(keys)["value"].rename("est")
    boot = r[r["rep"] > 0].groupby(keys)["value"]
    out = pd.concat([est, boot.quantile(0.025).rename("lo"), boot.quantile(0.975).rename("hi")],
                    axis=1).reset_index()  # fmt: skip
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d = load()
    r = run(d)
    s = summarise(r)
    s.to_parquet(OUT / "decomposition.parquet", index=False)
    from hs.viz.decomp_figures import make_all

    make_all(s, {m: float(d[m].std()) for m in MEASURES})
    pd.set_option("display.width", 200)
    for split in ("genre", "artist"):
        t = s[(s["measure"] == "stm_w") & (s["split"] == split)]
        print(t.pivot_table(index=["d0", "d1"], columns="part", values="est").round(3))


if __name__ == "__main__":
    main()
