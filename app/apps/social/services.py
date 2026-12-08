from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

import asyncpg
from fastapi import HTTPException

from app.apps.accounts import services as accounts
from app.apps.accounts.services import Viewer
from app.apps.catalog import services as catalog
from app.apps.catalog.schemas import STAR_VALUES, RatingStats
from app.db import fetch, fetchrow, transaction
from app.errors import LIST_NOT_FOUND, REVIEW_NOT_FOUND

from .schemas import (
    CreateListInput,
    CreateListOut,
    FilmListWithContext,
    LikeOut,
    ListKey,
    LogFilmInput,
    ReviewKey,
    ReviewOut,
    ReviewWithContext,
    UserCard,
    UserFilmOut,
)
from .slugs import slugify, unique_slug

MAX_REVIEW_LENGTH = 5000
MAX_LIST_TITLE = 120
MAX_LIST_DESCRIPTION = 2000


class ReviewSort(StrEnum):
    popular = "popular"
    recent = "recent"


class ListSort(StrEnum):
    popular = "popular"
    recent = "recent"
    newest = "newest"


class Shelf(StrEnum):
    watched = "watched"
    watchlist = "watchlist"
    favorites = "favorites"


# ---- Likes (shared by reviews, lists and articles) ----

LIKE_TARGETS = {
    # target: (like table, like FK column, target table)
    "review": ("review_likes", "review", "reviews"),
    "list": ("list_likes", "list", "film_lists"),
    "article": ("article_likes", "article", "articles"),
}


async def viewer_likes(kind: str, viewer: Viewer | None, ids: list[int]) -> set[int]:
    if viewer is None or not ids:
        return set()
    like_table, column, _ = LIKE_TARGETS[kind]
    rows = await fetch(
        f'SELECT "{column}" AS id FROM {like_table} WHERE "user" = {{}} AND "{column}" = ANY({{}})',
        viewer.id,
        list(ids),
    )
    return {r["id"] for r in rows}


async def set_like(kind: str, viewer: Viewer, target_id: int, liked: bool) -> LikeOut:
    """Idempotent like/unlike. The like row and the denormalized counter change together."""
    like_table, column, target_table = LIKE_TARGETS[kind]
    async with transaction():
        if liked:
            changed = await fetch(
                f'INSERT INTO {like_table} ("user", "{column}") VALUES ({{}}, {{}}) '
                f'ON CONFLICT ("user", "{column}") DO NOTHING RETURNING id',
                viewer.id,
                target_id,
            )
            delta = "+ 1"
        else:
            changed = await fetch(
                f'DELETE FROM {like_table} WHERE "user" = {{}} AND "{column}" = {{}} RETURNING id',
                viewer.id,
                target_id,
            )
            delta = "- 1"
        if changed:
            row = await fetchrow(
                f"UPDATE {target_table} SET like_count = greatest(like_count {delta}, 0) "
                "WHERE id = {} RETURNING like_count",
                target_id,
            )
        else:
            row = await fetchrow(
                f"SELECT like_count FROM {target_table} WHERE id = {{}}", target_id
            )
    return LikeOut(liked=liked, likes=row["like_count"])


# ---- Reviews ----

REVIEW_SELECT = """
    SELECT r.id, r."user" AS user_id, r.movie AS movie_id, u.username, m.slug AS movie_slug,
      r.rating, r.liked, r.text, r.watched_on, r.created_at, r.rewatch, r.spoilers, r.like_count
    FROM reviews r
    JOIN users u ON u.id = r."user"
    JOIN movies m ON m.id = r.movie
"""

REVIEW_ORDER = {
    ReviewSort.popular: "r.like_count DESC, r.created_at DESC, r.id DESC",
    ReviewSort.recent: "r.created_at DESC, r.id DESC",
}


