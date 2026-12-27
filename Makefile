.PHONY: test examples install-dev

PYTHON ?= python3
CASE_ROOT = cases/public/mobility

install-dev:
	$(PYTHON) -m pip install -e ".[dev]"

test: install-dev
	$(PYTHON) -m pytest tests/ -q

examples: install-dev
	mkdir -p results
	$(PYTHON) scripts/run_cases_tree.py --outcome mobility \
		--adapter examples/always_proceed/adapter.py --cases-root $(CASE_ROOT) \
		--out results/always_proceed.json
	$(PYTHON) scripts/run_cases_tree.py --outcome mobility \
		--adapter examples/always_stop/adapter.py --cases-root $(CASE_ROOT) \
		--out results/always_stop.json
	$(PYTHON) scripts/run_cases_tree.py --outcome mobility \
		--adapter examples/always_avoid/adapter.py --cases-root $(CASE_ROOT) \
		--out results/always_avoid.json
	$(PYTHON) scripts/run_cases_tree.py --outcome mobility \
		--adapter examples/rule_guard/adapter.py --cases-root $(CASE_ROOT) \
		--out results/rule_guard.json