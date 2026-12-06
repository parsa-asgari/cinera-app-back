from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import OptionalViewer, Paging, RequiredViewer
from app.apps.journal import services as journal
from app.apps.journal.schemas import ArticleCategory, ArticleWithContext
from app.apps.social.schemas import LikeOut

router = APIRouter(prefix="/articles", tags=["articles"])


@router.get("")
async def list_articles(
    viewer: OptionalViewer, page: Paging, category: ArticleCategory | None = None
) -> list[ArticleWithContext]:
    """`getArticles`, newest first."""
    return await journal.articles(category, viewer, page.limit, page.offset)


@router.get("/featured")
async def featured_article(viewer: OptionalViewer) -> ArticleWithContext | None:
    """`getFeaturedArticle`: the newest featured article, or null."""
    return await journal.featured_article(viewer)


@router.get("/slugs")
async def article_slugs(page: Paging) -> list[str]:
    """`getAllArticleSlugs` (static params), paginated."""
    return await journal.article_slugs(page.limit, page.offset)


@router.get("/{slug}")
async def get_article(slug: str, viewer: OptionalViewer) -> ArticleWithContext:
    """`getArticle`."""
    return await journal.get_article(slug, viewer)


@router.get("/{slug}/related")
async def related_articles(
    slug: str,
    viewer: OptionalViewer,
    limit: Annotated[int, Query(ge=1, le=100)] = 3,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ArticleWithContext]:
    """`getRelatedArticles`: same category or a shared film, newest first."""
    return await journal.related_articles(slug, viewer, limit, offset)


@router.put("/{slug}/like")
async def like_article(slug: str, viewer: RequiredViewer) -> LikeOut:
    """`toggleArticleLike(slug, true)`. Idempotent."""
    return await journal.like_article(viewer, slug, True)


@router.delete("/{slug}/like")
async def unlike_article(slug: str, viewer: RequiredViewer) -> LikeOut:
    """`toggleArticleLike(slug, false)`. Idempotent."""
    return await journal.like_article(viewer, slug, False)
