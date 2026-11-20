import importlib

import pytest

MODULES = [
    "hs.ingest.chordonomicon",
    "hs.ingest.mcgill",
    "hs.ingest.hot100",
    "hs.build.parse_chords",
    "hs.build.key_estimate",
    "hs.build.roman",
    "hs.build.measures",
    "hs.build.joins",
    "hs.models.trends",
    "hs.models.decomposition",
    "hs.models.success",
    "hs.viz.theme",
    "hs.viz.figures",
]


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name):
    importlib.import_module(name)
