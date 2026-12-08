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

## Staff admin panel

Apply migrations before deploying the API and frontend changes. Grant staff access to an
existing Cinera account by username, using the backend's usual database configuration.

```bash
uv run piccolo migrations forwards all
uv run python -m app.staff grant <username>
```

Sign in to Cinera and open `/admin` to view users, written reviews, lists, films, and articles.
Staff can publish an article from `/admin/articles/new`. Cinera records the signed-in
staff member as the author and makes the article public immediately.
The film editor records the actor, time, and before/after field values in `movie_edits`.
To remove privileges, run
`uv run python -m app.staff revoke <username>`. Revocation takes effect on the next admin
request, including for a user who is already signed in.

Movie posters and backdrops, article covers, and inline article images accept JPEG, PNG, WebP
and GIF uploads up to 5 MiB each. Uploads are public and stored in PostgreSQL as
content-addressed assets. Removing an image in an editor detaches it from that record after
saving. Stored assets remain available for other records that reference them.
