from datetime import date
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter

from app.apps.accounts.schemas import UserOut
from app.apps.catalog.schemas import MovieOut
from app.schemas import CamelModel

ArticleCategory = Literal["feature", "essay", "behind-the-scenes", "craft"]


class ParagraphBlock(CamelModel):
    type: Literal["paragraph"]
    text: str


class HeadingBlock(CamelModel):
    type: Literal["heading"]
    text: str


class QuoteBlock(CamelModel):
    type: Literal["quote"]
    text: str


class FilmBlock(CamelModel):
    type: Literal["film"]
    movie_slug: str


class ImageBlock(CamelModel):
    type: Literal["image"]
    src: str
    caption: str


ArticleBlock = Annotated[
    ParagraphBlock | HeadingBlock | QuoteBlock | FilmBlock | ImageBlock,
    Field(discriminator="type"),
]
ArticleBody = TypeAdapter(list[ArticleBlock])


class ArticleWithContext(CamelModel):
    """`ArticleWithContext` in lib/types.ts, plus `viewerLiked`."""

    slug: str
    title: str
    excerpt: str
    category: ArticleCategory
    author: str
    cover: str
    published_at: date
    body: list[ArticleBlock]
    movie_slugs: list[str]
    featured: bool
    likes: int
    user: UserOut
    movies: list[MovieOut]
    reading_minutes: int
    viewer_liked: bool
