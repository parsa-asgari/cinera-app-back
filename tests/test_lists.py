import re

from app.apps.social.slugs import slugify

from .factories import login, make_list, make_movie, make_user


async def _setup(client):
    await make_user("parsa")
    for slug in ("m1", "m2", "m3"):
        await make_movie(slug)
    return await login(client, "parsa")


async def test_create_list_validation(client):
    headers = await _setup(client)
    good = {"title": "لیست من", "description": "", "ranked": True, "movieSlugs": ["m1", "m2"]}
    cases = [
        ({**good, "title": "   "}, "لیست باید عنوان داشته باشد."),
        ({**good, "title": "x" * 121}, "عنوان لیست بیش از حد طولانی است."),
        ({**good, "description": "x" * 2001}, "توضیحات لیست بیش از حد طولانی است."),
        ({**good, "movieSlugs": []}, "دست‌کم یک فیلم به لیست اضافه کنید."),
        ({**good, "movieSlugs": ["m1", "m1"]}, "یک فیلم دو بار در لیست آمده است."),
        ({**good, "movieSlugs": ["m1", "ghost"]}, "یکی از فیلم‌ها پیدا نشد."),
    ]
    for body, error in cases:
        resp = await client.post("/api/v1/lists", json=body, headers=headers)
        assert resp.status_code == 422, body
        assert resp.json() == {"error": error}
    assert (await client.post("/api/v1/lists", json=good)).status_code == 401


async def test_create_list_and_slug_uniqueness(client):
    headers = await _setup(client)
    body = {"title": "کلاسیک‌ها", "description": "d", "ranked": True, "movieSlugs": ["m2", "m1"]}

    resp = await client.post("/api/v1/lists", json=body, headers=headers)
    assert resp.status_code == 201
    assert resp.json() == {"slug": "klasykha"}
    assert (await client.post("/api/v1/lists", json=body, headers=headers)).json() == {
        "slug": "klasykha-2"
    }
    assert (await client.post("/api/v1/lists", json=body, headers=headers)).json() == {
        "slug": "klasykha-3"
    }

    created = (await client.get("/api/v1/users/parsa/lists/klasykha")).json()
    assert [e["movie"]["slug"] for e in created["entries"]] == ["m2", "m1"]
    assert created["entries"][0]["note"] is None
    assert created["ranked"] is True and created["likes"] == 0
    assert created["user"]["username"] == "parsa"

    # Slugs are per user: another user gets the plain slug.
    await make_user("neda")
    other = await login(client, "neda")
    assert (await client.post("/api/v1/lists", json=body, headers=other)).json() == {
        "slug": "klasykha"
    }


def test_slugify():
    assert slugify("Best Films of 2024!") == "best-films-of-2024"
    assert slugify("فیلم‌های ۲۰۲۴") == "fylmhay-2024"
    assert slugify("Amélie") == "amelie"
    assert re.fullmatch(r"[0-9a-f]{8}", slugify("🎬🎬"))


async def test_delete_list_owner_only(client):
    headers = await _setup(client)
    await make_user("neda")
    resp = await client.post(
        "/api/v1/lists", json={"title": "x", "movieSlugs": ["m1"]}, headers=headers
    )
    list_id = (await client.get("/api/v1/users/parsa/lists/x")).json()["id"]
    assert resp.status_code == 201

    neda = await login(client, "neda")
    resp = await client.delete(f"/api/v1/lists/{list_id}", headers=neda)
    assert resp.status_code == 403
    assert resp.json() == {"error": "فقط سازنده می‌تواند لیست را حذف کند."}
    assert (await client.delete(f"/api/v1/lists/{list_id}", headers=headers)).status_code == 204
    assert (await client.get("/api/v1/users/parsa/lists/x")).status_code == 404
    assert (await client.delete(f"/api/v1/lists/{list_id}", headers=headers)).status_code == 404


async def test_list_sorts_and_movie_lists(client):
    uid = await make_user("parsa")
    m1, m2 = await make_movie("m1"), await make_movie("m2")
    popular = await make_list(uid, [m1], slug="popular", likes=50)
    plain = await make_list(uid, [m2], slug="plain", likes=1)
    from app.db import fetch

    await fetch("UPDATE film_lists SET updated_at = '2026-05-01' WHERE id = {}", plain)
    await fetch("UPDATE film_lists SET created_at = '2025-01-01' WHERE id = {}", popular)

    by = lambda resp: [li["slug"] for li in resp.json()]
    assert by(await client.get("/api/v1/lists")) == ["popular", "plain"]
    assert by(await client.get("/api/v1/lists?sort=recent")) == ["plain", "popular"]
    assert by(await client.get("/api/v1/lists?sort=newest")) == ["plain", "popular"]
    assert by(await client.get("/api/v1/movies/m1/lists")) == ["popular"]
    assert (await client.get("/api/v1/lists/keys")).json() == [
        {"username": "parsa", "slug": "popular"},
        {"username": "parsa", "slug": "plain"},
    ]
