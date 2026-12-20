.PHONY: check test lint types bandit audit secrets

# Stubs (print STUB, always pass until their input exists):
#   - coverage gate: stub while src/ and harness/ hold no .py files
#   - bandit: stub while src/ and harness/ hold no .py files
#   - pip-audit: stub while no requirements.txt exists (runtime deps do not exist yet)
CODE_PY := $(shell find src harness -name '*.py' 2>/dev/null)

check: test lint types bandit audit secrets
	@echo "make check passed"

test:
ifeq ($(strip $(CODE_PY)),)
	@echo "STUB: coverage gate skipped, no code in src/ or harness/ yet"
	pytest -q
else
	pytest -q --cov --cov-report=term-missing
endif

lint:
	ruff check .

types:
	mypy tests $(if $(strip $(CODE_PY)),src harness)

bandit:
	@if [ -n "$(strip $(CODE_PY))" ]; then bandit -q -c pyproject.toml -r src harness; \
	else echo "STUB: bandit skipped, no code in src/ or harness/ yet"; fi

audit:
	@if [ -f requirements.txt ]; then pip-audit -r requirements.txt; \
	else echo "STUB: pip-audit skipped, no requirements.txt yet"; fi

secrets:
	@if command -v gitleaks >/dev/null; then gitleaks detect --source . --no-banner; \
	else echo "WARNING: gitleaks not installed, secrets check NOT run (CI runs it)"; fi
