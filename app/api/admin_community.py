from datetime import date

from fastapi import HTTPException

from app.db import fetch, fetchrow, fetchval
from app.errors import REVIEW_NOT_FOUND
from app.schemas import AdminPage, CamelModel

WRITTEN_REVIEW = "btrim(r.text) <> ''"


class Counts(CamelModel):
    users: int
    reviews: int
    lists: int
    movies: int
    articles: int


class Member(CamelModel):
    username: str
    display_name: str
    joined_at: date
    is_active: bool
    is_staff: bool


class ReviewSummary(CamelModel):
    id: int
    username: str
    movie_slug: str
    movie_title: str
    rating: float | None
    excerpt: str
    created_at: date
    like_count: int


class ReviewDetail(ReviewSummary):
    text: str
    spoilers: bool
    watched_on: date
    liked: bool
    rewatch: bool


class ListSummary(CamelModel):
    slug: str
    username: str
    title: str
    description: str
    ranked: bool
    updated_at: date
    like_count: int
    film_count: int


async def counts() -> Counts:
    row = await fetchrow(
        f"""
        SELECT (SELECT count(*) FROM users) AS users,
               (SELECT count(*) FROM reviews r WHERE {WRITTEN_REVIEW}) AS reviews,
               (SELECT count(*) FROM film_lists) AS lists,
               (SELECT count(*) FROM movies) AS movies,
               (SELECT count(*) FROM articles) AS articles
        """
    )
    return Counts.model_validate(row)


async def members(limit: int, offset: int) -> AdminPage[Member]:
    total = await fetchval("SELECT count(*) FROM users")
    rows = await fetch(
        "SELECT username, display_name, joined_at, is_active, is_staff FROM users "
        "ORDER BY id DESC LIMIT {} OFFSET {}",
        limit, offset,
    )
    return AdminPage[Member](items=[Member(**row) for row in rows], total=total)


REVIEW_FROM = '''
    FROM reviews r JOIN users u ON u.id = r."user" JOIN movies m ON m.id = r.movie
'''
REVIEW_SUMMARY = """
    r.id, u.username, m.slug AS movie_slug, coalesce(nullif(m.farsi_title, ''), m.title) AS movie_title,
    r.rating, left(r.text, 160) AS excerpt, r.created_at, r.like_count
"""


async def reviews(limit: int, offset: int, username: str | None) -> AdminPage[ReviewSummary]:
    where = f"WHERE {WRITTEN_REVIEW}"
    args: list[str] = []
    if username:
        where += " AND u.username = {}"
        args.append(username)
    total = await fetchval(f"SELECT count(*) {REVIEW_FROM} {where}", *args)
    rows = await fetch(
        f"SELECT {REVIEW_SUMMARY} {REVIEW_FROM} {where} "
        "ORDER BY r.created_at DESC, r.id DESC LIMIT {} OFFSET {}",
        *args, limit, offset,
    )
    return AdminPage[ReviewSummary](items=[ReviewSummary(**row) for row in rows], total=total)


async def review(review_id: int) -> ReviewDetail:
    row = await fetchrow(
        f"SELECT {REVIEW_SUMMARY}, r.text, r.spoilers, r.watched_on, r.liked, r.rewatch "
        f"{REVIEW_FROM} WHERE r.id = {{}} AND {WRITTEN_REVIEW}",
        review_id,
    )
    if row is None:
        raise HTTPException(404, REVIEW_NOT_FOUND)
    return ReviewDetail(**row)


async def lists(limit: int, offset: int, username: str | None) -> AdminPage[ListSummary]:
    source = 'FROM film_lists l JOIN users u ON u.id = l."user"'
    where = "WHERE u.username = {}" if username else ""
    args = [username] if username else []
    total = await fetchval(f"SELECT count(*) {source} {where}", *args)
    rows = await fetch(
        f"""
        SELECT l.slug, u.username, l.title, left(l.description, 240) AS description, l.ranked,
            l.updated_at, l.like_count,
            (SELECT count(*) FROM list_entries e WHERE e.list = l.id) AS film_count
        {source} {where} ORDER BY l.updated_at DESC, l.id DESC LIMIT {{}} OFFSET {{}}
        """,
        *args, limit, offset,
    )
    return AdminPage[ListSummary](items=[ListSummary(**row) for row in rows], total=total)
