from hs.ingest.chordonomicon import parse_genres, split_tokens


def test_parse_genres():
    assert parse_genres("'pop rock' 'post-grunge'") == ["pop rock", "post-grunge"]
    assert parse_genres("") == []
    assert parse_genres(None) == []


def test_split_tokens():
    chords, sections = split_tokens("<intro_1> C G <verse_1> Amin F/A")
    assert chords == ["C", "G", "Amin", "F/A"]
    assert sections == ["<intro_1>", "<verse_1>"]
