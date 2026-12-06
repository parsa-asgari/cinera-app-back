# cinera-back

FastAPI + Piccolo ORM backend (PostgreSQL).

## Setup
```bash
cp .env.example .env
docker compose up -d                          # Postgres on localhost:5433
uv sync
uv run piccolo migrations forwards all
uv run uvicorn app.main:app --reload          # http://localhost:8000/docs
```

For a fresh development database, run `uv run python -m app.seed` after migrating.
The seed command replaces the catalog and community data in the configured database.
Sign in with `<username>@philmera.test` and the configured `SEED_PASSWORD`.

The Next.js server uses `CINERA_API_URL` (default `http://127.0.0.1:8000/api/v1`).
Configure it in the frontend environment if FastAPI runs at a different address.

## Common commands
```bash
uv run piccolo migrations new core --auto     # after changing tables.py
uv run piccolo migrations forwards core
uv run pytest
uv run ruff check .
```