def _review(row: dict[str, Any], viewer_liked: bool) -> ReviewOut:
    return ReviewOut(
        id=str(row["id"]),
        username=row["username"],
        movie_slug=row["movie_slug"],
        rating=row["rating"],
        liked=row["liked"],
        text=row["text"],
        watched_on=row["watched_on"],
        created_at=row["created_at"],
        rewatch=row["rewatch"],
        spoilers=row["spoilers"],
        likes=row["like_count"],
        viewer_liked=viewer_liked,
    )


async def _with_context(rows: list[dict[str, Any]], viewer: Viewer | None):
    users = await accounts.load_users([r["user_id"] for r in rows])
    movies = await catalog.load_movies([r["movie_id"] for r in rows])
    liked = await viewer_likes("review", viewer, [r["id"] for r in rows])
    return [
        ReviewWithContext(
            **_review(r, r["id"] in liked).model_dump(),
            user=users[r["user_id"]],
            movie=movies[r["movie_id"]],
        )
        for r in rows
    ]


async def reviews_for_movie(
    slug: str, sort: ReviewSort, viewer: Viewer | None, limit: int, offset: int
) -> list[ReviewWithContext]:
    mid = await catalog.movie_id(slug)
    rows = await fetch(
        f"{REVIEW_SELECT} WHERE r.movie = {{}} AND u.is_active "
        f"ORDER BY {REVIEW_ORDER[sort]} LIMIT {{}} OFFSET {{}}",
        mid,
        limit,
        offset,
    )
    return await _with_context(rows, viewer)


async def reviews_by_user(
    username: str, sort: ReviewSort, viewer: Viewer | None, limit: int, offset: int
) -> list[ReviewWithContext]:
    uid = await accounts.user_id(username)
    rows = await fetch(
        f'{REVIEW_SELECT} WHERE r."user" = {{}} ORDER BY {REVIEW_ORDER[sort]} '
        "LIMIT {} OFFSET {}",
        uid,
        limit,
        offset,
    )
    return await _with_context(rows, viewer)


async def popular_reviews(viewer: Viewer | None, limit: int, offset: int):
    rows = await fetch(
        f"{REVIEW_SELECT} WHERE u.is_active ORDER BY {REVIEW_ORDER[ReviewSort.popular]} "
        "LIMIT {} OFFSET {}",
        limit,
        offset,
    )
    return await _with_context(rows, viewer)


async def get_review(username: str, movie_slug: str, viewer: Viewer | None) -> ReviewWithContext:
    uid = await accounts.user_id(username)
    mid = await catalog.movie_id(movie_slug)
    rows = await fetch(f'{REVIEW_SELECT} WHERE r."user" = {{}} AND r.movie = {{}}', uid, mid)
    if not rows:
        raise HTTPException(404, REVIEW_NOT_FOUND)
    return (await _with_context(rows, viewer))[0]


async def review_keys(limit: int, offset: int) -> list[ReviewKey]:
    rows = await fetch(
        'SELECT u.username, m.slug FROM reviews r JOIN users u ON u.id = r."user" '
        "JOIN movies m ON m.id = r.movie WHERE u.is_active ORDER BY r.id LIMIT {} OFFSET {}",
        limit,
        offset,
    )
    return [ReviewKey(username=r["username"], movie_slug=r["slug"]) for r in rows]


def latest_date_anywhere() -> datetime:
    # A date is "in the future" only if it hasn't started in any time zone (UTC+14).
    return datetime.now(UTC) + timedelta(hours=14)


