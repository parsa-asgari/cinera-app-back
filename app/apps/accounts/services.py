import hashlib
import secrets
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException

from app.config import settings
from app.db import fetch, fetchrow
from app.errors import USER_NOT_FOUND

from .schemas import FollowOut, LoginOut, SessionUser, UserOut, UserProfileOut, UserStats

INVALID_LOGIN = "ایمیل یا رمز عبور اشتباه است."
CANNOT_FOLLOW_SELF = "نمی‌توانید خودتان را دنبال کنید."

_hasher = PasswordHasher()
# Verified against when the email is unknown, so both failures take about as long.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


@dataclass(frozen=True)
class Viewer:
    id: int
    username: str
    token_hash: str
    is_staff: bool


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def login(email: str, password: str) -> LoginOut:
    row = await fetchrow(
        "SELECT id, username, display_name, avatar, password_hash FROM users "
        "WHERE lower(email) = lower({}) AND is_active",
        email.strip(),
    )
    if row is None:
        verify_password(_DUMMY_HASH, password)
        raise HTTPException(401, INVALID_LOGIN)
    if not verify_password(row["password_hash"], password):
        raise HTTPException(401, INVALID_LOGIN)

    token = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    expires_at = now + timedelta(days=settings.session_ttl_days)
    await fetch(
        'INSERT INTO sessions ("user", token_hash, created_at, expires_at) VALUES ({}, {}, {}, {})',
        row["id"],
        hash_token(token),
        now,
        expires_at,
    )
    return LoginOut(
        token=token,
        expires_at=expires_at,
        user=SessionUser(
            username=row["username"], display_name=row["display_name"], avatar=row["avatar"]
        ),
    )


async def viewer_for_token(token: str) -> Viewer | None:
    token_hash = hash_token(token)
    row = await fetchrow(
        'SELECT u.id, u.username, u.is_staff FROM sessions s JOIN users u ON u.id = s."user" '
        "WHERE s.token_hash = {} AND s.expires_at > now() AND u.is_active",
        token_hash,
    )
    return Viewer(row["id"], row["username"], token_hash, row["is_staff"]) if row else None


async def logout(viewer: Viewer) -> None:
    await fetch("DELETE FROM sessions WHERE token_hash = {}", viewer.token_hash)


# ---- Users ----


async def user_id(username: str) -> int:
    row = await fetchrow("SELECT id FROM users WHERE username = {} AND is_active", username)
    if row is None:
        raise HTTPException(404, USER_NOT_FOUND)
    return row["id"]


async def load_users(ids: list[int]) -> dict[int, UserOut]:
    """Full `User` shapes (with slug arrays) for many users, in four queries."""
    ids = list(dict.fromkeys(ids))
    if not ids:
        return {}
    users = await fetch(
        "SELECT id, username, display_name, avatar, bio, location, joined_at "
        "FROM users WHERE id = ANY({})",
        ids,
    )
    favorites = await fetch(
        'SELECT f."user" AS uid, m.slug FROM favorites f JOIN movies m ON m.id = f.movie '
        'WHERE f."user" = ANY({}) ORDER BY f.position',
        ids,
    )
    films = await fetch(
        'SELECT uf."user" AS uid, uf.kind, m.slug FROM user_films uf '
        'JOIN movies m ON m.id = uf.movie WHERE uf."user" = ANY({}) ORDER BY uf.id',
        ids,
    )
    following = await fetch(
        "SELECT f.follower AS uid, u.username FROM follows f JOIN users u ON u.id = f.followee "
        "WHERE f.follower = ANY({}) ORDER BY f.id",
        ids,
    )
    slugs: dict[tuple[int, str], list[str]] = defaultdict(list)
    for r in favorites:
        slugs[r["uid"], "favorites"].append(r["slug"])
    for r in films:
        slugs[r["uid"], r["kind"]].append(r["slug"])
    for r in following:
        slugs[r["uid"], "following"].append(r["username"])
    return {
        u["id"]: UserOut(
            username=u["username"],
            display_name=u["display_name"],
            avatar=u["avatar"],
            bio=u["bio"],
            location=u["location"],
            joined_at=u["joined_at"],
            favorites=slugs[u["id"], "favorites"],
            watched=slugs[u["id"], "watched"],
            watchlist=slugs[u["id"], "watchlist"],
            following=slugs[u["id"], "following"],
        )
        for u in users
    }


