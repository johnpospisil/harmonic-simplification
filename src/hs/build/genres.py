"""P10: our own genre groups, built from Spotify artist sub-genres.

Chordonomicon's ``main_genre`` has 12 coarse labels and no R&B, gospel, prog, EDM or hip-hop
split from rap, so we map each of the ~5,100 Spotify sub-genres to a group with keyword rules,
then let a person review the result.

The mapping lives in ``config/genre_map.csv`` (committed; it holds genre *names* only):

    subgenre, n_songs, group_auto, rule, group_override

``group_auto`` comes from the rules below. To change a mapping, fill in ``group_override``;
regenerating the file keeps every override. A song's group is the most common group among its
artist's sub-genres, ties broken by ``GROUPS`` order (more specific groups first).

Usage: ``uv run python -m hs.build.genres``  (writes the CSV and prints coverage)
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pandas as pd

MAP_PATH = Path("config/genre_map.csv")

# Order = tie-break priority when a song's sub-genres split evenly between groups.
GROUPS = [
    "gospel", "christian", "jazz", "prog", "blues", "r&b/soul", "hip hop", "electronic",
    "reggae", "latin", "metal", "punk", "country", "folk", "stage & screen", "alternative",
    "rock", "pop", "other",
]  # fmt: skip

# Exact names that keyword rules would get wrong.
OVERRIDES = {
    "dance pop": "pop", "electropop": "pop", "synthpop": "pop", "indietronica": "alternative",
    "country rock": "country", "folk rock": "folk", "blues rock": "rock",
    "christian alternative rock": "christian", "rap metal": "metal", "rap rock": "rock",
    "funk metal": "metal", "funk rock": "rock", "jazz rap": "hip hop", "country rap": "hip hop",
    "pop rap": "hip hop", "emo rap": "hip hop", "trap latino": "latin", "latin hip hop": "latin",
    "pov: indie": "alternative", "stomp and holler": "folk", "new americana": "folk",
    "mellow gold": "rock", "permanent wave": "alternative", "post-punk": "alternative",
    "new wave": "alternative", "new wave pop": "pop", "neo mellow": "pop",
    "adult standards": "jazz", "easy listening": "pop", "melancholia": "alternative",
    "doo-wop": "r&b/soul", "rockabilly": "rock", "progressive house": "electronic",
    "progressive trance": "electronic", "progressive electro house": "electronic",
    "progressive metal": "prog", "pop soul": "r&b/soul", "jazz funk": "jazz",
    "southern soul": "r&b/soul", "blue-eyed soul": "r&b/soul", "pop punk": "punk",
    "post-grunge": "alternative", "grunge": "alternative", "nu metal": "metal",
    "alternative metal": "metal", "glam metal": "metal", "glam rock": "rock",
    "acoustic pop": "pop", "singer-songwriter pop": "pop",
    # largest sub-genres no keyword catches (P10 review)
    "lilith": "folk", "new romantic": "pop", "alt z": "alternative", "bubblegrunge": "alternative",
    "filmi": "stage & screen", "modern bollywood": "stage & screen", "otacore": "stage & screen",
    "pixie": "alternative", "talent show": "pop", "solo wave": "pop", "orgcore": "punk",
    "classic iskelma": "pop", "iskelma": "pop", "trova": "latin", "nueva cancion": "latin",
    "urban contemporary": "r&b/soul", "beatlesque": "rock", "banjo": "country",
    "spanish new wave": "alternative", "small room": "folk", "madchester": "alternative",
    "dreamo": "punk", "comic": "other", "dangdut": "other",
}  # fmt: skip

# (group, regex) rules, tried in order; first match wins.
RULES = [
    ("gospel", r"gospel"),
    ("christian", r"christian|\bccm\b|worship|praise"),
    ("prog", r"\bprog|art rock|symphonic rock|canterbury|zeuhl|math rock"),
    ("jazz", r"jazz|bebop|\bbop\b|big band|\bswing\b|dixieland|ragtime|vocal standards|"
             r"lounge|exotica"),
    ("r&b/soul", r"r&b|rhythm and blues|\bsoul\b|motown|\bfunk\b|disco|quiet storm|"
                 r"new jack swing|neo soul|philly|boogie"),
    ("blues", r"blues"),
    ("hip hop", r"hip hop|\brap\b|\btrap\b|drill|grime|crunk|g funk|boom bap|\bhyphy\b"),
    ("reggae", r"reggae|\bska\b|dancehall|\bdub\b|rocksteady|lovers rock|soca|calypso"),
    ("latin", r"latin|reggaeton|salsa|bachata|cumbia|banda|ranchera|mariachi|corrido|"
              r"norte[nñ]o|tango|bolero|bossa|\bmpb\b|samba|sertanejo|forro|pagode|\bax[eé]\b|"
              r"flamenco|tropical|merengue|vallenato|regional mexican|grupera|tejano|"
              r"mexican|cubano|nueva trova|brazilian|cuarteto|chilena|colombian|argentin"),
    ("metal", r"metal|deathcore|grindcore|djent|thrash|\bdoom\b|black ?gaze|sludge"),
    ("punk", r"punk|\bemo\b|hardcore|screamo|oi\b|riot grrrl"),
    ("country", r"country|bluegrass|honky|western swing|outlaw|red dirt|\btexas\b|"
                r"nashville|cowboy|appalachian"),
    ("folk", r"folk|singer-songwriter|acoustic|americana|celtic|chanson|cantautor|"
             r"traditional|bard|sea shanty"),
    ("electronic", r"house|techno|trance|\bedm\b|electro|dubstep|drum and bass|\bdnb\b|"
                   r"big room|electronica|synthwave|future bass|brostep|hardstyle|garage|"
                   r"breakbeat|downtempo|chillwave|vaporwave|\bidm\b|ambient|eurodance|"
                   r"jungle|\bdance\b"),
    ("stage & screen", r"show tunes|broadway|musical|soundtrack|hollywood|movie tunes|"
                       r"video game|anime|cabaret|classical|orchestra|opera|choral"),
    ("alternative", r"indie|alternative|shoegaze|britpop|bedroom|lo-fi|dream pop|"
                    r"chamber pop|emo|slowcore|noise|post-rock|modern rock|new rave"),
    ("rock", r"rock|surf|merseybeat|british invasion|beat\b|heartland|jam band|psychedel"),
    ("pop", r"pop|boy band|girl group|idol|schlager|adult contemporary|teen|eurovision|"
            r"bubblegum|\bopm\b|crooner|ballad|europop|levenslied|canzone|chanson|variete"),
]  # fmt: skip
_RULES = [(g, re.compile(rx)) for g, rx in RULES]


def auto_group(subgenre: str) -> tuple[str, str]:
    """(group, rule) for one Spotify sub-genre."""
    s = subgenre.strip().lower()
    if s in OVERRIDES:
        return OVERRIDES[s], "override"
    for g, rx in _RULES:
        if rx.search(s):
            return g, f"rule:{g}"
    return "other", "unmatched"


def subgenre_counts(genres: pd.Series) -> pd.Series:
    g = genres.fillna("").str.split("|").explode().str.strip()
    return g[g != ""].value_counts()


def build_map(genres: pd.Series, path: Path = MAP_PATH) -> pd.DataFrame:
    """Write the review CSV, keeping any existing ``group_override`` values."""
    counts = subgenre_counts(genres)
    rows = [(s, int(n), *auto_group(s)) for s, n in counts.items()]
    m = pd.DataFrame(rows, columns=["subgenre", "n_songs", "group_auto", "rule"])
    m["group_override"] = ""
    if path.exists():
        old = pd.read_csv(path, keep_default_na=False)
        keep = dict(zip(old["subgenre"], old["group_override"], strict=True))
        m["group_override"] = m["subgenre"].map(keep).fillna("")
    bad = set(m["group_override"]) - set(GROUPS) - {""}
    if bad:
        raise ValueError(f"unknown group(s) in group_override: {sorted(bad)}")
    path.parent.mkdir(parents=True, exist_ok=True)
    m.to_csv(path, index=False)
    return m


def load_map(path: Path = MAP_PATH) -> dict[str, str]:
    m = pd.read_csv(path, keep_default_na=False)
    final = m["group_override"].where(m["group_override"] != "", m["group_auto"])
    return dict(zip(m["subgenre"], final, strict=True))


def song_group(subgenres: str | None, mapping: dict[str, str]) -> str | None:
    """Most common group among a song's sub-genres; ties go to the earlier group in GROUPS."""
    if not subgenres:
        return None
    subs = [s.strip() for s in subgenres.split("|") if s.strip()]
    c = Counter(mapping.get(s, auto_group(s)[0]) for s in subs)
    if not c:
        return None
    # "other" only wins when nothing else is present
    if len(c) > 1:
        c.pop("other", None)
    best = max(c.values())
    return min((g for g, n in c.items() if n == best), key=GROUPS.index)


def assign(genres: pd.Series, mapping: dict[str, str] | None = None) -> pd.Series:
    mapping = mapping if mapping is not None else load_map()
    uniq = {g: song_group(g, mapping) for g in genres.dropna().unique()}
    return genres.map(uniq).astype("string")


def main() -> None:
    cn = pd.read_parquet("data/interim/chordonomicon.parquet", columns=["spotify_genres",
                                                                       "main_genre"])  # fmt: skip
    m = build_map(cn["spotify_genres"])
    w = m.groupby("rule")["n_songs"].sum() / m["n_songs"].sum()
    print("sub-genre song-mentions by rule:\n", w.round(3).to_string())
    print("\nlargest unmatched:\n", m[m["rule"] == "unmatched"].head(25).to_string(index=False))
    g = assign(cn["spotify_genres"])
    print("\nsong groups:\n", g.value_counts(dropna=False).to_string())
    print("\nvs main_genre:\n", pd.crosstab(cn["main_genre"], g).to_string())


if __name__ == "__main__":
    main()
