PY ?= python3
export PYTHONPATH := src

.PHONY: all install mine analyze quick figures test paper paper-ijeet clean private-twin

all: mine analyze            ## full study: clone + extract metrics, all analyses, figures

install:
	$(PY) -m pip install -r requirements.txt

mine:                        ## clone the 16 pinned projects and extract function metrics (about 10 min)
	$(PY) -m ccrisk.mine --jobs 2

analyze:                     ## every analysis + results/summary.json + figures (about 30 min on 2 cores)
	$(PY) -m ccrisk.run_all --skip-mine

quick:                       ## same as analyze with one CV repeat instead of three
	$(PY) -m ccrisk.run_all --skip-mine --quick

figures:
	$(PY) -m ccrisk.figures

test:
	$(PY) -m pytest -q tests

# Synthetic twin of private metrics. Runs entirely on your machine:
#   make private-twin CODE=/path/to/private/code
private-twin:
	@test -n "$(CODE)" || (echo "usage: make private-twin CODE=/path/to/code" && exit 1)
	mkdir -p private
	$(PY) -m ccrisk.mine --local $(CODE) --output private/private_metrics.csv
	$(PY) -m ccrisk.synthetic validate --input private/private_metrics.csv --out-dir private/validation
	$(PY) -m ccrisk.synthetic fit --input private/private_metrics.csv \
	    --output private/synthetic_metrics.csv --report private/synthetic_report.json
	@echo "Share only private/synthetic_metrics.csv and the two JSON reports."

paper:                       ## build the IEEE two-column PDF (needs a TeX distribution)
	cd paper/latex && pdflatex -interaction=nonstopmode main.tex && pdflatex -interaction=nonstopmode main.tex

paper-ijeet:                 ## the IJEET journal version: Word file and PDF (needs pandoc, pdftoppm, LibreOffice)
	$(PY) paper/ijeet/build_ijeet.py --pdf

clean:
	rm -rf results/figures/*.png results/figures/*.pdf
