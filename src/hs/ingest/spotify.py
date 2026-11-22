"""Spotify Web API client (client-credentials flow) with a resumable SQLite cache.

Our dev-mode app can call single-item endpoints only (``/artists/{id}``, ``/tracks/{id}``);
batch endpoints (``?ids=``) return 403. Every response (including 404s) is cached in
``data/raw/spotify/cache.sqlite`` so jobs can be stopped and resumed. On HTTP 429 the client
sleeps for ``Retry-After`` and slows down.

Credentials: gitignored ``.env`` with ``SPOTIFY_CLIENT_ID``, ``SPOTIFY_CLIENT_SECRET``.

Usage:
  uv run python -m hs.ingest.spotify --check
  uv run python -m hs.ingest.spotify --artists            # all unique Chordonomicon artist IDs
  uv run python -m hs.ingest.spotify --tracks IDS.txt     # one track ID per line
  uv run python -m hs.ingest.spotify --status
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

TOKEN_URL = "https://accounts.spotify.com/api/token"
API = "https://api.spotify.com/v1"
CHECK_TRACK = "4uLU6hMCjMI75M1A2tKUQC"  # a well-known public track, used only as a smoke test
CACHE = Path("data/raw/spotify/cache.sqlite")


def get_token() -> str:
    load_dotenv()
    cid, secret = os.getenv("SPOTIFY_CLIENT_ID"), os.getenv("SPOTIFY_CLIENT_SECRET")
    if not cid or not secret:
        sys.exit("Missing SPOTIFY_CLIENT_ID / SPOTIFY_CLIENT_SECRET in .env (see .env.example)")
    r = requests.post(
        TOKEN_URL, data={"grant_type": "client_credentials"}, auth=(cid, secret), timeout=30
    )
    if r.status_code != 200:
        sys.exit(f"Token request failed: HTTP {r.status_code} {r.text[:200]}")
    return r.json()["access_token"]


# ---------------------------------------------------------------- cache


def open_cache(path: Path = CACHE) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute(
        "CREATE TABLE IF NOT EXISTS responses (kind TEXT, id TEXT, status INTEGER, body TEXT, "
        "fetched_at REAL, PRIMARY KEY (kind, id))"
    )
    return con


def cached_ids(con: sqlite3.Connection, kind: str) -> set[str]:
    return {
        r[0]
        for r in con.execute(
            "SELECT id FROM responses WHERE kind=? AND status IN (200, 404, 400)", (kind,)
        )
    }


def load_cached(con: sqlite3.Connection, kind: str) -> list[dict]:
    return [
        json.loads(b)
        for (b,) in con.execute("SELECT body FROM responses WHERE kind=? AND status=200", (kind,))
    ]


# ---------------------------------------------------------------- fetcher


class Fetcher:
    def __init__(self, min_interval: float = 0.2) -> None:
        self.token = get_token()
        self.token_time = time.time()
        self.interval = min_interval
        self.min_interval = min_interval
        self.n429 = 0

    def get(self, path: str) -> tuple[int, dict | None]:
        if time.time() - self.token_time > 3000:  # tokens last 3600 s
            self.token, self.token_time = get_token(), time.time()
        for attempt in range(8):
            try:
                r = requests.get(
                    f"{API}/{path}", headers={"Authorization": f"Bearer {self.token}"}, timeout=30
                )
            except requests.RequestException:
                time.sleep(2**attempt)
                continue
            if r.status_code == 429:
                self.n429 += 1
                wait = float(r.headers.get("Retry-After", 5))
                self.interval = min(self.interval * 1.5, 5.0)
                print(f"  429: sleeping {wait:.0f}s, interval now {self.interval:.2f}s", flush=True)
                time.sleep(wait + 1)
                continue
            if r.status_code == 401:
                self.token, self.token_time = get_token(), time.time()
                continue
            if r.status_code >= 500:
                time.sleep(2**attempt)
                continue
            # gently speed back up after successes
            self.interval = max(self.min_interval, self.interval * 0.995)
            return r.status_code, (r.json() if r.ok else None)
        return -1, None


def run(kind: str, ids: list[str], min_interval: float = 0.2, log_every: int = 1000) -> None:
    """Fetch /{kind}s/{id} for all ids not yet cached."""
    con = open_cache()
    done = cached_ids(con, kind)
    todo = [i for i in dict.fromkeys(ids) if i and i not in done]
    print(f"{kind}: {len(done):,} cached, {len(todo):,} to fetch", flush=True)
    f = Fetcher(min_interval)
    t0 = time.time()
    for n, i in enumerate(todo, 1):
        t = time.time()
        status, body = f.get(f"{kind}s/{i}")
        if status != -1:
            con.execute(
                "INSERT OR REPLACE INTO responses VALUES (?,?,?,?,?)",
                (kind, i, status, json.dumps(body) if body else None, time.time()),
            )
        if n % 50 == 0:
            con.commit()
        if n % log_every == 0:
            rate = n / (time.time() - t0)
            eta_h = (len(todo) - n) / rate / 3600
            print(
                f"  {n:,}/{len(todo):,}  {rate:.1f}/s  ETA {eta_h:.1f}h  429s={f.n429}", flush=True
            )
        time.sleep(max(0.0, f.interval - (time.time() - t)))
    con.commit()
    print(
        f"{kind}: finished, {len(todo):,} fetched in {(time.time() - t0) / 3600:.2f}h", flush=True
    )


def status() -> None:
    con = open_cache()
    for kind, st, n in con.execute(
        "SELECT kind, status, COUNT(*) FROM responses GROUP BY kind, status ORDER BY kind, status"
    ):
        print(f"{kind:8s} HTTP {st}: {n:,}")


def check() -> None:
    f = Fetcher()
    for path in (f"tracks/{CHECK_TRACK}", f"tracks?ids={CHECK_TRACK}"):
        st, body = f.get(path)
        print(f"GET /{path}: HTTP {st}")
        if body and "name" in body:
            print("  ", body["name"], "|", body["album"]["release_date"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--artists", action="store_true")
    ap.add_argument("--tracks", type=Path, help="file with one Spotify track ID per line")
    ap.add_argument("--min-interval", type=float, default=0.2)
    a = ap.parse_args()
    if a.check:
        check()
    if a.status:
        status()
    if a.artists:
        import pandas as pd

        ids = (
            pd.read_parquet("data/interim/chordonomicon.parquet", columns=["spotify_artist_id"])[
                "spotify_artist_id"
            ]
            .dropna()
            .unique()
            .tolist()
        )
        run("artist", ids, a.min_interval)
    if a.tracks:
        run("track", a.tracks.read_text().split(), a.min_interval)


if __name__ == "__main__":
    main()
