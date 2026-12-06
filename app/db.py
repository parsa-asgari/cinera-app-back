"""Thin helpers over Piccolo raw queries (``{}`` placeholders, run in the current transaction)."""

import json
from typing import Any

from app.apps.core.tables import User


async def fetch(sql: str, *args: Any) -> list[dict[str, Any]]:
    return await User.raw(sql, *args)


async def fetchrow(sql: str, *args: Any) -> dict[str, Any] | None:
    rows = await fetch(sql, *args)
    return rows[0] if rows else None


async def fetchval(sql: str, *args: Any) -> Any:
    row = await fetchrow(sql, *args)
    return next(iter(row.values())) if row else None


def transaction():
    return User._meta.db.transaction()


def load_json(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


def ordered(ids: list[int], by_id: dict[int, Any]) -> list[Any]:
    return [by_id[i] for i in ids if i in by_id]
