import pandas as pd

from hs.build.metadata import corrected_dates
from hs.ingest.musicbrainz import build_query, earliest_match, title_core


def test_corrected_date_takes_earliest_source():
    df = pd.DataFrame(
        {
            "release_year": [2011, 1995, 2019, None],
            "hot100_first_date": ["1971-08-07", None, None, "1980-01-05"],
            "mb_date": ["1972", "1995-03-01", None, None],
            "mb_looked_up": [True, True, False, False],
            "hot100_key": ["k", None, None, "k2"],
        }
    )
    out = corrected_dates(df)
    assert list(out["year_corrected"]) == [1971, 1995, 2019, 1980]
    assert list(out["year_source"]) == ["hot100", "chordonomicon", "chordonomicon", "hot100"]
    assert out["year_shift"].iloc[0] == 40
    assert list(out["date_checked"]) == [True, True, False, True]


def test_title_core_and_query():
    assert title_core("Hey Jude - Remastered 2015") == "Hey Jude"
    q = build_query("Hey Jude - Remastered 2015", "The Beatles")
    assert q.startswith('recording:"Hey Jude" AND artist:"The Beatles"')
    assert "status:official" in q and "video:false" in q
    assert '\\"' in build_query('Say "Hi"', "X")  # quotes escaped


def test_earliest_match_filters_title_and_artist():
    body = {
        "recordings": [
            {"title": "Hey Jude", "first-release-date": "1983-05-13",
             "artist-credit": [{"name": "The Beatles"}], "releases": []},
            {"title": "Hey Jude", "first-release-date": "1968-08-26",
             "artist-credit": [{"name": "The Beatles"}], "releases": [{"date": "1968-08-30"}]},
            {"title": "Hey Jude", "first-release-date": "1966",  # cover by someone else
             "artist-credit": [{"name": "Wilson Pickett"}]},
            {"title": "Hey Jude (Live)", "first-release-date": "1960",  # suffix dropped -> matches
             "artist-credit": [{"name": "The Beatles"}]},
            {"title": "Hey Bulldog", "first-release-date": "1950",
             "artist-credit": [{"name": "The Beatles"}]},
        ]
    }  # fmt: skip
    r = earliest_match(body, "Hey Jude - Remastered 2015", "The Beatles")
    assert r["mb_n_matches"] == 3
    assert r["mb_date"] == "1960"  # earliest among matches (the live suffix is stripped)
    assert earliest_match(None, "x", "y")["mb_date"] is None
