# ------------------------------------------------------------------------------
# IMPORTANT NOTE:
# This file requires tabs to work properly, do not substitute them with spaces.
# ------------------------------------------------------------------------------

SHELL := /bin/bash


prepare:
	./scripts/secrets.sh


build-prod-server:
	docker compose -f docker-compose.deploy.yml build app


serve-prod-server:
	docker compose -f docker-compose.deploy.yml up -d

server-down:
	docker compose down

build-dev-server:
	docker compose build

serve-dev-server:
	docker compose up -d 

stop:
	docker compose down

test-lint: lint
	docker compose run --rm --no-deps server test_lint



lint:
	pre-commit run --all-files


format-server:
	docker compose run --rm --no-deps server python -m ruff format



# Django commands
start-app:
	docker compose run --rm server manage startapp $(app)



db-prepare:
	docker compose up -d db && \
	docker compose run --rm --no-deps server manage makemigrations

db-migrate:
	docker compose up -d db && \
	docker compose run --rm --no-deps server manage migrate

db-backup:
	docker compose up -d db && \
	docker compose run --rm --no-deps server backup_db

db-restore:
	docker compose up -d db && \
	docker compose run --rm --no-deps server restore_dump



db-prepare-prod:
	docker compose up -d db && \
	docker compose run --rm --no-deps app manage makemigrations

db-migrate-prod:
	docker compose up -d db && \
	docker compose run --rm --no-deps app manage migrate

db-backup-prod:
	docker compose up -d db && \
	docker compose -f docker-compose.deploy.yml run --rm --no-deps app backup_db

db-restore-prod:
	docker compose up -d db && \
	docker compose -f docker-compose.deploy.yml run --rm --no-deps app restore_dump