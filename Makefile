.PHONY: dell-mcp doctor telemetry telemetry-record alert check setup dev demo seed db-upgrade types lint test build e2e
setup:
	cd backend && uv sync --frozen
	pnpm --dir frontend install --frozen-lockfile
	$(MAKE) db-upgrade

dev:
	backend/.venv/bin/python scripts/dev.py

demo:
	backend/.venv/bin/python scripts/dev.py --demo

telemetry:
	@python3 scripts/telemetry.py

telemetry-record:
	backend/.venv/bin/python scripts/telemetry.py record

dell-mcp:
	cd mcp-servers/dell && ../../backend/.venv/bin/python -m dell_mcp $(ARGS)

alert:
	@backend/.venv/bin/python scripts/alert.py $(or $(CASE),network)

doctor:
	@cd backend && .venv/bin/python -m app.doctor

check: lint test build

db-upgrade:
	cd backend && .venv/bin/alembic upgrade head

seed: db-upgrade
	cd backend && .venv/bin/python -m app.seed

types:
	cd backend && .venv/bin/python -m app.export
	pnpm --dir frontend types

lint:
	cd backend && .venv/bin/ruff check app migrations tests ../scripts ../mcp-servers && .venv/bin/ruff format --check app migrations tests ../scripts ../mcp-servers
	pnpm --dir frontend lint
	pnpm --dir frontend typecheck

test:
	cd backend && .venv/bin/python -m pytest -q
	pnpm --dir frontend test

build:
	pnpm --dir frontend build

e2e:
	pnpm --dir frontend exec playwright test
