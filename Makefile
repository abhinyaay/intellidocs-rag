# IntelliDocs — one target per thing you actually do.
SHELL := /bin/bash
COMPOSE := docker compose

.DEFAULT_GOAL := help

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN{FS=":.*?## "}{printf "  \033[1m%-14s\033[0m %s\n", $$1, $$2}'

.env: ## Create .env from the example if it is missing
	@test -f .env || (cp .env.example .env && echo "created .env")

up: .env ## Build and start the whole stack
	$(COMPOSE) up --build -d
	@echo
	@echo "  API  http://localhost:8000/docs"
	@echo "  UI   http://localhost:5173"
	@echo
	@echo "First boot downloads the embedding model (~130 MB). Watch it with 'make logs'."

down: ## Stop the stack, keep the data
	$(COMPOSE) down

clean: ## Stop the stack and delete the database and model cache
	$(COMPOSE) down -v

logs: ## Tail the API logs
	$(COMPOSE) logs -f api

samples: ## Regenerate the sample corpus into ./samples
	$(COMPOSE) run --rm --no-deps api python scripts/make_sample_docs.py /samples-out \
		|| python3 api/scripts/make_sample_docs.py samples

seed: ## Upload the sample corpus into the running stack
	./scripts/seed.sh

ask: ## Ask one question from the shell:  make ask Q="what are the payment terms?"
	@curl -sS -X POST http://localhost:8000/ask \
		-H 'content-type: application/json' \
		-d "$$(python3 -c 'import json,os;print(json.dumps({"question":os.environ["Q"]}))')" \
		| python3 -m json.tool

test: ## Run the API test suite in a container
	$(COMPOSE) run --rm --no-deps api python -m pytest -q

probe: ## Does it abstain when it should, and answer when it should?
	@./scripts/probe.sh

health: ## Show what the API thinks it is running
	@curl -sS http://localhost:8000/health | python3 -m json.tool

.PHONY: probe help up down clean logs samples seed ask test health
