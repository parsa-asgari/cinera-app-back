import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from app.apps.accounts.services import hash_password
from app.apps.catalog.schemas import STAR_VALUES
from app.apps.journal.schemas import ArticleBody
from app.config import settings
from app.db import fetch, fetchval, transaction

FIXTURES = Path(__file__).parent / "fixtures"

TABLES = [
    "article_likes", "article_movies", "articles",
    "list_likes", "list_entries", "film_lists",
    "review_likes", "reviews", "user_films", "favorites",
    "follows", "sessions", "movie_edits", "movies", "users", "image_assets",
]  # fmt: skip


def load_fixtures() -> dict[str, list[dict[str, Any]]]:
    names = ("users", "movies", "reviews", "lists", "articles")
    return {n: json.loads((FIXTURES / f"{n}.json").read_text()) for n in names}


def dangling_references(data: dict[str, list[dict[str, Any]]]) -> list[str]:
    """Every username or movie slug that a fixture uses but users/movies don't define."""
    users = {u["username"] for u in data["users"]}
    movies = {m["slug"] for m in data["movies"]}
    problems: list[str] = []

    def check(where: str, kind: str, value: str) -> None:
        if value not in (users if kind == "user" else movies):
            problems.append(f"{where}: unknown {kind} {value!r}")

    for u in data["users"]:
        for followee in u["following"]:
            check(f"follow {u['username']} -> {followee}", "user", followee)
        for shelf in ("favorites", "watched", "watchlist"):
            for slug in u[shelf]:
                check(f"user {u['username']} {shelf}", "movie", slug)
    for r in data["reviews"]:
        check(f"review {r['id']}", "user", r["username"])
        check(f"review {r['id']}", "movie", r["movieSlug"])
    for li in data["lists"]:
        check(f"list {li['id']} ({li['slug']})", "user", li["username"])
        for e in li["entries"]:
            check(f"list {li['id']} ({li['slug']})", "movie", e["movieSlug"])
    for a in data["articles"]:
        check(f"article {a['slug']}", "user", a["author"])
        film_blocks = [b["movieSlug"] for b in a["body"] if b["type"] == "film"]
        for slug in a["movieSlugs"] + film_blocks:
            check(f"article {a['slug']}", "movie", slug)
    return problems


def invalid_values(data: dict[str, list[dict[str, Any]]]) -> list[str]:
    problems = []
    for r in data["reviews"]:
        if r["rating"] is not None and r["rating"] not in STAR_VALUES:
            problems.append(f"review {r['id']}: rating {r['rating']} is not a half-star step")
    for a in data["articles"]:
        try:
            ArticleBody.validate_python(a["body"])
        except ValueError as exc:
            problems.append(f"article {a['slug']}: invalid body ({exc.__class__.__name__})")
    for u in data["users"]:
        if len(u["favorites"]) > 4:
            problems.append(f"user {u['username']}: more than 4 favorites")
    return problems


