"""Text normalisation for matching song titles and artist names across sources."""

from __future__ import annotations

import re
import unicodedata

# Credit separators, most specific first. "With" and "&"/"And" are ambiguous (band names), so
# callers keep the full credit as a candidate alongside the split pieces.
FEATURE_RE = re.compile(r"\s+\(?(?:featuring|feat\.?|ft\.?|duet with|with)\s+", re.I)
SPLIT_RE = re.compile(r"\s*(?:,|&|\band\b|\bx\b|/|\+)\s*", re.I)

TITLE_JUNK_RE = re.compile(
    r"\s*[-–(\[]\s*(?:\d{4}\s+)?(?:remaster(?:ed)?|re-?recorded|mono|stereo|single|radio edit|"
    r"live|version|edit|mix|remix|from|feat\.?|featuring|with)\b.*$",
    re.I,
)


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def norm(s: str | None) -> str:
    """Lowercase, strip accents, '&'->'and', drop punctuation and leading 'the', squash spaces."""
    if s is None or (isinstance(s, float) and s != s):
        return ""
    s = strip_accents(str(s)).lower()
    s = s.replace("&", " and ").replace("$", "s")
    s = re.sub(r"['\u2018\u2019\u02bc`\u00b4]", "", s)  # straight and curly apostrophes
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return re.sub(r"^the ", "", s)


def norm_title(s: str | None) -> str:
    """Normalise a song title, dropping version suffixes like '- Remastered 2011' or '(Live)'."""
    if s is None or (isinstance(s, float) and s != s):
        return ""
    return norm(TITLE_JUNK_RE.sub("", str(s)))


def primary_artist(credit: str) -> str:
    """'A Featuring B' -> 'A'; 'A With The C' -> 'A'."""
    return FEATURE_RE.split(credit, maxsplit=1)[0].strip()


def artist_candidates(credit: str | None) -> list[str]:
    """All normalised name candidates for a credit: full credit, primary artist, split pieces."""
    if not credit:
        return []
    out = [credit, primary_artist(credit)]
    for part in FEATURE_RE.split(credit):
        out.extend(p.strip("() ") for p in SPLIT_RE.split(part) if p.strip("() "))
    seen, result = set(), []
    for c in out:
        n = norm(c)
        if n and n not in seen:
            seen.add(n)
            result.append(n)
    return result
