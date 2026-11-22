import pytest

from hs.textnorm import artist_candidates, norm, norm_title, primary_artist


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("The Beatles", "beatles"),
        ("Beyoncé", "beyonce"),
        ("Simon & Garfunkel", "simon and garfunkel"),
        ("Guns N' Roses", "guns n roses"),
        ("You\u2019ve Got a Friend", "youve got a friend"),
        ("Ke$ha", "kesha"),
        ("  AC/DC ", "ac dc"),
        (None, ""),
    ],
)
def test_norm(raw, expected):
    assert norm(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Let It Be - Remastered 2009", "let it be"),
        ("Hey Jude (Remastered 2015)", "hey jude"),
        ("Purple Rain - Live", "purple rain"),
        ("Old Town Road (feat. Billy Ray Cyrus) - Remix", "old town road"),
        ("Don't Stop Me Now", "dont stop me now"),
        ("(I Can't Get No) Satisfaction", "i cant get no satisfaction"),
    ],
)
def test_norm_title(raw, expected):
    assert norm_title(raw) == expected


def test_primary_artist():
    assert primary_artist("Lil Nas X Featuring Billy Ray Cyrus") == "Lil Nas X"
    assert primary_artist("Elvis Presley With The Jordanaires") == "Elvis Presley"
    assert primary_artist("Babyface (Featuring Toni Braxton)") == "Babyface"
    assert "toni braxton" in artist_candidates("Babyface (Featuring Toni Braxton)")


def test_artist_candidates_keeps_full_credit_and_pieces():
    c = artist_candidates("Earth, Wind & Fire")
    assert c[0] == "earth wind and fire"  # full band name survives
    assert "earth" in c  # pieces also present; matching prefers longer candidates
    c = artist_candidates("Drake Featuring Rihanna & Future")
    assert {"drake", "rihanna", "future"} <= set(c)
    assert artist_candidates(None) == []
