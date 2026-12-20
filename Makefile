.PHONY: install dev test lint format up spec-init

# Versions used by `make spec-init`
SPEC_KIT_VERSION ?= v1.4.7
SPEC_KIT_TDD_VERSION ?= 2.0.1
AI ?= claude

install:
	cd backend && pip install -e ".[dev]"

dev:
	cd backend && AUTH_MODE=none DB_URL=sqlite:///./dev.db LOG_LEVEL=debug \
	uvicorn necsora_identity.main:build_app --factory --reload --port 8080

test:
	cd backend && pytest

lint:
	cd backend && ruff check .
	cd backend && ruff format --check .

format:
	cd backend && ruff check --fix .
	cd backend && ruff format .

up:
	docker compose up --build

# Spec-driven development: GitHub Spec Kit + the TDD extension (d0whc3r/spec-kit-tdd).
# Interactive on purpose: review what Spec Kit asks before approving the extension.
spec-init:
	uvx --from git+https://github.com/github/spec-kit.git@$(SPEC_KIT_VERSION) \
		specify init --here --integration $(AI) --script sh
	uvx --from git+https://github.com/github/spec-kit.git@$(SPEC_KIT_VERSION) \
		specify extension add tdd --from \
		https://github.com/d0whc3r/spec-kit-tdd/releases/download/v$(SPEC_KIT_TDD_VERSION)/tdd-$(SPEC_KIT_TDD_VERSION).zip
