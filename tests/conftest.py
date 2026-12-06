"""Tests run against a separate database (DB_NAME=cinera_test).

The database is recreated and migrated from empty once per session; every test starts
from truncated tables.
"""

import os

os.environ["DB_NAME"] = "cinera_test"
os.environ["ENV"] = "test"

import asyncio
import subprocess
import sys
from pathlib import Path

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient

from app.config import settings
from app.db import fetch
from app.main import app
from app.seed.loader import TABLES

assert settings.db_name == "cinera_test", "tests must never touch the development database"

ROOT = Path(__file__).resolve().parent.parent


async def _recreate_database() -> None:
    conn = await asyncpg.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password,
        database="postgres",
    )
    try:
        await conn.execute("DROP DATABASE IF EXISTS cinera_test WITH (FORCE)")
        await conn.execute("CREATE DATABASE cinera_test")
    finally:
        await conn.close()


@pytest.fixture(scope="session", autouse=True)
def database() -> None:
    asyncio.run(_recreate_database())
    result = subprocess.run(
        [sys.executable, "-m", "piccolo.main", "migrations", "forwards", "all"],
        cwd=ROOT,
        env={**os.environ, "DB_NAME": "cinera_test", "PICCOLO_CONF": "piccolo_conf"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.fixture
async def client():
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        await fetch(f"TRUNCATE {', '.join(TABLES)} RESTART IDENTITY CASCADE")
        yield client
