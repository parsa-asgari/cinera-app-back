from app.db import fetch
from app.staff import set_staff

from .factories import login, make_movie, make_user

USER_KEYS = {
    "username", "displayName", "avatar", "bio", "location", "joinedAt",
    "favorites", "watched", "watchlist", "following", "isStaff",
}  # fmt: skip


async def test_login_success_is_case_insensitive(client):
    await make_user("parsa", email="parsa@philmera.test")
    resp = await client.post(
        "/api/v1/auth/login", json={"email": "  PARSA@Philmera.TEST", "password": "secret-pass"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["user"] == {"username": "parsa", "displayName": "Parsa", "avatar": None}
    assert len(body["token"]) >= 40
    assert "expiresAt" in body
    # Only the hash is stored.
    rows = await fetch("SELECT token_hash FROM sessions")
    assert rows[0]["token_hash"] != body["token"] and len(rows[0]["token_hash"]) == 64


async def test_login_failure(client):
    await make_user("parsa")
    for email, password in [("parsa@philmera.test", "wrong"), ("nobody@philmera.test", "x")]:
        resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert resp.status_code == 401
        assert resp.json() == {"error": "ایمیل یا رمز عبور اشتباه است."}


async def test_inactive_user_cannot_log_in(client):
    await make_user("parsa")
    await fetch("UPDATE users SET is_active = false")
    resp = await client.post(
        "/api/v1/auth/login", json={"email": "parsa@philmera.test", "password": "secret-pass"}
    )
    assert resp.status_code == 401


async def test_me_with_and_without_token(client):
    uid = await make_user("parsa")
    mid = await make_movie("godfather-1972")
    await fetch('INSERT INTO favorites ("user", movie, position) VALUES ({}, {}, 1)', uid, mid)

    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401
    assert resp.json() == {"error": "ابتدا وارد شوید."}

    resp = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer nonsense"})
    assert resp.status_code == 401

    headers = await login(client, "parsa")
    resp = await client.get("/api/v1/auth/me", headers=headers)
    assert resp.status_code == 200
    me = resp.json()
    assert set(me) == USER_KEYS
    assert me["favorites"] == ["godfather-1972"]
    assert me["joinedAt"] == "2024-01-01"
    assert me["isStaff"] is False
    assert "passwordHash" not in me and "email" not in me

    await set_staff("parsa", True)
    resp = await client.get("/api/v1/auth/me", headers=headers)
    assert resp.json()["isStaff"] is True


async def test_logout_invalidates_token(client):
    await make_user("parsa")
    headers = await login(client, "parsa")
    other = await login(client, "parsa")

    resp = await client.post("/api/v1/auth/logout", headers=headers)
    assert resp.status_code == 204
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401
    assert (await client.post("/api/v1/auth/logout", headers=headers)).status_code == 401
    # Other sessions stay valid.
    assert (await client.get("/api/v1/auth/me", headers=other)).status_code == 200


async def test_expired_session_is_rejected(client):
    await make_user("parsa")
    headers = await login(client, "parsa")
    await fetch("UPDATE sessions SET expires_at = now() - interval '1 second'")
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401
    # Reads still work, anonymously.
    assert (await client.get("/api/v1/users/parsa", headers=headers)).status_code == 200
