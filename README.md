# cinera-back

FastAPI + Piccolo ORM backend (PostgreSQL).

## Setup
```bash
cp .env.example .env
docker compose up -d                          # Postgres on localhost:5433
uv sync
uv run piccolo migrations forwards core
uv run uvicorn app.main:app --reload          # http://localhost:8000/docs
```

## Common commands
```bash
uv run piccolo migrations new core --auto     # after changing tables.py
uv run piccolo migrations forwards core
uv run pytest
uv run ruff check .
```
