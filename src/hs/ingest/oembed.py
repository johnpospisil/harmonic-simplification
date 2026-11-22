"""Track titles from Spotify's public oEmbed endpoint (no developer app, title only).

Used because our dev-mode app hit a ~9 h quota block after ~560 Web API calls
(see CLAUDE.md, 2026-11-22). The user chose this route knowing oEmbed is meant for embedding
players. Keep it polite: ≤ 1 request/second, only for the songs P09 needs, all cached in
``data/raw/spotify/oembed.sqlite`` so nothing is fetched twice.

Usage: ``uv run python -m hs.ingest.oembed --ids IDS.txt``
"""

from __future__ import annotations

import argparse
import sqlite3
import time
from pathlib import Path

import pandas as pd
import requests

URL = "https://open.spotify.com/oembed"
CACHE = Path("data/raw/spotify/oembed.sqlite")
MIN_INTERVAL = 1.0


def open_cache() -> sqlite3.Connection:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(CACHE)
    con.execute(
        "CREATE TABLE IF NOT EXISTS titles (track_id TEXT PRIMARY KEY, status INTEGER, "
        "title TEXT, fetched_at REAL)"
    )
    return con


def run(ids: list[str], log_every: int = 1000) -> None:
    con = open_cache()
    done = {r[0] for r in con.execute("SELECT track_id FROM titles WHERE status IN (200, 404)")}
    todo = [i for i in dict.fromkeys(ids) if i and i not in done]
    print(f"oembed: {len(done):,} cached, {len(todo):,} to fetch", flush=True)
    sess = requests.Session()
    t0, last, backoff = time.time(), 0.0, MIN_INTERVAL
    for n, tid in enumerate(todo, 1):
        for attempt in range(8):
            wait = backoff - (time.time() - last)
            if wait > 0:
                time.sleep(wait)
            last = time.time()
            try:
                r = sess.get(
                    URL, params={"url": f"https://open.spotify.com/track/{tid}"}, timeout=30
                )
            except requests.RequestException:
                time.sleep(2**attempt)
                continue
            if r.status_code == 429:
                retry = float(r.headers.get("Retry-After", 30))
                backoff = min(backoff * 2, 10.0)
                print(f"  429: sleeping {retry:.0f}s, interval {backoff:.1f}s", flush=True)
                if retry > 3600:
                    con.commit()
                    raise SystemExit(f"oembed: Retry-After {retry:.0f}s; stopping (resume later)")
                time.sleep(retry + 1)
                continue
            if r.status_code >= 500:
                time.sleep(2**attempt)
                continue
            title = r.json().get("title") if r.ok else None
            con.execute(
                "INSERT OR REPLACE INTO titles VALUES (?,?,?,?)",
                (tid, r.status_code, title, time.time()),
            )
            backoff = max(MIN_INTERVAL, backoff * 0.98)
            break
        if n % 25 == 0:
            con.commit()
        if n % log_every == 0:
            rate = n / (time.time() - t0)
            print(
                f"  {n:,}/{len(todo):,}  {rate:.2f}/s  ETA {(len(todo) - n) / rate / 3600:.1f}h",
                flush=True,
            )
    con.commit()
    print("oembed: finished", flush=True)


def titles() -> pd.DataFrame:
    return pd.read_sql("SELECT track_id, status, title FROM titles", open_cache())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", type=Path, required=True)
    run(ap.parse_args().ids.read_text().split())
