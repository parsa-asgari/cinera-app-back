from collections import defaultdict
from enum import StrEnum
from typing import Any

from fastapi import HTTPException

from app.db import fetch, fetchrow, load_json
from app.errors import MOVIE_NOT_FOUND

from .schemas import STAR_VALUES, MovieOption, MovieOut, MovieStats, MovieWithStats, RatingStats


class MovieSort(StrEnum):
    popular = "popular"
    rating = "rating"
    newest = "newest"
    oldest = "oldest"
    title = "title"


MOVIE_COLUMNS = """
    m.id, m.slug, m.title, m.farsi_title, m.year, m.runtime, m.rating, m.genres, m.tagline,
    m.synopsis, m.director, m.cast, m.banner, m.poster, m.score, m.downloads, m.documentaries,
    m.soundtrack_composer, m.soundtrack_tracks
"""


def movie_from_row(row: dict[str, Any]) -> MovieOut:
    return MovieOut(
        slug=row["slug"],
        title=row["title"],
        farsi_title=row["farsi_title"],
        year=row["year"],
        runtime=row["runtime"],
        rating=row["rating"],
        genres=row["genres"],
        tagline=row["tagline"],
        synopsis=row["synopsis"],
        director=row["director"],
        cast=row["cast"],
        banner=row["banner"],
        poster=row["poster"],
        score=row["score"],
        downloads=load_json(row["downloads"]),
        documentaries=load_json(row["documentaries"]),
        soundtrack={
            "composer": row["soundtrack_composer"],
            "tracks": load_json(row["soundtrack_tracks"]),
        },
    )


async def movie_options(limit: int, offset: int) -> list[MovieOption]:
    rows = await fetch(
        "SELECT slug, title, farsi_title, year, poster FROM movies "
        "ORDER BY id LIMIT {} OFFSET {}",
        limit,
        offset,
    )
    return [MovieOption(**row) for row in rows]


async def load_movies(ids: list[int]) -> dict[int, MovieOut]:
    if not ids:
        return {}
    rows = await fetch(f"SELECT {MOVIE_COLUMNS} FROM movies m WHERE m.id = ANY({{}})", list(ids))
    return {r["id"]: movie_from_row(r) for r in rows}


async def movie_id(slug: str) -> int:
    row = await fetchrow("SELECT id FROM movies WHERE slug = {}", slug)
    if row is None:
        raise HTTPException(404, MOVIE_NOT_FOUND)
    return row["id"]


async def movie_ids_for_slugs(slugs: list[str]) -> dict[str, int]:
    rows = await fetch("SELECT id, slug FROM movies WHERE slug = ANY({})", slugs)
    return {r["slug"]: r["id"] for r in rows}


async def get_movie(slug: str) -> MovieOut:
    row = await fetchrow(f"SELECT {MOVIE_COLUMNS} FROM movies m WHERE m.slug = {{}}", slug)
    if row is None:
        raise HTTPException(404, MOVIE_NOT_FOUND)
    return movie_from_row(row)


def rating_stats(counts: dict[float, int]) -> RatingStats:
    """Ten buckets from 0.5 to 5; the average ignores unrated reviews."""
    total = sum(counts.values())
    weighted = sum(value * n for value, n in counts.items())
    return RatingStats(
        average=weighted / total if total else None,
        count=total,
        buckets=[{"value": v, "count": counts.get(v, 0)} for v in STAR_VALUES],
    )


async def rating_stats_by(column: str, ids: list[int]) -> dict[int, RatingStats]:
    """Rating stats grouped by reviews.<column> ("movie" or "user")."""
    assert column in ("movie", "user")
    rows = await fetch(
        f'SELECT "{column}" AS key, rating, count(*) AS n FROM reviews '
        f'WHERE "{column}" = ANY({{}}) AND rating IS NOT NULL GROUP BY 1, 2',
        list(ids),
    )
    counts: dict[int, dict[float, int]] = defaultdict(dict)
    for r in rows:
        counts[r["key"]][float(r["rating"])] = r["n"]
    return {i: rating_stats(counts.get(i, {})) for i in ids}


