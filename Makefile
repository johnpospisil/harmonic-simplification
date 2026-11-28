.PHONY: all setup data fetch build eda models figures explorer report release test lint clean progress

PY := uv run python

# Rebuild everything from the raw downloads plus the cached API responses in data/raw/.
# No API calls: `make fetch` is the only target that queries Spotify or MusicBrainz.
all: data build eda models figures explorer report

setup:
	uv sync

data:            ## P02–P05: download raw sources (skipped when already present) + parse report
	$(PY) -m hs.ingest.chordonomicon
	$(PY) -m hs.ingest.mcgill
	$(PY) -m hs.ingest.hot100
	$(PY) -m hs.build.parse_chords

fetch:           ## P09 API jobs (slow: ~1 req/s, ~20 h from empty caches; resumable). Needs `make data`.
	$(PY) -m hs.ingest.musicbrainz --spotify-artists --max-artists 40000
	$(PY) -m hs.build.metadata targets
	$(PY) -m hs.ingest.oembed --ids data/raw/spotify/oembed_targets.txt
	$(PY) -m hs.build.metadata queries
	$(PY) -m hs.ingest.musicbrainz --queries data/raw/musicbrainz/mb_queries.parquet

build:           ## P06–P11: key, Roman numerals, measures, metadata, filters, joins
	$(PY) -m hs.build.key_estimate
	$(PY) -m hs.build.roman
	$(PY) -m hs.build.measures
	$(PY) -m hs.build.metadata build   # cached API responses only
	$(PY) -m hs.build.dedup
	$(PY) -m hs.build.joins

eda:             ## P12
	$(PY) -m hs.eda

models:          ## P13–P18
	$(PY) -m hs.models.trends
	$(PY) -m hs.models.decomposition
	$(PY) -m hs.models.loops
	$(PY) -m hs.models.mcgill_validation
	$(PY) -m hs.models.success
	$(PY) -m hs.models.robustness sections

figures:         ## P19
	$(PY) -m hs.viz.figures

explorer:        ## P20 song explorer data (page: report/explorer.qmd)
	$(PY) -m hs.build.app_data

report:          ## P21 article + explorer site
	quarto render report/

release:         ## P22 derived per-song measures (release/)
	$(PY) -m hs.release

test:
	uv run pytest

lint:
	uv run ruff check src tests
	uv run ruff format --check src tests

clean:           ## remove everything `make all` rebuilds (keeps data/raw and its API caches)
	rm -rf data/interim/* data/processed/* report/_site report/explorer-data release/*.csv.gz
	touch data/interim/.gitkeep data/processed/.gitkeep

progress:        ## live progress bars for the P09 API jobs (Ctrl-C to quit)
	uv run python -m hs.progress
