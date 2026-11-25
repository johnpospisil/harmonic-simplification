import pandas as pd

from hs.build.joins import accept, artist_score, match, numbers, title_score


def test_title_score_strips_versions_and_checks_numbers():
    assert title_score("Oceans (Where Feet May Fail) - Radio Version",
                       "Oceans (Where Feet May Fail)") == 100  # fmt: skip
    assert (
        title_score("Another Brick in the Wall, Pt. 2", "Another Brick In The Wall (Part II)") > 90
    )
    assert title_score("The Unforgiven III", "The Unforgiven II") == 0
    assert title_score("Revolution 1 - Remastered 2009", "Revolution") == 0
    assert title_score("Let Go", "Let's Go") == 0  # too short to trust
    assert numbers("independent women part i") == numbers("independent women pt 1")


def test_artist_score_subset_and_surname_traps():
    assert artist_score("reba", "reba mcentire") == 100
    assert artist_score("four seasons", "4 seasons") == 100
    assert artist_score("rick nelson", "ricky nelson") > 85
    assert artist_score("graham nash", "crosby stills nash and young") < 85
    assert artist_score("who", "guess who") < 85
    assert artist_score("rob thomas", "bj thomas") < 85


def test_match_passes_and_accept():
    songs = pd.DataFrame({
        "id": [1, 2, 3, 4],
        "title_norm": ["hey jude", "smokey mountain rain", "purple haze", "lean on me"],
        "track_title": ["Hey Jude", "Smokey Mountain Rain", "Purple Haze", "Lean on Me"],
        "artist_name": ["The Beatles", "Ronnie Milsap", "Jimi Hendrix", "Aretha Franklin"],
    })  # fmt: skip
    targets = pd.DataFrame({
        "song_key": ["a", "b", "c", "d"],
        "title_norm": ["hey jude", "smoky mountain rain", "purple haze", "lean on me"],
        "title_raw": ["Hey Jude", "Smoky Mountain Rain", "Purple Haze", "Lean On Me"],
        "artist_norm": ["beatles", "ronnie milsap", "jimi hendrix experience", "kirk franklin"],
    })  # fmt: skip
    m = match(songs, targets).set_index("id")
    assert m.loc[1, "match_type"] == "exact"
    assert m.loc[2, "match_type"] == "fuzzy_title"
    assert m.loc[3, "match_type"] == "fuzzy_artist" and m.loc[3, "score"] == 100
    ok = accept(m.reset_index()).set_index("id")
    assert set(ok.index) == {1, 2, 3}  # Aretha vs Kirk Franklin rejected