async def viewer_follows(viewer: Viewer | None, ids: list[int]) -> set[int]:
    if viewer is None or not ids:
        return set()
    rows = await fetch(
        "SELECT followee FROM follows WHERE follower = {} AND followee = ANY({})",
        viewer.id,
        list(ids),
    )
    return {r["followee"] for r in rows}


async def load_profiles(ids: list[int], viewer: Viewer | None) -> list[UserProfileOut]:
    users = await load_users(ids)
    followed = await viewer_follows(viewer, ids)
    return [
        UserProfileOut(**users[uid].model_dump(), viewer_follows=uid in followed)
        for uid in ids
        if uid in users
    ]


async def get_profile(username: str, viewer: Viewer | None) -> UserProfileOut:
    uid = await user_id(username)
    return (await load_profiles([uid], viewer))[0]


async def user_stats(ids: list[int]) -> dict[int, UserStats]:
    if not ids:
        return {}
    year = datetime.now(UTC).year
    rows = await fetch(
        """
        SELECT u.id,
          (SELECT count(*) FROM user_films uf WHERE uf."user" = u.id AND uf.kind = 'watched')
            AS films,
          (SELECT count(*) FROM reviews r
            WHERE r."user" = u.id AND extract(year FROM r.watched_on) = {}) AS this_year,
          (SELECT count(*) FROM reviews r WHERE r."user" = u.id AND btrim(r.text) <> '')
            AS reviews,
          (SELECT count(*) FROM film_lists l WHERE l."user" = u.id) AS lists,
          (SELECT count(*) FROM follows f WHERE f.followee = u.id) AS followers,
          (SELECT count(*) FROM follows f WHERE f.follower = u.id) AS following
        FROM users u WHERE u.id = ANY({})
        """,
        year,
        list(ids),
    )
    return {r.pop("id"): UserStats(**r) for r in rows}


async def get_user_stats(username: str) -> UserStats:
    uid = await user_id(username)
    return (await user_stats([uid]))[uid]


async def user_ids_by_followers(limit: int, offset: int) -> list[int]:
    rows = await fetch(
        """
        SELECT u.id FROM users u
        LEFT JOIN follows f ON f.followee = u.id
        WHERE u.is_active
        GROUP BY u.id
        ORDER BY count(f.id) DESC, u.joined_at, u.id
        LIMIT {} OFFSET {}
        """,
        limit,
        offset,
    )
    return [r["id"] for r in rows]


async def followers(username: str, viewer: Viewer | None, limit: int, offset: int):
    uid = await user_id(username)
    rows = await fetch(
        "SELECT f.follower AS id FROM follows f JOIN users u ON u.id = f.follower "
        "WHERE f.followee = {} AND u.is_active ORDER BY f.id LIMIT {} OFFSET {}",
        uid,
        limit,
        offset,
    )
    return await load_profiles([r["id"] for r in rows], viewer)


async def following(username: str, viewer: Viewer | None, limit: int, offset: int):
    uid = await user_id(username)
    rows = await fetch(
        "SELECT f.followee AS id FROM follows f JOIN users u ON u.id = f.followee "
        "WHERE f.follower = {} AND u.is_active ORDER BY f.id LIMIT {} OFFSET {}",
        uid,
        limit,
        offset,
    )
    return await load_profiles([r["id"] for r in rows], viewer)


async def _follow_state(viewer: Viewer, followee: int) -> FollowOut:
    row = await fetchrow(
        "SELECT EXISTS (SELECT 1 FROM follows WHERE follower = {} AND followee = {}) AS following,"
        " (SELECT count(*) FROM follows WHERE followee = {}) AS followers",
        viewer.id,
        followee,
        followee,
    )
    return FollowOut(following=row["following"], followers=row["followers"])


async def follow(viewer: Viewer, username: str) -> FollowOut:
    followee = await user_id(username)
    if followee == viewer.id:
        raise HTTPException(422, CANNOT_FOLLOW_SELF)
    await fetch(
        "INSERT INTO follows (follower, followee, created_at) VALUES ({}, {}, now()) "
        "ON CONFLICT (follower, followee) DO NOTHING",
        viewer.id,
        followee,
    )
    return await _follow_state(viewer, followee)


async def unfollow(viewer: Viewer, username: str) -> FollowOut:
    followee = await user_id(username)
    if followee == viewer.id:
        raise HTTPException(422, CANNOT_FOLLOW_SELF)
    await fetch("DELETE FROM follows WHERE follower = {} AND followee = {}", viewer.id, followee)
    return await _follow_state(viewer, followee)
