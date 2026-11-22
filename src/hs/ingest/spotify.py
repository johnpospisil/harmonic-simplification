"""Spotify Web API client (client-credentials flow). Bulk track lookup is added in P09.

Credentials come from a gitignored ``.env``: ``SPOTIFY_CLIENT_ID``, ``SPOTIFY_CLIENT_SECRET``.

Check credentials: ``uv run python -m hs.ingest.spotify --check``
"""

from __future__ import annotations

import argparse
import os
import sys

import requests
from dotenv import load_dotenv

TOKEN_URL = "https://accounts.spotify.com/api/token"
API = "https://api.spotify.com/v1"
CHECK_TRACK = "4uLU6hMCjMI75M1A2tKUQC"  # a well-known public track, used only as a smoke test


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


def check() -> None:
    token = get_token()
    print("token: OK")
    h = {"Authorization": f"Bearer {token}"}
    r = requests.get(f"{API}/tracks/{CHECK_TRACK}", headers=h, timeout=30)
    print(f"GET /tracks/{{id}}: HTTP {r.status_code}")
    if r.ok:
        t = r.json()
        print(
            " ",
            t["name"],
            "—",
            ", ".join(a["name"] for a in t["artists"]),
            "| album date:",
            t["album"]["release_date"],
        )
    else:
        print(" ", r.text[:300])
    r = requests.get(f"{API}/tracks", params={"ids": CHECK_TRACK}, headers=h, timeout=30)
    print(f"GET /tracks?ids= (batch): HTTP {r.status_code}")
    if not r.ok:
        print(" ", r.text[:300])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    if ap.parse_args().check:
        check()
