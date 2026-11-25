"""MusicBrainz recording search: earliest first-release date for a (title, artist) pair.

Policy: ≤ 1 request/second, identifying User-Agent with the project URL as contact (approved
by the user 2026-11-22). Every response is cached in ``data/raw/musicbrainz/cache.sqlite``
keyed by the query, so jobs resume.

A recording counts as the same song when its normalised title (version suffixes like
'- Remastered' or '(Live)' dropped) equals ours and one of its credited artists matches one of
ours. Among matches we keep the second-earliest distinct release date (see ``earliest_match``),
so a 2011 remaster traces back to its 1971 original but one misdated release can't.

Usage: ``uv run python -m hs.ingest.musicbrainz --queries QUERIES.parquet``
(parquet with columns key, title, artist)
"""

from __future__ import annotations

import argparse
import json
import random
import sqlite3
import time
from pathlib import Path

import pandas as pd
import requests

from hs.textnorm import artist_candidates, norm, norm_title

API = "https://musicbrainz.org/ws/2/recording"
USER_AGENT = (
    "harmonic-simplification/0.1 ( https://github.com/johnpospisil/harmonic-simplification )"
)
CACHE = Path("data/raw/musicbrainz/cache.sqlite")
MIN_INTERVAL = 1.1
PAGE = 100
MAX_PAGES = 3  # famous songs have hundreds of recordings; the original may be past page 1


def _busy_wait(r: requests.Response, attempt: int) -> None:
    """Honour Retry-After (MusicBrainz usually sends 1 s); only escalate after repeated tries."""
    try:
        wait = float(r.headers.get("Retry-After", 1))
    except ValueError:
        wait = 1.0
    time.sleep(wait + random.uniform(0, 0.5) + (2**attempt if attempt >= 4 else 0))


def _lucene_escape(s: str) -> str:
    out = []
    for ch in s:
        if ch in '+-&|!(){}[]^"~*?:\\/':
            out.append("\\" + ch)
        else:
            out.append(ch)
    return "".join(out)


def build_query(title: str, artist: str) -> str:
    # search on the cleaned title so remaster/live suffixes don't block the original
    t = _lucene_escape(title_core(title))
    a = _lucene_escape(artist)
    return f'recording:"{t}" AND artist:"{a}" AND status:official AND video:false'


def title_core(title: str) -> str:
    """Original title text with version suffixes removed (keeps capitalisation/punctuation)."""
    from hs.textnorm import TITLE_JUNK_RE

    return TITLE_JUNK_RE.sub("", title).strip() or title


def open_cache(path: Path | None = None) -> sqlite3.Connection:
    path = path or CACHE
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute(
        "CREATE TABLE IF NOT EXISTS responses (query TEXT PRIMARY KEY, status INTEGER, body TEXT, "
        "fetched_at REAL)"
    )
    return con


def earliest_match(body: dict | None, title: str, artist: str) -> dict:
    """Earliest credible release date among matching recordings in a search response.

    Dates are collected once per distinct release (a recording with no releases listed counts
    by its own first-release-date). With two or more, we take the **second-earliest**, so one
    misdated release can't set the date on its own (P09 check: e.g. Hinder's 2005 single had a
    stray 1995 release). With one, we take it.
    """
    out = {"mb_date": None, "mb_n_matches": 0, "mb_n_releases": 0, "mb_recording_id": None}
    if not body:
        return out
    want_t = norm_title(title)
    want_a = set(artist_candidates(artist))
    entries: dict[str, tuple[str, str]] = {}  # release id -> (date, recording id)
    for i, rec in enumerate(body.get("recordings", [])):
        if norm_title(rec.get("title", "")) != want_t:
            continue
        credits = {
            norm(c.get("name", "")) for c in rec.get("artist-credit", []) if isinstance(c, dict)
        }
        credits |= {norm(c["artist"]["name"]) for c in rec.get("artist-credit", [])
                    if isinstance(c, dict) and "artist" in c}  # fmt: skip
        if not credits & want_a:
            continue
        out["mb_n_matches"] += 1
        rid = rec.get("id") or f"#{i}"
        rels = rec.get("releases") or []
        if rels:
            for n, r in enumerate(rels):
                d, key = r.get("date"), r.get("id") or f"{rid}/{n}"
                if d and (key not in entries or d < entries[key][0]):
                    entries[key] = (d, rec.get("id"))
        elif rec.get("first-release-date"):
            entries[f"rec:{rid}"] = (rec["first-release-date"], rec.get("id"))
    ranked = sorted(entries.values())
    out["mb_n_releases"] = len(ranked)
    if ranked:
        out["mb_date"], out["mb_recording_id"] = ranked[1] if len(ranked) > 1 else ranked[0]
    return out


