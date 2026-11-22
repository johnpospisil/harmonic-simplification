"""McGill Billboard ingest: download SALAMI-format chord annotations and parse to tidy tables.

Outputs (data/interim/):
- ``mcgill_songs.parquet``: one row per index entry (chart sample), with annotation metadata
- ``mcgill_chords.parquet``: one row per chord event (bar-level, with timing and tonic)
- ``mcgill_sections.parquet``: one row per section

Format notes (billboard-2.0 ``salami_chords.txt``):
- header lines ``# title:``, ``# artist:``, ``# metre:``, ``# tonic:``. ``# tonic``/``# metre`` can
  reappear mid-song (modulation / metre change). The tonic is a pitch only, with no mode.
- body lines ``<time>\\t<content>``; content = ``[letter, label, (instr,] | bar | bar | [xN] [->]``
- in a bar, ``.`` repeats the previous chord (one more beat), ``N`` = no chord, ``&pause`` = pause,
  ``(3/4)`` = bar metre. Chord labels are Harte syntax and may contain commas: ``C:maj(9,11)``.

Usage: ``uv run python -m hs.ingest.mcgill``
"""

from __future__ import annotations

import json
import re
import tarfile
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import requests

RAW_DIR = Path("data/raw/mcgill")
OUT_DIR = Path("data/interim")
URLS = {
    "billboard-2.0-index.csv": "https://www.dropbox.com/s/o0olz0uwl9z9stb/billboard-2.0-index.csv?dl=1",
    "billboard-2.0-salami_chords.tar.gz": "https://www.dropbox.com/s/2lvny9ves8kns4o/billboard-2.0-salami_chords.tar.gz?dl=1",
}

LETTER_RE = re.compile(r"^[A-Z]'*$")
REPEAT_RE = re.compile(r"\bx(\d+)\b")
METRE_TOKEN_RE = re.compile(r"^\(\d+/\d+\)$")
NON_SECTION_LABELS = {"fadeout", "fadein", "silence", "end"}


def download(force: bool = False) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name, url in URLS.items():
        dest = RAW_DIR / name
        if dest.exists() and not force:
            continue
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        dest.write_bytes(r.content)
    tar_path = RAW_DIR / "billboard-2.0-salami_chords.tar.gz"
    if not (RAW_DIR / "McGill-Billboard").exists():
        with tarfile.open(tar_path) as tf:
            tf.extractall(RAW_DIR, filter="data")


@dataclass
class ParsedSong:
    meta: dict
    chords: list[dict] = field(default_factory=list)
    sections: list[dict] = field(default_factory=list)


def _split_content(content: str) -> tuple[str, str, str]:
    """Split a body line into (prefix, bars, suffix) on the first and last '|'."""
    first, last = content.find("|"), content.rfind("|")
    if first == -1:
        return content, "", ""
    return content[:first], content[first : last + 1], content[last + 1 :]


def _bar_chords(bar: str, prev: str | None) -> list[tuple[str, int]]:
    """Return [(chord, beats)] for one bar. '.' extends the previous chord by a beat."""
    out: list[list] = []
    for tok in bar.split():
        if METRE_TOKEN_RE.match(tok) or tok.startswith("(") or tok.endswith(")") and ":" not in tok:
            continue
        if tok == ".":
            if out:
                out[-1][1] += 1
            elif prev is not None:
                out.append([prev, 1])
            continue
        if tok == "&pause":
            out.append(["&pause", 1])
            continue
        if ":" in tok or tok in {"N", "X"}:
            out.append([tok, 1])
    return [(c, b) for c, b in out]


