# ANC Bridge. `make v2` runs the shipped engine, v2.1-final; frozen v2 runs through eval/run_frozen_v2.py.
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
	$(PY) -m playwright install chromium

test:
	$(PY) -m pytest -q

kb:
	$(PY) -m pytest -q tests -k "kb or danger or test_set"

v1:
	$(PY) -m eval.run --version v1

v2:
	$(PY) -m eval.run --version v2.1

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
	OFFLINE=1 $(PY) -m src.engine --mode mother --weeks 22 "When should I go for my next antenatal check-up?"
	OFFLINE=1 $(PY) -m src.engine --mode midwife --weeks 15 "When should a pregnant client in a malaria area start IPTp-SP, and how often is it given?"
	OFFLINE=1 $(PY) -m src.engine --mode mother --weeks 30 "SYNTHETIC demo: I have been bleeding from down there since this morning."
	OFFLINE=1 $(PY) -m src.engine --mode mother --weeks 20 "Do I have an infection?"
