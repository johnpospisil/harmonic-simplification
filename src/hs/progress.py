"""Live terminal progress for the long-running P09 API jobs.

Reads the jobs' SQLite caches read-only (never locks or slows the jobs) and shows one bar per
stage with done/total, hit rate, recent request rate and ETA. Stages whose input file doesn't
exist yet are shown as "waiting".

Usage: ``make progress`` or ``uv run python -m hs.progress [--interval 5] [--once]``
Quit with Ctrl-C.
"""

from __future__ import annotations

import argparse
import shutil
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MB_CACHE = ROOT / "data/raw/musicbrainz/cache.sqlite"
OEMBED_CACHE = ROOT / "data/raw/spotify/oembed.sqlite"
OEMBED_TARGETS = ROOT / "data/raw/spotify/oembed_targets.txt"
MB_QUERIES = ROOT / "data/raw/musicbrainz/mb_queries.parquet"
ARTIST_CAP = 40_000  # decision 2026-11-22: top 40k most prolific artists
RATE_WINDOW_S = 600  # recent rate over the last 10 minutes


@dataclass
class Stage:
    name: str
    done: int | None = None
    total: int | None = None
    hits: int | None = None
    recent: int = 0  # rows fetched in the last RATE_WINDOW_S
    span: float = RATE_WINDOW_S  # seconds the recent count covers (shorter for a new job)
    note: str = ""


def _ro(path: Path) -> sqlite3.Connection | None:
    if not path.exists():
        return None
    try:
        return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=1)
    except sqlite3.Error:
        return None


def _q(con: sqlite3.Connection, sql: str, *args) -> int:
    for _ in range(5):  # the job briefly locks the file while committing
        try:
            return con.execute(sql, args).fetchone()[0] or 0
        except sqlite3.OperationalError as e:
            if "locked" not in str(e) and "busy" not in str(e):
                return 0  # table not created yet
            time.sleep(0.2)
    return 0


def _span(con: sqlite3.Connection, table: str, now: float) -> float:
    """Window for the recent rate: 10 min, or since the job's first row if it is newer."""
    sql = f"SELECT MIN(fetched_at) FROM {table} WHERE fetched_at > ?"
    first = _q(con, sql, now - RATE_WINDOW_S)
    return max(now - first, 1.0) if first else RATE_WINDOW_S


def artist_stage(now: float) -> Stage:
    s = Stage("1. MusicBrainz artists", total=ARTIST_CAP)
    con = _ro(MB_CACHE)
    if con is None:
        s.note = "waiting (no cache yet)"
        return s
    s.done = _q(con, "SELECT COUNT(*) FROM spotify_artists")
    s.hits = _q(con, "SELECT COUNT(*) FROM spotify_artists WHERE name IS NOT NULL")
    s.recent = _q(
        con, "SELECT COUNT(*) FROM spotify_artists WHERE fetched_at > ?", now - RATE_WINDOW_S
    )
    s.span = _span(con, "spotify_artists", now)
    con.close()
    return s


def oembed_stage(now: float) -> Stage:
    s = Stage("2. oEmbed titles")
    if not OEMBED_TARGETS.exists():
        s.note = "waiting (starts after ~20k artists)"
        return s
    s.total = len(OEMBED_TARGETS.read_text().split())
    con = _ro(OEMBED_CACHE)
    if con is None:
        s.done, s.note = 0, "targets ready, not started"
        return s
    s.done = _q(con, "SELECT COUNT(*) FROM titles")
    s.hits = _q(con, "SELECT COUNT(*) FROM titles WHERE title IS NOT NULL")
    s.recent = _q(con, "SELECT COUNT(*) FROM titles WHERE fetched_at > ?", now - RATE_WINDOW_S)
    s.span = _span(con, "titles", now)
    con.close()
    return s


def mb_dates_stage(now: float) -> Stage:
    s = Stage("3. MusicBrainz dates")
    if not MB_QUERIES.exists():
        s.note = "waiting (starts after artists + titles)"
        return s
    import pandas as pd

    from hs.ingest.musicbrainz import build_query

    q = pd.read_parquet(MB_QUERIES, columns=["title", "artist"])
    # duplicate tabs share a query, and the job fetches each distinct query once
    s.total = len({build_query(t, a) for t, a in zip(q["title"], q["artist"], strict=True)})
    con = _ro(MB_CACHE)
    s.done = _q(con, "SELECT COUNT(*) FROM responses") if con else 0
    s.recent = (
        _q(con, "SELECT COUNT(*) FROM responses WHERE fetched_at > ?", now - RATE_WINDOW_S)
        if con
        else 0
    )
    if con:
        s.span = _span(con, "responses", now)
        con.close()
    return s


def _fmt_eta(seconds: float) -> str:
    if seconds <= 0:
        return "done"
    h, rem = divmod(int(seconds), 3600)
    m = rem // 60
    return f"{h}h{m:02d}m" if h else f"{m}m"


def render(stages: list[Stage], width: int) -> str:
    bar_w = max(10, min(40, width - 70))
    lines = [f"harmonic-simplification · P09 jobs · {time.strftime('%H:%M:%S')}", ""]
    for s in stages:
        if s.done is None or not s.total:
            lines.append(f"{s.name:24s} {'·' * bar_w}  {s.note}")
            continue
        frac = min(s.done / s.total, 1.0)
        fill = int(frac * bar_w)
        bar = "█" * fill + ("▌" if frac * bar_w - fill >= 0.5 else "")
        bar = bar.ljust(bar_w, "░")
        rate = s.recent / s.span
        eta = (
            _fmt_eta((s.total - s.done) / rate)
            if rate > 0
            else ("done" if frac >= 1 else "stalled?")
        )
        hit = f" hits {s.hits / s.done:4.0%}" if s.hits is not None and s.done else ""
        lines.append(
            f"{s.name:24s} {bar} {frac:6.1%}  {s.done:>7,}/{s.total:<7,}{hit}  "
            f"{rate:4.2f}/s  ETA {eta}"
        )
        if s.note:
            lines.append(f"{'':24s} {s.note}")
    lines += ["", f"rates are over the last {RATE_WINDOW_S // 60} min · Ctrl-C to quit"]
    return "\n".join(lines)


def snapshot() -> list[Stage]:
    now = time.time()
    return [artist_stage(now), oembed_stage(now), mb_dates_stage(now)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=float, default=5.0)
    ap.add_argument("--once", action="store_true", help="print once and exit")
    a = ap.parse_args()
    if a.once:
        print(render(snapshot(), shutil.get_terminal_size().columns))
        return
    try:
        print("\033[?25l", end="")  # hide cursor
        while True:
            out = render(snapshot(), shutil.get_terminal_size().columns)
            print("\033[H\033[J" + out, end="", flush=True)  # clear screen, draw
            time.sleep(a.interval)
    except KeyboardInterrupt:
        pass
    finally:
        print("\033[?25h")  # show cursor


if __name__ == "__main__":
    main()