async def log_film(viewer: Viewer, movie_slug: str, data: LogFilmInput) -> ReviewWithContext:
    """Upsert the viewer's review, mark the film watched and take it off the watchlist."""
    if data.movie_slug is not None and data.movie_slug != movie_slug:
        raise HTTPException(422, "فیلم درخواست با آدرس یکی نیست.")
    if data.rating is not None and data.rating not in STAR_VALUES:
        raise HTTPException(422, "امتیاز نامعتبر است.")
    if len(data.text) > MAX_REVIEW_LENGTH:
        raise HTTPException(422, "متن نظر بیش از حد طولانی است.")
    if data.watched_on > latest_date_anywhere().date():
        raise HTTPException(422, "تاریخ تماشا نامعتبر است.")

    mid = await catalog.movie_id(movie_slug)
    async with transaction():
        await fetch(
            """
            INSERT INTO reviews ("user", movie, rating, liked, text, watched_on, created_at,
                                 rewatch, spoilers, like_count)
            VALUES ({}, {}, {}, {}, {}, {}, current_date, {}, {}, 0)
            ON CONFLICT ("user", movie) DO UPDATE SET
              rating = EXCLUDED.rating, liked = EXCLUDED.liked, text = EXCLUDED.text,
              watched_on = EXCLUDED.watched_on, rewatch = EXCLUDED.rewatch,
              spoilers = EXCLUDED.spoilers
            """,
            viewer.id,
            mid,
            data.rating,
            data.liked,
            data.text,
            data.watched_on,
            data.rewatch,
            data.spoilers,
        )
        await fetch(
            "INSERT INTO user_films (\"user\", movie, kind) VALUES ({}, {}, 'watched') "
            'ON CONFLICT ("user", movie, kind) DO NOTHING',
            viewer.id,
            mid,
        )
        await fetch(
            "DELETE FROM user_films WHERE \"user\" = {} AND movie = {} AND kind = 'watchlist'",
            viewer.id,
            mid,
        )
    return await get_review(viewer.username, movie_slug, viewer)


async def delete_review(viewer: Viewer, movie_slug: str) -> None:
    mid = await catalog.movie_id(movie_slug)
    deleted = await fetch(
        'DELETE FROM reviews WHERE "user" = {} AND movie = {} RETURNING id', viewer.id, mid
    )
    if not deleted:
        raise HTTPException(404, REVIEW_NOT_FOUND)


async def like_review(viewer: Viewer, review_id: int, liked: bool) -> LikeOut:
    if await fetchrow("SELECT id FROM reviews WHERE id = {}", review_id) is None:
        raise HTTPException(404, REVIEW_NOT_FOUND)
    return await set_like("review", viewer, review_id, liked)


async def user_rating_stats(username: str) -> RatingStats:
    uid = await accounts.user_id(username)
    return (await catalog.rating_stats_by("user", [uid]))[uid]


# ---- Shelves (watched, watchlist, favorites) ----


async def _shelf_movie_ids(user_ids: list[int], shelf: Shelf, limit: int, offset: int):
    """{user id: [movie ids in shelf order]}; limit/offset apply per user."""
    if shelf is Shelf.favorites:
        source, order = 'SELECT "user", movie, position AS ord FROM favorites', "ord"
    else:
        source = f"SELECT \"user\", movie, id AS ord FROM user_films WHERE kind = '{shelf}'"
        order = "ord"
    rows = await fetch(
        f"""
        SELECT uid, movie FROM (
          SELECT s."user" AS uid, s.movie,
            row_number() OVER (PARTITION BY s."user" ORDER BY s.{order}) AS rn
          FROM ({source}) s WHERE s."user" = ANY({{}})
        ) t WHERE rn > {{}} AND rn <= {{}} ORDER BY uid, rn
        """,
        list(user_ids),
        offset,
        offset + limit,
    )
    result: dict[int, list[int]] = {uid: [] for uid in user_ids}
    for r in rows:
        result[r["uid"]].append(r["movie"])
    return result


async def _shelves(
    user_ids: list[int], shelf: Shelf, viewer: Viewer | None, limit: int, offset: int
) -> dict[int, list[UserFilmOut]]:
    shelves = await _shelf_movie_ids(user_ids, shelf, limit, offset)
    all_movies = [m for ids in shelves.values() for m in ids]
    movies = await catalog.load_movies(all_movies)
    review_rows = await fetch(
        f'{REVIEW_SELECT} WHERE (r."user", r.movie) IN '
        "(SELECT * FROM unnest({}::int[], {}::int[]))",
        [uid for uid, ids in shelves.items() for _ in ids],
        [m for ids in shelves.values() for m in ids],
    )
    liked = await viewer_likes("review", viewer, [r["id"] for r in review_rows])
    reviews = {(r["user_id"], r["movie_id"]): _review(r, r["id"] in liked) for r in review_rows}
    return {
        uid: [
            UserFilmOut(movie=movies[m], review=reviews.get((uid, m))) for m in ids if m in movies
        ]
        for uid, ids in shelves.items()
    }


