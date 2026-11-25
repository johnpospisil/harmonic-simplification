import pandas as pd

from hs.build.metadata import corrected_dates, flag_uncertain
from hs.ingest.musicbrainz import build_query, earliest_match, title_core


def test_corrected_date_takes_earliest_source():
    df = pd.DataFrame(
        {
            "release_year": [2011, 1995, 2019, None, None],
            "hot100_first_date": ["1971-08-07", None, None, "1980-01-05", None],
            "mb_date": ["1972", "1995-03-01", None, None, None],
            "mb_looked_up": [True, True, False, False, None],
            "hot100_key": ["k", None, None, "k2", None],
        }
    )
    out = corrected_dates(df)
    assert list(out["year_corrected"].iloc[:4]) == [1971, 1995, 2019, 1980]
    assert out["year_corrected"].isna().iloc[4]  # no date anywhere
    src = ["hot100", "chordonomicon", "chordonomicon", "hot100"]
    assert list(out["year_source"].iloc[:4]) == src and out["year_source"].isna().iloc[4]
    assert out["year_shift"].iloc[0] == 40
    assert list(out["date_checked"]) == [True, True, False, True, False]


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
    # entries: live rec 1960, release 1968-08-30, rec 1983 -> second-earliest wins
    assert r["mb_date"] == "1968-08-30" and r["mb_n_releases"] == 3
    one = {"recordings": [body["recordings"][1]]}
    assert earliest_match(one, "Hey Jude", "The Beatles")["mb_date"] == "1968-08-30"
    assert earliest_match(None, "x", "y")["mb_date"] is None


def test_earliest_match_ignores_one_stray_early_release():
    rec = {"title": "Lips Of An Angel", "id": "r1", "artist-credit": [{"name": "Hinder"}],
           "releases": [{"id": "a", "date": "1995-01-01"}, {"id": "b", "date": "2005-09-27"},
                        {"id": "c", "date": "2006-03-01"}]}  # fmt: skip
    assert earliest_match({"recordings": [rec]}, "Lips Of An Angel", "Hinder")["mb_date"] == (
        "2005-09-27"
    )


def test_flag_uncertain_marks_late_unchecked_songs_only():
    df = pd.DataFrame(
        {
            "spotify_artist_id": ["a"] * 6,
            "release_year": [1970, 1971, 1972, 1973, 2015, 2016],
            "date_checked": [False, False, False, False, False, True],
        }
    )
    out = flag_uncertain(df)
    assert list(out["date_uncertain"]) == [False, False, False, False, True, False]
