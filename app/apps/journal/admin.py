import json
from datetime import UTC, date, datetime
from itertools import count
from typing import Annotated

from fastapi import HTTPException
from pydantic import ConfigDict, Field, StringConstraints, field_validator

from app.apps.catalog.services import movie_ids_for_slugs
from app.apps.core.schemas import validate_image_reference
from app.apps.social.slugs import slugify
from app.db import fetch, fetchrow, fetchval, load_json, transaction
from app.errors import ARTICLE_NOT_FOUND
from app.schemas import AdminPage, CamelModel

from .schemas import ArticleBlock, ArticleCategory, FilmBlock, ImageBlock
from .services import NEWEST_FIRST
from .tables import Article, ArticleMovie


class ArticleSummary(CamelModel):
    slug: str
    title: str
    author: str
    category: ArticleCategory
    published_at: date
    featured: bool


class ArticleContent(CamelModel):
    title: Annotated[str, Field(min_length=1, max_length=255)]
    excerpt: str
    category: ArticleCategory
    cover: Annotated[str, Field(max_length=255)]
    body: list[ArticleBlock]
    movie_slugs: list[str]
    featured: bool


class ArticleForEditing(ArticleContent):
    slug: str
    author: str
    published_at: date
    edit_version: int


class ArticleWrite(ArticleContent):
    model_config = ConfigDict(extra="forbid")

    _validate_cover = field_validator("cover")(validate_image_reference)

    @field_validator("body")
    @classmethod
    def validate_images(cls, body: list[ArticleBlock]) -> list[ArticleBlock]:
        for block in body:
            if isinstance(block, ImageBlock) and not validate_image_reference(block.src):
                raise ValueError("An image block must have an image")
        return body


class ArticleUpdate(ArticleWrite):
    published_at: date
    edit_version: Annotated[int, Field(strict=True, ge=0)]


class ArticleCreate(ArticleWrite):
    title: Annotated[str, StringConstraints(min_length=1, max_length=255, strip_whitespace=True)]

    @field_validator("body")
    @classmethod
    def require_content(cls, body: list[ArticleBlock]) -> list[ArticleBlock]:
        if not any(
            isinstance(block, (ImageBlock, FilmBlock)) or block.text.strip() for block in body
        ):
            raise ValueError("An article must contain at least one block")
        return body


async def articles(limit: int, offset: int) -> AdminPage[ArticleSummary]:
    total = await fetchval("SELECT count(*) FROM articles")
    rows = await fetch(
        "SELECT a.slug, a.title, u.username AS author, a.category, a.published_at, a.featured "
        f"FROM articles a JOIN users u ON u.id = a.author ORDER BY {NEWEST_FIRST} "
        "LIMIT {} OFFSET {}",
        limit, offset,
    )
    return AdminPage[ArticleSummary](items=[ArticleSummary(**row) for row in rows], total=total)


async def article(slug: str, *, lock: bool = False) -> ArticleForEditing:
    lock_sql = "FOR UPDATE OF a" if lock else ""
    row = await fetchrow(
        f"""
        SELECT a.slug, a.title, a.excerpt, a.category, u.username AS author,
            a.cover, a.published_at, a.body, a.featured, a.edit_version,
            ARRAY(SELECT m.slug FROM article_movies am JOIN movies m ON m.id = am.movie
                WHERE am.article = a.id ORDER BY am.position, am.id) AS movie_slugs
        FROM articles a JOIN users u ON u.id = a.author WHERE a.slug = {{}} {lock_sql}
        """,
        slug,
    )
    if row is None:
        raise HTTPException(404, ARTICLE_NOT_FOUND)
    row["body"] = load_json(row["body"])
    return ArticleForEditing(**row)


def related_movie_slugs(body: ArticleWrite) -> list[str]:
    inline_movies = [block.movie_slug for block in body.body if isinstance(block, FilmBlock)]
    return list(dict.fromkeys([*body.movie_slugs, *inline_movies]))


async def link_movies(article_id: int, movie_slugs: list[str]) -> None:
    movies = await movie_ids_for_slugs(movie_slugs)
    if any(name not in movies for name in movie_slugs):
        raise HTTPException(422, "یکی از شناسه‌های فیلم در فهرست یا متن مقاله پیدا نشد.")
    await ArticleMovie.delete().where(ArticleMovie.article == article_id)
    if movie_slugs:
        await ArticleMovie.insert(*[
            ArticleMovie(article=article_id, movie=movies[name], position=position)
            for position, name in enumerate(movie_slugs)
        ])


async def publish_article(body: ArticleCreate, author_id: int) -> ArticleForEditing:
    base = slugify(body.title)
    blocks = json.dumps([block.model_dump(by_alias=True) for block in body.body], ensure_ascii=False)
    async with transaction():
        for suffix in count(1):
            slug = base if suffix == 1 else f"{base}-{suffix}"
            # These paths belong to list endpoints and the new-article form.
            if slug in {"featured", "slugs", "new"}:
                continue
            article_id = await fetchval(
                "INSERT INTO articles (slug, title, excerpt, category, author, cover, "
                "published_at, body, featured) VALUES ({}, {}, {}, {}, {}, {}, {}, {}::jsonb, {}) "
                "ON CONFLICT (slug) DO NOTHING RETURNING id",
                slug, body.title, body.excerpt, body.category, author_id, body.cover,
                datetime.now(UTC).date(), blocks, body.featured,
            )
            if article_id is not None:
                await link_movies(article_id, related_movie_slugs(body))
                return await article(slug)


async def update_article(slug: str, body: ArticleUpdate) -> ArticleForEditing:
    async with transaction():
        current = await article(slug, lock=True)
        if current.edit_version != body.edit_version:
            raise HTTPException(
                409, "این مقاله از زمان باز کردن فرم تغییر کرده است. آخرین نسخه را باز کنید."
            )
        movie_slugs = related_movie_slugs(body)
        values = body.model_dump(exclude={"movie_slugs", "edit_version"})
        old = current.model_dump()
        changes = {key: value for key, value in values.items() if value != old[key]}
        if not changes and movie_slugs == current.movie_slugs:
            return current

        article_id = await fetchval("SELECT id FROM articles WHERE slug = {}", slug)
        if movie_slugs != current.movie_slugs:
            await link_movies(article_id, movie_slugs)

        if "body" in changes:
            changes["body"] = [block.model_dump(by_alias=True) for block in body.body]
        changes["edit_version"] = current.edit_version + 1
        await Article.update(changes).where(Article.id == article_id)
        return await article(slug)