def parse_salami(text: str, song_id: int) -> ParsedSong:
    meta: dict = {"id": song_id, "n_tonic_changes": 0, "n_metre_changes": 0}
    song = ParsedSong(meta=meta)
    tonic = metre = None
    letter = label = None
    lines: list[tuple[float, str, str | None, str | None]] = []  # time, content, tonic, metre

    for raw in text.splitlines():
        if not raw.strip():
            continue
        if raw.startswith("#"):
            key, _, val = raw[1:].partition(":")
            key, val = key.strip(), val.strip()
            if key == "tonic":
                if tonic is None:
                    meta["tonic"] = val
                elif val != tonic:
                    meta["n_tonic_changes"] += 1
                tonic = val
            elif key == "metre":
                if metre is None:
                    meta["metre"] = val
                elif val != metre:
                    meta["n_metre_changes"] += 1
                metre = val
            else:
                meta[key] = val
            continue
        t, _, content = raw.partition("\t")
        lines.append((float(t), content.strip(), tonic, metre))

    meta["duration_s"] = lines[-1][0] if lines else None
    bar_idx = 0
    prev_chord: str | None = None
    for i, (t, content, line_tonic, line_metre) in enumerate(lines):
        t_next = lines[i + 1][0] if i + 1 < len(lines) else t
        prefix, bars_str, suffix = _split_content(content)

        pre_toks = [p.strip() for p in prefix.split(",") if p.strip()]
        new_letter = next((p for p in pre_toks if LETTER_RE.match(p)), None)
        if new_letter:
            letter = new_letter
            label = next(
                (
                    p
                    for p in pre_toks
                    if p[0].islower() and not p.startswith("(") and p not in NON_SECTION_LABELS
                ),
                None,
            )
            song.sections.append(
                {
                    "id": song_id,
                    "section_idx": len(song.sections),
                    "letter": letter,
                    "label": label,
                    "start_s": t,
                    "tonic": line_tonic,
                }
            )
        if not bars_str:
            continue

        m = REPEAT_RE.search(suffix)
        repeats = int(m.group(1)) if m else 1
        bars = [b for b in bars_str.strip("|").split("|")]
        n_bars_total = len(bars) * repeats
        bar_s = (t_next - t) / n_bars_total if n_bars_total else 0.0

        for r in range(repeats):
            for j, b in enumerate(bars):
                bar_chords = _bar_chords(b, prev_chord)
                beats_total = sum(beats for _, beats in bar_chords) or 1
                bar_start = t + bar_s * (r * len(bars) + j)
                pos = 0
                for chord, beats in bar_chords:
                    song.chords.append(
                        {
                            "id": song_id,
                            "bar_idx": bar_idx,
                            "beat_in_bar": pos,
                            "beats": beats,
                            "bar_frac": beats / beats_total,
                            "start_s": bar_start + bar_s * pos / beats_total,
                            "dur_s": bar_s * beats / beats_total,
                            "chord": chord,
                            "section_letter": letter,
                            "section_label": label,
                            "tonic": line_tonic,
                            "metre": line_metre,
                            "repeat_idx": r,
                        }
                    )
                    pos += beats
                    if chord not in {"&pause"}:
                        prev_chord = chord
                bar_idx += 1
    return song


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def build(raw_dir: Path = RAW_DIR) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    index = pd.read_csv(
        raw_dir / "billboard-2.0-index.csv", dtype={"title": "string", "artist": "string"}
    )
    index["chart_date"] = pd.to_datetime(index["chart_date"])
    index["chart_year"] = index["chart_date"].dt.year

    songs, chords, sections = [], [], []
    for path in sorted((raw_dir / "McGill-Billboard").glob("*/salami_chords.txt")):
        sid = int(path.parent.name)
        p = parse_salami(path.read_text(encoding="utf-8", errors="replace"), sid)
        songs.append(p.meta)
        chords.extend(p.chords)
        sections.extend(p.sections)

    ann = pd.DataFrame(songs).rename(columns={"title": "ann_title", "artist": "ann_artist"})
    df = index.merge(ann, on="id", how="left")
    df["has_annotation"] = df["tonic"].notna()
    # same song sampled on more than one chart date: keep earliest id as canonical
    key = df["title"].map(_norm) + "|" + df["artist"].map(_norm)
    df["song_key"] = key.where(df["has_annotation"])
    first = df[df["has_annotation"]].groupby("song_key")["id"].min()
    df["canonical_id"] = df["song_key"].map(first).astype("Int64")
    df["is_duplicate"] = df["has_annotation"] & (df["canonical_id"] != df["id"])
    return df, pd.DataFrame(chords), pd.DataFrame(sections)


def main() -> None:
    download()
    songs, chords, sections = build()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    songs.to_parquet(OUT_DIR / "mcgill_songs.parquet", index=False)
    chords.to_parquet(OUT_DIR / "mcgill_chords.parquet", index=False)
    sections.to_parquet(OUT_DIR / "mcgill_sections.parquet", index=False)

    a = songs[songs["has_annotation"]]
    real = chords[~chords["chord"].isin(["N", "X", "&pause"])]
    prof = {
        "index_rows": len(songs),
        "annotated": int(len(a)),
        "annotated_unique_songs": int((~a["is_duplicate"]).sum()),
        "chart_year_range": [int(a["chart_year"].min()), int(a["chart_year"].max())],
        "annotated_by_decade": (a["chart_year"] // 10 * 10).value_counts().sort_index().to_dict(),
        "songs_with_key_change": int((a["n_tonic_changes"] > 0).sum()),
        "chord_events": len(chords),
        "chord_events_real": len(real),
        "distinct_chord_labels": int(real["chord"].nunique()),
        "top_qualities": real["chord"]
        .str.split(":")
        .str[1]
        .str.split("/")
        .str[0]
        .value_counts()
        .head(15)
        .to_dict(),
        "section_labels": sections["label"].value_counts().head(15).to_dict(),
        "median_chords_per_song": float(real.groupby("id").size().median()),
    }
    (OUT_DIR / "mcgill_profile.json").write_text(json.dumps(prof, indent=2, default=str))
    print(json.dumps(prof, indent=2, default=str))


if __name__ == "__main__":
    main()
