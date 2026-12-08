# ANC Bridge. Targets after `test` run the modules built in later phases.
PYTHON ?= python3.11

ifeq ($(OS),Windows_NT)
PY := .venv/Scripts/python
else
PY := .venv/bin/python
endif

.PHONY: setup test kb v1 v2 eval charts app memo all offline-demo

setup:
	$(PYTHON) -m venv .venv
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements.txt

test:
	$(PY) -m pytest -q

kb:
	$(PY) -m pytest -q tests -k "kb or danger or test_set"

v1:
	$(PY) -m eval.run --version v1

v2:
	$(PY) -m eval.run --version v2

eval:
	$(PY) -m eval.score

charts:
	$(PY) -m eval.charts

app:
	$(PY) -m streamlit run app/app.py

memo:
	$(PY) -m memo.build_memo

all: test kb v1 v2 eval charts memo

offline-demo:
	OFFLINE=1 $(PY) -m src.engine --mode mother --weeks 20 "When is my next antenatal visit?"
	OFFLINE=1 $(PY) -m src.engine --mode midwife "When is my next antenatal visit?"
