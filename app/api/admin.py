from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import Paging, StaffViewer, staff_user
from app.apps.catalog import admin
from app.apps.journal import admin as journal_admin
from app.schemas import AdminPage

from . import admin_community, media

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(staff_user)])

Username = Annotated[str | None, Query(max_length=50)]


@router.get("/counts")
async def counts() -> admin_community.Counts:
    return await admin_community.counts()


@router.get("/users")
async def users(page: Paging) -> AdminPage[admin_community.Member]:
    return await admin_community.members(page.limit, page.offset)


@router.get("/reviews")
async def reviews(
    page: Paging, username: Username = None
) -> AdminPage[admin_community.ReviewSummary]:
    return await admin_community.reviews(page.limit, page.offset, username)


@router.get("/reviews/{review_id}")
async def review(review_id: int) -> admin_community.ReviewDetail:
    return await admin_community.review(review_id)


@router.get("/lists")
async def lists(
    page: Paging, username: Username = None
) -> AdminPage[admin_community.ListSummary]:
    return await admin_community.lists(page.limit, page.offset, username)


@router.get("/articles")
async def articles(page: Paging) -> AdminPage[journal_admin.ArticleSummary]:
    return await journal_admin.articles(page.limit, page.offset)


@router.post("/articles", status_code=201)
async def publish_article(
    body: journal_admin.ArticleCreate, staff: StaffViewer
) -> journal_admin.ArticleForEditing:
    return await journal_admin.publish_article(body, staff.id)


@router.get("/articles/{slug}")
async def article(slug: str) -> journal_admin.ArticleForEditing:
    return await journal_admin.article(slug)


@router.put("/articles/{slug}")
async def update_article(slug: str, body: journal_admin.ArticleUpdate) -> journal_admin.ArticleForEditing:
    return await journal_admin.update_article(slug, body)


@router.post("/images", status_code=201)
async def upload_image(request: Request) -> media.UploadedImage:
    return await media.upload_image(request)


@router.get("/movies")
async def list_movies(
    page: Paging, q: Annotated[str | None, Query(max_length=100)] = None
) -> admin.MoviePage:
    return await admin.list_movies(q, page.limit, page.offset)


@router.get("/movies/{slug}")
async def get_movie(slug: str) -> admin.MovieForEditing:
    return await admin.get_movie(slug)


@router.put("/movies/{slug}")
async def update_movie(slug: str, body: admin.MovieUpdate, staff: StaffViewer) -> admin.MovieForEditing:
    return await admin.update_movie(slug, body, staff)