async def load(data: dict[str, list[dict[str, Any]]], password: str) -> dict[str, int]:
    d = date.fromisoformat
    async with transaction():
        await fetch(f"TRUNCATE {', '.join(TABLES)} RESTART IDENTITY CASCADE")

        user_ids: dict[str, int] = {}
        for u in data["users"]:
            user_ids[u["username"]] = await fetchval(
                "INSERT INTO users (email, username, display_name, password_hash, avatar, bio, "
                "location, joined_at, is_active, created_at) "
                "VALUES ({}, {}, {}, {}, {}, {}, {}, {}, true, now()) RETURNING id",
                f"{u['username']}@philmera.test",
                u["username"],
                u["displayName"],
                hash_password(password),
                u["avatar"],
                u["bio"],
                u["location"],
                d(u["joinedAt"]),
            )

        movie_ids: dict[str, int] = {}
        for m in data["movies"]:
            movie_ids[m["slug"]] = await fetchval(
                "INSERT INTO movies (slug, title, farsi_title, year, runtime, rating, genres, "
                'tagline, synopsis, director, "cast", banner, poster, score, tmdb_id, downloads, '
                "documentaries, soundtrack_composer, soundtrack_tracks) VALUES ({}, {}, {}, {}, "
                "{}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}::jsonb, {}::jsonb, {}, {}::jsonb) "
                "RETURNING id",
                m["slug"],
                m["title"],
                m["farsititle"],
                m["year"],
                m["runtime"],
                m["rating"],
                m["genres"],
                m["tagline"],
                m["synopsis"],
                m["director"],
                m["cast"],
                m["banner"],
                m["poster"],
                float(m["score"]),
                m.get("tmdbId"),
                json.dumps(m["downloads"], ensure_ascii=False),
                json.dumps(m["documentaries"], ensure_ascii=False),
                m["soundtrack"]["composer"],
                json.dumps(m["soundtrack"]["tracks"], ensure_ascii=False),
            )

        for u in data["users"]:
            uid = user_ids[u["username"]]
            for position, slug in enumerate(u["favorites"], start=1):
                await fetch(
                    'INSERT INTO favorites ("user", movie, position) VALUES ({}, {}, {})',
                    uid,
                    movie_ids[slug],
                    position,
                )
            for kind in ("watched", "watchlist"):
                for slug in u[kind]:
                    await fetch(
                        'INSERT INTO user_films ("user", movie, kind) VALUES ({}, {}, {})',
                        uid,
                        movie_ids[slug],
                        kind,
                    )
            for followee in u["following"]:
                await fetch(
                    "INSERT INTO follows (follower, followee, created_at) VALUES ({}, {}, now())",
                    uid,
                    user_ids[followee],
                )

        for r in data["reviews"]:
            await fetch(
                'INSERT INTO reviews ("user", movie, rating, liked, text, watched_on, created_at, '
                "rewatch, spoilers, like_count) VALUES ({}, {}, {}, {}, {}, {}, {}, {}, {}, {})",
                user_ids[r["username"]],
                movie_ids[r["movieSlug"]],
                r["rating"],
                r["liked"],
                r["text"],
                d(r["watchedOn"]),
                d(r["createdAt"]),
                r["rewatch"],
                r["spoilers"],
                r["likes"],
            )

        for li in data["lists"]:
            list_id = await fetchval(
                'INSERT INTO film_lists ("user", slug, title, description, ranked, created_at, '
                "updated_at, like_count) VALUES ({}, {}, {}, {}, {}, {}, {}, {}) RETURNING id",
                user_ids[li["username"]],
                li["slug"],
                li["title"],
                li["description"],
                li["ranked"],
                d(li["createdAt"]),
                d(li["updatedAt"]),
                li["likes"],
            )
            for position, e in enumerate(li["entries"], start=1):
                await fetch(
                    "INSERT INTO list_entries (list, movie, position, note) VALUES ({}, {}, {}, {})",
                    list_id,
                    movie_ids[e["movieSlug"]],
                    position,
                    e["note"],
                )

        for a in data["articles"]:
            article_id = await fetchval(
                "INSERT INTO articles (slug, title, excerpt, category, author, cover, "
                "published_at, body, featured, like_count) "
                "VALUES ({}, {}, {}, {}, {}, {}, {}, {}::jsonb, {}, {}) RETURNING id",
                a["slug"],
                a["title"],
                a["excerpt"],
                a["category"],
                user_ids[a["author"]],
                a["cover"],
                d(a["publishedAt"]),
                json.dumps(a["body"], ensure_ascii=False),
                a["featured"],
                a["likes"],
            )
            for position, slug in enumerate(a["movieSlugs"], start=1):
                await fetch(
                    "INSERT INTO article_movies (article, movie, position) VALUES ({}, {}, {})",
                    article_id,
                    movie_ids[slug],
                    position,
                )

    return {name: len(rows) for name, rows in data.items()}


async def main() -> int:
    if settings.env.lower() == "production":
        print("Refusing to seed: ENV=production.", file=sys.stderr)
        return 2
    data = load_fixtures()
    dangling = dangling_references(data)
    if dangling:
        print(
            f"Seed aborted, nothing was changed: {len(dangling)} dangling reference(s) in "
            f"{FIXTURES}.\nAdd the missing users/movies to the fixtures or remove these records:",
            file=sys.stderr,
        )
        for line in dangling:
            print(f"  - {line}", file=sys.stderr)
        return 1
    invalid = invalid_values(data)
    if invalid:
        print("Seed aborted, nothing was changed:", file=sys.stderr)
        for line in invalid:
            print(f"  - {line}", file=sys.stderr)
        return 1
    counts = await load(data, settings.seed_password)
    print(
        f"Seeded {settings.db_name}: "
        + ", ".join(f"{n} {name}" for name, n in counts.items())
        + ". Sign in as <username>@philmera.test with SEED_PASSWORD."
    )
    return 0
