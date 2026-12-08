from typing import Annotated

from fastapi import HTTPException
from pydantic import ConfigDict, Field, field_validator

from app.apps.accounts.services import Viewer
from app.apps.core.schemas import validate_image_reference
from app.db import fetch, fetchrow, transaction
from app.errors import MOVIE_NOT_FOUND
from app.schemas import CamelModel

from .services import TITLE_SEARCH, movie_search_pattern
from .tables import Movie, MovieEdit

Title = Annotated[str, Field(min_length=1, max_length=255)]
Name = Annotated[str, Field(max_length=255)]
Genre = Annotated[str, Field(max_length=64)]


class MovieMetadata(CamelModel):
    title: Title
    farsi_title: Title
    year: Annotated[int, Field(strict=True, ge=0, le=9999)]
    runtime: Annotated[str, Field(max_length=32)]
    synopsis: str
    tagline: str
    genres: list[Genre]
    director: Name
    cast: list[Name]
    poster: Name
    banner: Name


class MovieUpdate(MovieMetadata):
    model_config = ConfigDict(extra="forbid")

    edit_version: Annotated[int, Field(strict=True, ge=0)]

    _validate_images = field_validator("poster", "banner")(validate_image_reference)


class MovieForEditing(MovieMetadata):
    slug: str
    tmdb_id: int | None
    edit_version: int


class MovieSummary(CamelModel):
    slug: str
    title: str
    farsi_title: str
    year: int


class MoviePage(CamelModel):
    movies: list[MovieSummary]
    has_more: bool


async def list_movies(query: str | None, limit: int, offset: int) -> MoviePage:
    pattern = movie_search_pattern(query)
    where = f"WHERE {TITLE_SEARCH}" if pattern else ""
    args = [pattern, pattern] if pattern else []
    rows = await fetch(
        f"SELECT slug, title, farsi_title, year FROM movies m {where} "
        "ORDER BY year DESC, id LIMIT {} OFFSET {}",
        *args,
        limit + 1,
        offset,
    )
    return MoviePage(
        movies=[MovieSummary(**row) for row in rows[:limit]],
        has_more=len(rows) > limit,
    )


MOVIE_EDITOR_COLUMNS = (
    'id, slug, tmdb_id, edit_version, title, farsi_title, year, runtime, synopsis, tagline, '
    'genres, director, "cast", poster, banner'
)


async def get_movie(slug: str) -> MovieForEditing:
    row = await fetchrow(f"SELECT {MOVIE_EDITOR_COLUMNS} FROM movies WHERE slug = {{}}", slug)
    if row is None:
        raise HTTPException(404, MOVIE_NOT_FOUND)
    return MovieForEditing(**row)


async def update_movie(slug: str, body: MovieUpdate, staff: Viewer) -> MovieForEditing:
    async with transaction():
        row = await fetchrow(
            f"SELECT {MOVIE_EDITOR_COLUMNS} FROM movies WHERE slug = {{}} FOR UPDATE", slug
        )
        if row is None:
            raise HTTPException(404, MOVIE_NOT_FOUND)
        if row["edit_version"] != body.edit_version:
            raise HTTPException(
                409, "این فیلم از زمان باز کردن فرم تغییر کرده است. آخرین نسخه را باز کنید."
            )

        values = body.model_dump(exclude={"edit_version"})
        updates = {key: value for key, value in values.items() if row[key] != value}
        if updates:
            changes = {key: {"before": row[key], "after": value} for key, value in updates.items()}
            updates["edit_version"] = body.edit_version + 1
            await Movie.update(updates).where(Movie.id == row["id"])
            await MovieEdit(
                movie_slug=slug,
                actor_id=staff.id,
                actor_username=staff.username,
                changes=changes,
            ).save()
            row.update(updates)
        return MovieForEditing(**row)