async def user_films(
    username: str, shelf: Shelf, viewer: Viewer | None, limit: int, offset: int
) -> list[UserFilmOut]:
    uid = await accounts.user_id(username)
    return (await _shelves([uid], shelf, viewer, limit, offset))[uid]


async def user_cards(viewer: Viewer | None, limit: int, offset: int) -> list[UserCard]:
    ids = await accounts.user_ids_by_followers(limit, offset)
    profiles = await accounts.load_profiles(ids, viewer)
    stats = await accounts.user_stats(ids)
    favorites = await _shelves(ids, Shelf.favorites, viewer, 4, 0)
    return [
        UserCard(user=profile, stats=stats[uid], favorites=favorites[uid])
        for uid, profile in zip(ids, profiles, strict=True)
    ]


# ---- Lists ----

LIST_ORDER = {
    ListSort.popular: "l.like_count DESC, l.updated_at DESC, l.id DESC",
    ListSort.recent: "l.updated_at DESC, l.id DESC",
    ListSort.newest: "l.created_at DESC, l.id DESC",
}


async def _lists_with_context(rows: list[dict[str, Any]], viewer: Viewer | None):
    list_ids = [r["id"] for r in rows]
    entries = await fetch(
        "SELECT list, movie, note FROM list_entries WHERE list = ANY({}) ORDER BY list, position",
        list_ids,
    )
    users = await accounts.load_users([r["user_id"] for r in rows])
    movies = await catalog.load_movies([e["movie"] for e in entries])
    liked = await viewer_likes("list", viewer, list_ids)
    by_list: dict[int, list[dict]] = {i: [] for i in list_ids}
    for e in entries:
        if e["movie"] in movies:
            by_list[e["list"]].append({"movie": movies[e["movie"]], "note": e["note"]})
    return [
        FilmListWithContext(
            id=str(r["id"]),
            slug=r["slug"],
            username=r["username"],
            title=r["title"],
            description=r["description"],
            ranked=r["ranked"],
            created_at=r["created_at"],
            updated_at=r["updated_at"],
            likes=r["like_count"],
            user=users[r["user_id"]],
            entries=by_list[r["id"]],
            viewer_liked=r["id"] in liked,
        )
        for r in rows
    ]


LIST_SELECT = """
    SELECT l.id, l."user" AS user_id, u.username, l.slug, l.title, l.description, l.ranked,
      l.created_at, l.updated_at, l.like_count
    FROM film_lists l JOIN users u ON u.id = l."user"
"""


async def lists(sort: ListSort, viewer: Viewer | None, limit: int, offset: int):
    rows = await fetch(
        f"{LIST_SELECT} WHERE u.is_active ORDER BY {LIST_ORDER[sort]} LIMIT {{}} OFFSET {{}}",
        limit,
        offset,
    )
    return await _lists_with_context(rows, viewer)


async def lists_by_user(
    username: str, sort: ListSort, viewer: Viewer | None, limit: int, offset: int
):
    uid = await accounts.user_id(username)
    rows = await fetch(
        f'{LIST_SELECT} WHERE l."user" = {{}} ORDER BY {LIST_ORDER[sort]} LIMIT {{}} OFFSET {{}}',
        uid,
        limit,
        offset,
    )
    return await _lists_with_context(rows, viewer)


async def get_list(username: str, slug: str, viewer: Viewer | None) -> FilmListWithContext:
    uid = await accounts.user_id(username)
    rows = await fetch(f'{LIST_SELECT} WHERE l."user" = {{}} AND l.slug = {{}}', uid, slug)
    if not rows:
        raise HTTPException(404, LIST_NOT_FOUND)
    return (await _lists_with_context(rows, viewer))[0]


