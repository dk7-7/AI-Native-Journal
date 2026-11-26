.PHONY: dev test migrate seed

dev:
	docker compose up --build

test:
	cd backend && uv run pytest

migrate:
	cd backend && uv run alembic upgrade head

seed:
	cd backend && uv run python -m scripts.seed