"""Small helpers that insert rows directly. Call them inside the `client` fixture."""

import json
from datetime import date
from itertools import count

from httpx import AsyncClient

from app.apps.accounts.services import hash_password
from app.db import fetchval

PASSWORD = "secret-pass"
_hash_cache: dict[str, str] = {}
_seq = count(1)


async def make_user(username: str, *, email: str | None = None, password: str = PASSWORD) -> int:
    if password not in _hash_cache:
        _hash_cache[password] = hash_password(password)
    return await fetchval(
        "INSERT INTO users (email, username, display_name, password_hash, bio, location, "
        "joined_at, is_active, created_at) "
        "VALUES ({}, {}, {}, {}, '', '', '2024-01-01', true, now()) RETURNING id",
        email or f"{username}@philmera.test",
        username,
        username.title(),
        _hash_cache[password],
    )


async def make_movie(
    slug: str,
    *,
    title: str | None = None,
    farsi_title: str = "فیلم",
    year: int = 2000,
    genres: tuple[str, ...] = ("Drama",),
    director: str = "کارگردان",
    tmdb_id: int | None = None,
) -> int:
    return await fetchval(
        "INSERT INTO movies (slug, title, farsi_title, year, runtime, rating, genres, tagline, "
        'synopsis, director, "cast", banner, poster, score, tmdb_id, downloads, documentaries, '
        "soundtrack_composer, soundtrack_tracks) VALUES ({}, {}, {}, {}, '2h', 'R', {}, '', '', "
        "{}, {}, '/movies/b.jpg', '/movies/p.jpg', 7.5, {}, {}::jsonb, '[]'::jsonb, '', "
        "'[]'::jsonb) RETURNING id",
        slug,
        title or slug.title(),
        farsi_title,
        year,
        list(genres),
        director,
        ["بازیگر"],
        tmdb_id,
        json.dumps([{"label": "4K", "resolution": "3840×2160", "size": "8GB", "format": "x265"}]),
    )


async def make_review(
    user_id: int,
    movie_id: int,
    *,
    rating: float | None = 4,
    liked: bool = False,
    text: str = "",
    likes: int = 0,
    created_at: date = date(2026, 1, 1),
    watched_on: date = date(2026, 1, 1),
) -> int:
    return await fetchval(
        'INSERT INTO reviews ("user", movie, rating, liked, text, watched_on, created_at, '
        "rewatch, spoilers, like_count) VALUES ({}, {}, {}, {}, {}, {}, {}, false, false, {}) "
        "RETURNING id",
        user_id,
        movie_id,
        rating,
        liked,
        text,
        watched_on,
        created_at,
        likes,
    )


async def make_list(user_id: int, movie_ids: list[int], *, slug: str | None = None, likes=0):
    list_id = await fetchval(
        'INSERT INTO film_lists ("user", slug, title, description, ranked, created_at, '
        "updated_at, like_count) VALUES ({}, {}, 'لیست', '', false, '2026-01-01', "
        "'2026-01-01', {}) RETURNING id",
        user_id,
        slug or f"list-{next(_seq)}",
        likes,
    )
    for position, movie_id in enumerate(movie_ids, start=1):
        await fetchval(
            "INSERT INTO list_entries (list, movie, position) VALUES ({}, {}, {}) RETURNING id",
            list_id,
            movie_id,
            position,
        )
    return list_id


async def make_article(
    author_id: int,
    slug: str,
    *,
    category: str = "essay",
    movie_ids: tuple[int, ...] = (),
    published_at: date = date(2026, 1, 1),
    body: list | None = None,
    featured: bool = False,
    likes: int = 0,
) -> int:
    article_id = await fetchval(
        "INSERT INTO articles (slug, title, excerpt, category, author, cover, published_at, "
        "body, featured, like_count) VALUES ({}, 'عنوان', '', {}, {}, '/movies/c.jpg', {}, "
        "{}::jsonb, {}, {}) RETURNING id",
        slug,
        category,
        author_id,
        published_at,
        json.dumps(body if body is not None else [{"type": "paragraph", "text": "متن"}]),
        featured,
        likes,
    )
    for position, movie_id in enumerate(movie_ids, start=1):
        await fetchval(
            "INSERT INTO article_movies (article, movie, position) VALUES ({}, {}, {}) "
            "RETURNING id",
            article_id,
            movie_id,
            position,
        )
    return article_id


async def add_shelf(user_id: int, movie_id: int, kind: str) -> None:
    await fetchval(
        'INSERT INTO user_films ("user", movie, kind) VALUES ({}, {}, {}) RETURNING id',
        user_id,
        movie_id,
        kind,
    )


async def login(client: AsyncClient, username: str, password: str = PASSWORD) -> dict:
    """Signs in and returns Authorization headers."""
    resp = await client.post(
        "/api/v1/auth/login", json={"email": f"{username}@philmera.test", "password": password}
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['token']}"}