def run(queries: pd.DataFrame, log_every: int = 200) -> None:
    con = open_cache()
    done = {r[0] for r in con.execute("SELECT query FROM responses WHERE status IN (200, 404)")}
    q = queries.assign(
        query=[build_query(t, a) for t, a in zip(queries["title"], queries["artist"], strict=True)]
    )
    todo = q[~q["query"].isin(done)].drop_duplicates("query")
    print(f"musicbrainz: {len(done):,} cached, {len(todo):,} to fetch", flush=True)
    sess = requests.Session()
    sess.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
    t0, last = time.time(), 0.0
    for n, query in enumerate(todo["query"], 1):
        recordings, status, offset, total = [], None, 0, None
        while offset == 0 or (offset < min(total or 0, PAGE * MAX_PAGES)):
            body, status = None, -1
            for attempt in range(10):
                wait = MIN_INTERVAL - (time.time() - last)
                if wait > 0:
                    time.sleep(wait)
                last = time.time()
                try:
                    r = sess.get(
                        API,
                        params={"query": query, "fmt": "json", "limit": PAGE, "offset": offset},
                        timeout=30,
                    )
                except requests.RequestException:
                    time.sleep(2**attempt)
                    continue
                if r.status_code in (429, 503):  # MusicBrainz busy / rate limiting
                    _busy_wait(r, attempt)
                    continue
                status = r.status_code
                body = r.json() if r.ok else None
                break
            if body is None:
                break
            total = body.get("count", 0)
            recordings.extend(body.get("recordings", []))
            offset += PAGE
        if status != -1:
            merged = {"count": total, "recordings": recordings} if status == 200 else None
            con.execute(
                "INSERT OR REPLACE INTO responses VALUES (?,?,?,?)",
                (query, status, json.dumps(merged) if merged else None, time.time()),
            )
        if n % 25 == 0:
            con.commit()
        if n % log_every == 0:
            rate = n / (time.time() - t0)
            print(
                f"  {n:,}/{len(todo):,}  {rate:.2f}/s  ETA {(len(todo) - n) / rate / 3600:.1f}h",
                flush=True,
            )
    con.commit()
    print("musicbrainz: finished", flush=True)


def results(queries: pd.DataFrame) -> pd.DataFrame:
    """Join cached responses back to queries -> key, mb_date, mb_n_matches, mb_recording_id."""
    con = open_cache()
    rows = []
    for key, t, a in zip(queries["key"], queries["title"], queries["artist"], strict=True):
        hit = con.execute(
            "SELECT body FROM responses WHERE query=?", (build_query(t, a),)
        ).fetchone()
        body = json.loads(hit[0]) if hit and hit[0] else None
        rows.append({"key": key, "mb_looked_up": hit is not None, **earliest_match(body, t, a)})
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", type=Path)
    ap.add_argument("--spotify-artists", action="store_true")
    ap.add_argument("--max-artists", type=int, default=None, help="top-N most prolific only")
    a = ap.parse_args()
    if a.spotify_artists:
        _artists_main(a.max_artists)
    if a.queries:
        run(pd.read_parquet(a.queries))


# ---------------------------------------------------------------- Spotify artist ID -> MB artist

URL_API = "https://musicbrainz.org/ws/2/url"


def _open_url_cache() -> sqlite3.Connection:
    con = open_cache()
    con.execute(
        "CREATE TABLE IF NOT EXISTS spotify_artists (spotify_id TEXT PRIMARY KEY, status INTEGER, "
        "mbid TEXT, name TEXT, n_artists INTEGER, fetched_at REAL)"
    )
    return con


def lookup_spotify_artists(ids: list[str], log_every: int = 500) -> None:
    """Resolve Spotify artist IDs to MusicBrainz artists via MB's stored Spotify URLs."""
    con = _open_url_cache()
    done = {
        r[0]
        for r in con.execute("SELECT spotify_id FROM spotify_artists WHERE status IN (200, 404)")
    }
    todo = [i for i in dict.fromkeys(ids) if i and i not in done]
    print(f"mb spotify-artists: {len(done):,} cached, {len(todo):,} to fetch", flush=True)
    sess = requests.Session()
    sess.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
    t0, last, hits = time.time(), 0.0, 0
    for n, sid in enumerate(todo, 1):
        for attempt in range(10):
            wait = MIN_INTERVAL - (time.time() - last)
            if wait > 0:
                time.sleep(wait)
            last = time.time()
            try:
                r = sess.get(
                    URL_API,
                    params={"resource": f"https://open.spotify.com/artist/{sid}",
                            "inc": "artist-rels", "fmt": "json"},
                    timeout=30,
                )  # fmt: skip
            except requests.RequestException:
                time.sleep(2**attempt)
                continue
            if r.status_code in (429, 503):  # MusicBrainz busy / rate limiting
                _busy_wait(r, attempt)
                continue
            mbid = name = None
            arts = []
            if r.ok:
                arts = [x["artist"] for x in r.json().get("relations", []) if "artist" in x]
                if arts:
                    mbid, name = arts[0]["id"], arts[0]["name"]
                    hits += 1
            con.execute(
                "INSERT OR REPLACE INTO spotify_artists VALUES (?,?,?,?,?,?)",
                (sid, r.status_code, mbid, name, len(arts), time.time()),
            )
            break
        if n % 25 == 0:
            con.commit()
        if n % log_every == 0:
            rate = n / (time.time() - t0)
            print(f"  {n:,}/{len(todo):,}  hits {hits / n:.0%}  {rate:.2f}/s  "
                  f"ETA {(len(todo) - n) / rate / 3600:.1f}h", flush=True)  # fmt: skip
    con.commit()
    print("mb spotify-artists: finished", flush=True)


def spotify_artist_table() -> pd.DataFrame:
    con = _open_url_cache()
    return pd.read_sql("SELECT spotify_id, status, mbid, name, n_artists FROM spotify_artists", con)


def _artists_main(max_artists: int | None = None) -> None:
    df = pd.read_parquet("data/interim/chordonomicon.parquet", columns=["spotify_artist_id"])
    order = df["spotify_artist_id"].value_counts().index.tolist()  # most songs first
    lookup_spotify_artists(order[:max_artists])


if __name__ == "__main__":
    main()
