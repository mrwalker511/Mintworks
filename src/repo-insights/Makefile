.PHONY: check test lint types bandit audit

# Every tool runs from uv.lock. `--locked` fails if the lock is out of date.
RUN := uv run --locked

check: test lint types bandit audit
	@echo "server check passed"

test:
	$(RUN) pytest -q --cov --cov-report=term-missing

lint:
	$(RUN) ruff check .

types:
	$(RUN) mypy

bandit:
	$(RUN) bandit -q -r src

audit:
	@reqs=$$(mktemp) && trap 'rm -f "$$reqs"' EXIT && \
	uv export --locked --quiet --no-emit-project --format requirements-txt --output-file "$$reqs" && \
	$(RUN) pip-audit --disable-pip --require-hashes -r "$$reqs"
