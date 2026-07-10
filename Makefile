.PHONY: install test lint format typecheck check run api frontend-install frontend-dev frontend-build

install:
	py -3.11 -m pip install -e ".[dev]"

test:
	py -3.11 -m pytest

lint:
	py -3.11 -m ruff check .

format:
	py -3.11 -m ruff format .

format-check:
	py -3.11 -m ruff format --check .

typecheck:
	py -3.11 -m mypy app

check: lint format-check typecheck test

run:
	py -3.11 -m app.main

api:
	py -3.11 -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

frontend-install:
	cd frontend && npm install

frontend-dev:
	cd frontend && npm run dev

frontend-build:
	cd frontend && npm run build
