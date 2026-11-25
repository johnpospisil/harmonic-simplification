from hs.build.genres import GROUPS, auto_group, song_group


def test_rules_and_overrides():
    assert auto_group("dance pop")[0] == "pop"  # override beats the electronic rule
    assert auto_group("southern gospel")[0] == "gospel"
    assert auto_group("christian alternative rock")[0] == "christian"
    assert auto_group("progressive house")[0] == "electronic"
    assert auto_group("symphonic rock")[0] == "prog"
    assert auto_group("vocal jazz")[0] == "jazz"
    assert auto_group("quiet storm")[0] == "r&b/soul"
    assert auto_group("southern hip hop")[0] == "hip hop"
    assert auto_group("bluegrass")[0] == "country"
    assert auto_group("zzz unknown")[0] == "other"
    assert {auto_group(s)[0] for s in ["indie rock", "metalcore", "pop punk"]} == {
        "alternative", "metal", "punk",
    }  # fmt: skip


def test_song_group_majority_tie_break_and_other():
    m = {"a": "rock", "b": "rock", "c": "jazz", "d": "other"}
    assert song_group("a|b|c", m) == "rock"
    assert song_group("a|c", m) == "jazz"  # tie -> earlier in GROUPS
    assert GROUPS.index("jazz") < GROUPS.index("rock")
    assert song_group("d|a", m) == "rock"  # "other" only wins alone
    assert song_group("d", m) == "other"
    assert song_group("", m) is None and song_group(None, m) is None
