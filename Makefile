.PHONY: app setup setup-models models dev start build doctor test test-models connect-crosscheck e2e manual-shots lint types fixtures mcp-config backup

VENV := .venv/bin

setup: ## Install everything that has a lockfile
	uv sync --frozen
	uv sync --frozen --project packages/model-runners
	npm ci --prefix apps/web
	npm run build --prefix apps/web
	@echo "Listo. Descarga los modelos con «make models» o desde Ajustes, y abre la app con «make start»."

setup-models:
	uv sync --frozen --project packages/model-runners

models: ## Download weights after asking
	$(VENV)/python scripts/download_models.py

app: ## Create ~/Applications/MusicLens.app (Dock launcher, no terminal)
	./scripts/install_app.sh

dev:
	$(VENV)/python scripts/run.py dev

start:
	$(VENV)/python scripts/run.py start

build:
	npm run build --prefix apps/web

doctor:
	$(VENV)/musiclens-doctor

lint:
	$(VENV)/ruff check .
	npm run lint --prefix apps/web
	npm run typecheck --prefix apps/web

test: lint ## Everything that runs without internet or weights
	$(VENV)/pytest -q
	npm run test --prefix apps/web

MODELS_DIR ?= $(HOME)/Library/Application Support/MusicLens/models

test-models: fixtures ## Real models on the fixtures; needs «make models»
	$(VENV)/python scripts/evaluate_models.py --models-dir "$(MODELS_DIR)" --out docs/model-evaluation.json

connect-crosscheck: ## SynthMate's real Connect client against a temporary MusicLens (needs ../SynthMate, Node 24)
	./scripts/connect_crosscheck.sh

e2e: build fixtures
	npm run e2e --prefix apps/web

manual-shots: build fixtures ## Real screenshots for the integrated manual (apps/web/public/manual/shots)
	MANUAL_SHOTS=1 npm run e2e --prefix apps/web -- manual.spec.ts
	npm run build --prefix apps/web

types: ## Regenerate the TypeScript contracts from OpenAPI
	$(VENV)/python scripts/export_openapi.py
	npm run types --prefix apps/web

fixtures:
	$(VENV)/python -m musiclens_engine.fixtures

mcp-config:
	@$(VENV)/python scripts/mcp_config.py

backup:
	./scripts/backup.sh
