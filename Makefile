# make setup   once
# make data    generate the company, run the ABAP, run the Spark notebooks, compute the evidence (about 4 minutes)
# make test    all checks; the warehouse tests need SQL Server 2022 on localhost:14333 (see microsoft-fabric/tests/local_warehouse.py)

PY ?= python3
export PYTHONPATH := python

.PHONY: setup data abap generate spark evidence contract test site

setup:
	$(PY) -m pip install -r requirements.txt
	cd sap-s4hana && npm ci

abap:
	cd sap-s4hana && $(PY) tools/make_sidecars.py && npx abap_transpile abap_transpile.json

generate:
	$(PY) -m w2b.generate

spark:
	$(PY) microsoft-fabric/tests/run_local.py --export data/lake

contract:
	$(PY) -m w2b.contract

evidence:
	$(PY) -m w2b.story
	$(PY) -m w2b.trace
	$(PY) -m w2b.figures
	$(PY) -m w2b.site_data

data: abap generate
	$(PY) -m w2b.land
	$(MAKE) spark contract evidence

test:
	mkdir -p build
	$(PY) -m w2b.contract --check
	$(PY) -m pytest tests -q --junitxml build/tests.xml

site:
	cd site && npm ci && npm run build
