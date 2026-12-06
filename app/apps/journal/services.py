import math
from collections import defaultdict
from typing import Any

from fastapi import HTTPException

from app.apps.accounts import services as accounts
from app.apps.accounts.services import Viewer
from app.apps.catalog import services as catalog
from app.apps.social.schemas import LikeOut
from app.apps.social.services import set_like, viewer_likes
from app.db import fetch, fetchrow, load_json
from app.errors import ARTICLE_NOT_FOUND

from .schemas import ArticleBody, ArticleCategory, ArticleWithContext

WORDS_PER_MINUTE = 200

ARTICLE_SELECT = """
    SELECT a.id, a.slug, a.title, a.excerpt, a.category, a.author AS author_id,
      u.username AS author, a.cover, a.published_at, a.body, a.featured, a.like_count
    FROM articles a JOIN users u ON u.id = a.author
"""
NEWEST_FIRST = "a.published_at DESC, a.id DESC"


def reading_minutes(body: list[Any]) -> int:
    """Words in the text blocks / 200, rounded half up like Math.round, at least 1."""
    words = sum(len(block.text.split()) for block in body if hasattr(block, "text"))
    return max(1, math.floor(words / WORDS_PER_MINUTE + 0.5))


async def _with_context(rows: list[dict[str, Any]], viewer: Viewer | None):
    ids = [r["id"] for r in rows]
    links = await fetch(
        "SELECT article, movie FROM article_movies WHERE article = ANY({}) "
        "ORDER BY article, position",
        ids,
    )
    movie_ids: dict[int, list[int]] = defaultdict(list)
    for link in links:
        movie_ids[link["article"]].append(link["movie"])
    movies = await catalog.load_movies([link["movie"] for link in links])
    users = await accounts.load_users([r["author_id"] for r in rows])
    liked = await viewer_likes("article", viewer, ids)
    result = []
    for r in rows:
        body = ArticleBody.validate_python(load_json(r["body"]))
        own_movies = [movies[m] for m in movie_ids[r["id"]] if m in movies]
        result.append(
            ArticleWithContext(
                slug=r["slug"],
                title=r["title"],
                excerpt=r["excerpt"],
                category=r["category"],
                author=r["author"],
                cover=r["cover"],
                published_at=r["published_at"],
                body=body,
                movie_slugs=[m.slug for m in own_movies],
                featured=r["featured"],
                likes=r["like_count"],
                user=users[r["author_id"]],
                movies=own_movies,
                reading_minutes=reading_minutes(body),
                viewer_liked=r["id"] in liked,
            )
        )
    return result


async def articles(
    category: ArticleCategory | None, viewer: Viewer | None, limit: int, offset: int
):
    if category:
        rows = await fetch(
            f"{ARTICLE_SELECT} WHERE a.category = {{}} ORDER BY {NEWEST_FIRST} "
            "LIMIT {} OFFSET {}",
            category,
            limit,
            offset,
        )
    else:
        rows = await fetch(
            f"{ARTICLE_SELECT} ORDER BY {NEWEST_FIRST} LIMIT {{}} OFFSET {{}}", limit, offset
        )
    return await _with_context(rows, viewer)


async def featured_article(viewer: Viewer | None) -> ArticleWithContext | None:
    rows = await fetch(f"{ARTICLE_SELECT} WHERE a.featured ORDER BY {NEWEST_FIRST} LIMIT 1")
    return (await _with_context(rows, viewer))[0] if rows else None


async def _article_row(slug: str) -> dict[str, Any]:
    row = await fetchrow(f"{ARTICLE_SELECT} WHERE a.slug = {{}}", slug)
    if row is None:
        raise HTTPException(404, ARTICLE_NOT_FOUND)
    return row


async def get_article(slug: str, viewer: Viewer | None) -> ArticleWithContext:
    return (await _with_context([await _article_row(slug)], viewer))[0]


async def related_articles(slug: str, viewer: Viewer | None, limit: int, offset: int):
    """Same category or at least one shared film, newest first."""
    article = await _article_row(slug)
    rows = await fetch(
        f"""
        {ARTICLE_SELECT}
        WHERE a.id <> {{}} AND (
          a.category = {{}} OR EXISTS (
            SELECT 1 FROM article_movies mine JOIN article_movies theirs
              ON theirs.movie = mine.movie
            WHERE mine.article = {{}} AND theirs.article = a.id
          )
        )
        ORDER BY {NEWEST_FIRST} LIMIT {{}} OFFSET {{}}
        """,
        article["id"],
        article["category"],
        article["id"],
        limit,
        offset,
    )
    return await _with_context(rows, viewer)


async def articles_for_movie(slug: str, viewer: Viewer | None, limit: int, offset: int):
    mid = await catalog.movie_id(slug)
    rows = await fetch(
        f"{ARTICLE_SELECT} WHERE EXISTS "
        "(SELECT 1 FROM article_movies am WHERE am.article = a.id AND am.movie = {}) "
        f"ORDER BY {NEWEST_FIRST} LIMIT {{}} OFFSET {{}}",
        mid,
        limit,
        offset,
    )
    return await _with_context(rows, viewer)


async def articles_by_author(username: str, viewer: Viewer | None, limit: int, offset: int):
    uid = await accounts.user_id(username)
    rows = await fetch(
        f"{ARTICLE_SELECT} WHERE a.author = {{}} ORDER BY {NEWEST_FIRST} LIMIT {{}} OFFSET {{}}",
        uid,
        limit,
        offset,
    )
    return await _with_context(rows, viewer)


async def article_slugs(limit: int, offset: int) -> list[str]:
    rows = await fetch("SELECT slug FROM articles ORDER BY id LIMIT {} OFFSET {}", limit, offset)
    return [r["slug"] for r in rows]


async def like_article(viewer: Viewer, slug: str, liked: bool) -> LikeOut:
    row = await fetchrow("SELECT id FROM articles WHERE slug = {}", slug)
    if row is None:
        raise HTTPException(404, ARTICLE_NOT_FOUND)
    return await set_like("article", viewer, row["id"], liked)