async def movie_stats(ids: list[int]) -> dict[int, MovieStats]:
    if not ids:
        return {}
    rows = await fetch(
        """
        SELECT m.id,
          (SELECT count(*) FROM user_films uf WHERE uf.movie = m.id AND uf.kind = 'watched')
            AS watched,
          (SELECT count(*) FROM reviews r WHERE r.movie = m.id AND r.liked) AS likes,
          (SELECT count(*) FROM reviews r WHERE r.movie = m.id AND btrim(r.text) <> '')
            AS reviews,
          (SELECT count(DISTINCT le.list) FROM list_entries le WHERE le.movie = m.id) AS lists
        FROM movies m WHERE m.id = ANY({})
        """,
        list(ids),
    )
    ratings = await rating_stats_by("movie", ids)
    return {
        r["id"]: MovieStats(
            watched=r["watched"],
            likes=r["likes"],
            reviews=r["reviews"],
            lists=r["lists"],
            ratings=ratings[r["id"]],
        )
        for r in rows
    }


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


TITLE_SEARCH = "(m.title ILIKE {} OR m.farsi_title ILIKE {})"


def movie_search_pattern(query: str | None) -> str | None:
    query = (query or "").strip()[:100]
    return f"%{_escape_like(query)}%" if query else None


SORT_SQL = {
    MovieSort.popular: "popularity DESC, year DESC, id",
    MovieSort.rating: "avg_rating DESC NULLS LAST, popularity DESC, id",
    MovieSort.newest: "year DESC, id",
    MovieSort.oldest: "year ASC, id",
    MovieSort.title: 'farsi_title COLLATE "fa-x-icu", id',
}


async def list_movies(
    *,
    genre: str | None,
    decade: int | None,
    q: str | None,
    sort: MovieSort,
    limit: int,
    offset: int,
) -> list[MovieWithStats]:
    where: list[str] = []
    args: list[Any] = []
    if genre:
        where.append("{} = ANY(m.genres)")
        args.append(genre)
    if decade is not None:
        where.append("m.year >= {} AND m.year < {}")
        args += [decade, decade + 10]
    if pattern := movie_search_pattern(q):
        where.append(f"({TITLE_SEARCH} OR m.director ILIKE {{}})")
        args += [pattern, pattern, pattern]
    rows = await fetch(
        f"""
        WITH s AS (
          SELECT m.id, m.year, m.farsi_title,
            (SELECT count(*) FROM user_films uf WHERE uf.movie = m.id AND uf.kind = 'watched')
            + (SELECT count(*) FROM reviews r WHERE r.movie = m.id AND r.liked)
            + (SELECT count(*) FROM reviews r WHERE r.movie = m.id AND btrim(r.text) <> '')
            + (SELECT count(DISTINCT le.list) FROM list_entries le WHERE le.movie = m.id)
              AS popularity,
            (SELECT avg(r.rating) FROM reviews r WHERE r.movie = m.id) AS avg_rating
          FROM movies m
          {"WHERE " + " AND ".join(where) if where else ""}
        )
        SELECT id FROM s ORDER BY {SORT_SQL[sort]} LIMIT {{}} OFFSET {{}}
        """,
        *args,
        limit,
        offset,
    )
    ids = [r["id"] for r in rows]
    movies = await load_movies(ids)
    stats = await movie_stats(ids)
    return [MovieWithStats(movie=movies[i], stats=stats[i]) for i in ids if i in movies]


async def get_movie_stats(slug: str) -> MovieStats:
    mid = await movie_id(slug)
    return (await movie_stats([mid]))[mid]


async def get_movie_ratings(slug: str) -> RatingStats:
    mid = await movie_id(slug)
    return (await rating_stats_by("movie", [mid]))[mid]


async def genres() -> list[str]:
    rows = await fetch("SELECT DISTINCT unnest(genres) AS genre FROM movies ORDER BY 1")
    return [r["genre"] for r in rows]


async def decades() -> list[int]:
    rows = await fetch("SELECT DISTINCT (year / 10) * 10 AS decade FROM movies ORDER BY 1 DESC")
    return [r["decade"] for r in rows]
