.PHONY: all setup data build models figures app report test lint clean progress

PY := uv run python

all: data build models figures app report

setup:
	uv sync

data:            ## P02–P04, P09: download raw sources
	$(PY) -m hs.ingest.chordonomicon
	$(PY) -m hs.ingest.mcgill
	$(PY) -m hs.ingest.hot100

build:           ## P05–P11: parse, key, roman, measures, metadata, filters, joins
	$(PY) -m hs.build.measures
	$(PY) -m hs.build.metadata build   # uses cached API responses (P09)
	$(PY) -m hs.build.dedup
	$(PY) -m hs.build.joins

models:          ## P13–P18
	$(PY) -m hs.models.trends
	$(PY) -m hs.models.decomposition
	$(PY) -m hs.models.loops
	$(PY) -m hs.models.mcgill_validation
	$(PY) -m hs.models.success
	$(PY) -m hs.models.robustness

figures:         ## P19
	$(PY) -m hs.viz.figures

app:             ## P20 song explorer (static Quarto + Observable JS)
	$(PY) -m hs.build.app_data
	quarto render app/

report:          ## P21
	quarto render report/

test:
	uv run pytest

lint:
	uv run ruff check src tests
	uv run ruff format --check src tests

clean:
	rm -rf data/interim/* data/processed/* report/_site

progress:        ## live progress bars for the P09 API jobs (Ctrl-C to quit)
	uv run python -m hs.progress
