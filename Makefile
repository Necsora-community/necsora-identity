.PHONY: install dev test lint format up dev-secrets up-secrets spec-init

# Command of your secret manager that runs a program with the secrets as
# environment variables. It is placed right before the program to start.
SECRETS_RUN ?=

# Versions used by `make spec-init`
SPEC_KIT_VERSION ?= v1.4.7
SPEC_KIT_TDD_VERSION ?= 2.0.1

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

# Like `dev` and `up`, with the secrets taken from your secret manager
dev-secrets: check-secrets-run
	cd backend && $(SECRETS_RUN) \
	uvicorn necsora_identity.main:build_app --factory --reload --port 8080

up-secrets: check-secrets-run
	$(SECRETS_RUN) docker compose up --build

check-secrets-run:
	@test -n '$(SECRETS_RUN)' || { echo 'Set SECRETS_RUN to the run command of your secret manager (see README, "Secrets")'; exit 1; }

# Spec Kit is already set up (.specify/). This adds the TDD extension (d0whc3r/spec-kit-tdd).
# Interactive on purpose: review what Spec Kit asks before approving the extension.
spec-init:
	uvx --from git+https://github.com/github/spec-kit.git@$(SPEC_KIT_VERSION) \
		specify extension add tdd --from \
		https://github.com/d0whc3r/spec-kit-tdd/releases/download/v$(SPEC_KIT_TDD_VERSION)/tdd-$(SPEC_KIT_TDD_VERSION).zip

.PHONY: frontend-install frontend-dev frontend-check api-types

frontend-install:
	npm --prefix frontend ci

# http://localhost:5173, with the backend started by `make dev` or `make up`
frontend-dev:
	npm --prefix frontend run dev

frontend-check:
	npm --prefix frontend run lint
	npm --prefix frontend test
	npm --prefix frontend run build

# TypeScript types of this component's API
api-types:
	npm --prefix frontend run api-types
