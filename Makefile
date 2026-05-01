# ---------------------------------------------------------------
# MPaaS — convenience targets. Run `make help` for the full list.
# ---------------------------------------------------------------

SHELL := /bin/bash
COMPOSE := docker compose
BACKEND := backend
FRONTEND := frontend

.PHONY: help bootstrap up up-build down restart logs ps \
        backend-shell worker-shell migrate revision \
        test lint format clean

help: ## Show this help.
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
	awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

bootstrap: ## Copy .env.example -> .env if missing.
	@[ -f .env ] || cp .env.example .env
	@echo "✓ .env ready. Edit secrets before running in prod."

up: bootstrap ## Start the full stack (detached).
	$(COMPOSE) up -d

up-build: bootstrap ## Rebuild images and start.
	$(COMPOSE) up -d --build

down: ## Stop containers (keeps volumes).
	$(COMPOSE) down

nuke: ## Stop + remove volumes (destroys data).
	$(COMPOSE) down -v

restart: down up ## Restart everything.

logs: ## Tail logs from all services.
	$(COMPOSE) logs -f --tail=200

ps: ## Show service status.
	$(COMPOSE) ps

backend-shell: ## Open a shell in the API container.
	$(COMPOSE) exec api bash

worker-shell: ## Open a shell in the Celery worker.
	$(COMPOSE) exec worker bash

migrate: ## Apply Alembic migrations.
	$(COMPOSE) exec api alembic upgrade head

revision: ## Create a new Alembic revision: make revision m="message"
	$(COMPOSE) exec api alembic revision --autogenerate -m "$(m)"

test: ## Run backend tests.
	$(COMPOSE) exec api pytest -q

lint: ## Lint Python.
	$(COMPOSE) exec api ruff check app

format: ## Format Python.
	$(COMPOSE) exec api ruff format app

clean: ## Remove caches and build artifacts.
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name .pytest_cache -exec rm -rf {} +
	find . -type d -name .ruff_cache -exec rm -rf {} +
