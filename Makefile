.PHONY: check node test lint types bandit audit secrets template

# Every check below is real. Nothing is stubbed. Checks that cannot run in `make check` are
# listed in harness/README.md under "Not automatable here".
# The coverage threshold lives only in pyproject.toml ([tool.coverage.report] fail_under).
CODE_DIRS := harness ci $(if $(shell find src -name '*.py' 2>/dev/null),src)

check: node test lint types bandit audit secrets template
	@echo "make check passed"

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

# Run the server template's own checks on a copy outside the repo, from its lockfile. This proves
# that a project made from the template passes with no edits and needs nothing from this repo.
template:
	@dir=$$(mktemp -d) && trap 'rm -rf "$$dir"' EXIT && \
	git ls-files -coz --exclude-standard templates/server | tar --null -T - -cf - | tar -xf - -C "$$dir" && \
	$(MAKE) --no-print-directory -C "$$dir/templates/server" check
