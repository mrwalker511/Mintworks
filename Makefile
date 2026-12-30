.PHONY: check node test lint types bandit audit secrets servers evals

# Every check below is real. Nothing is stubbed. Checks that cannot run in `make check` are
# listed in harness/README.md under "Not automatable here".
# The coverage threshold lives only in pyproject.toml ([tool.coverage.report] fail_under).
CODE_DIRS := harness ci
# Each is a complete project with its own lockfile, settings and `make check`.
SERVERS := templates/server src/repo-insights

check: node test lint types bandit audit secrets servers
	@echo "make check passed"

# Check 4. Not part of `check`: it can call a paid API. Usage: make evals SUITE=repo-insights
evals:
	python -m harness.evals $(SUITE)

node:
	python -m harness node

test:
	pytest -q --cov --cov-report=term-missing

lint:
	ruff check .

types:
	mypy tests $(CODE_DIRS)

bandit:
	bandit -q -c pyproject.toml -r $(CODE_DIRS)

audit:
	pip-audit -r requirements-dev.txt

secrets:
	@command -v gitleaks >/dev/null || { echo "gitleaks is not installed. See harness/README.md"; exit 1; }
	gitleaks detect --source . --no-banner

# Run each server's own checks on a copy outside the repo, from its lockfile. This proves that it
# needs nothing from this repo, and that a project made from the template passes with no edits.
servers: $(SERVERS:%=%/check)

%/check:
	@dir=$$(mktemp -d) && trap 'rm -rf "$$dir"' EXIT && \
	git ls-files -coz --exclude-standard $* | tar --null -T - -cf - | tar -xf - -C "$$dir" && \
	$(MAKE) --no-print-directory -C "$$dir/$*" check