async def lists_for_movie(slug: str, viewer: Viewer | None, limit: int, offset: int):
    mid = await catalog.movie_id(slug)
    rows = await fetch(
        f"{LIST_SELECT} WHERE u.is_active AND EXISTS "
        "(SELECT 1 FROM list_entries e WHERE e.list = l.id AND e.movie = {}) "
        f"ORDER BY {LIST_ORDER[ListSort.popular]} LIMIT {{}} OFFSET {{}}",
        mid,
        limit,
        offset,
    )
    return await _lists_with_context(rows, viewer)


async def list_keys(limit: int, offset: int) -> list[ListKey]:
    rows = await fetch(
        f"{LIST_SELECT} WHERE u.is_active ORDER BY l.id LIMIT {{}} OFFSET {{}}", limit, offset
    )
    return [ListKey(username=r["username"], slug=r["slug"]) for r in rows]


async def create_list(viewer: Viewer, data: CreateListInput) -> CreateListOut:
    title = data.title.strip()
    if not title:
        raise HTTPException(422, "لیست باید عنوان داشته باشد.")
    if len(title) > MAX_LIST_TITLE:
        raise HTTPException(422, "عنوان لیست بیش از حد طولانی است.")
    if len(data.description) > MAX_LIST_DESCRIPTION:
        raise HTTPException(422, "توضیحات لیست بیش از حد طولانی است.")
    if not data.movie_slugs:
        raise HTTPException(422, "دست‌کم یک فیلم به لیست اضافه کنید.")
    if len(set(data.movie_slugs)) != len(data.movie_slugs):
        raise HTTPException(422, "یک فیلم دو بار در لیست آمده است.")
    movie_ids = await catalog.movie_ids_for_slugs(data.movie_slugs)
    if len(movie_ids) != len(data.movie_slugs):
        raise HTTPException(422, "یکی از فیلم‌ها پیدا نشد.")

    base = slugify(title)
    for _attempt in range(3):
        taken = {
            r["slug"]
            for r in await fetch(
                'SELECT slug FROM film_lists WHERE "user" = {} AND (slug = {} OR slug LIKE {})',
                viewer.id,
                base,
                f"{base}-%",
            )
        }
        slug = unique_slug(base, taken)
        try:
            async with transaction():
                row = await fetchrow(
                    'INSERT INTO film_lists ("user", slug, title, description, ranked, '
                    "created_at, updated_at, like_count) "
                    "VALUES ({}, {}, {}, {}, {}, current_date, current_date, 0) RETURNING id",
                    viewer.id,
                    slug,
                    title,
                    data.description,
                    data.ranked,
                )
                await fetch(
                    "INSERT INTO list_entries (list, movie, position, note) "
                    "SELECT {}, movie, position, NULL "
                    "FROM unnest({}::int[]) WITH ORDINALITY AS t(movie, position)",
                    row["id"],
                    [movie_ids[s] for s in data.movie_slugs],
                )
            return CreateListOut(slug=slug)
        except asyncpg.exceptions.UniqueViolationError:
            continue  # someone took the slug between our check and insert; try again
    raise HTTPException(409, "ساخت لیست با این عنوان ممکن نشد. دوباره تلاش کنید.")


async def delete_list(viewer: Viewer, list_id: int) -> None:
    row = await fetchrow('SELECT "user" AS user_id FROM film_lists WHERE id = {}', list_id)
    if row is None:
        raise HTTPException(404, LIST_NOT_FOUND)
    if row["user_id"] != viewer.id:
        raise HTTPException(403, "فقط سازنده می‌تواند لیست را حذف کند.")
    await fetch("DELETE FROM film_lists WHERE id = {}", list_id)


async def like_list(viewer: Viewer, list_id: int, liked: bool) -> LikeOut:
    if await fetchrow("SELECT id FROM film_lists WHERE id = {}", list_id) is None:
        raise HTTPException(404, LIST_NOT_FOUND)
    return await set_like("list", viewer, list_id, liked)
