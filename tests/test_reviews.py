from datetime import UTC, datetime, timedelta

from app.db import fetch

from .factories import add_shelf, login, make_movie, make_review, make_user

LOG = {
    "rating": 4.5,
    "liked": True,
    "text": "عالی بود",
    "watchedOn": "2026-11-01",
    "rewatch": False,
    "spoilers": False,
}


async def test_log_film_upserts_and_updates_shelves(client):
    uid = await make_user("parsa")
    mid = await make_movie("godfather-1972")
    await add_shelf(uid, mid, "watchlist")
    headers = await login(client, "parsa")

    resp = await client.put("/api/v1/me/reviews/godfather-1972", json=LOG, headers=headers)
    assert resp.status_code == 200, resp.text
    first = resp.json()
    assert first["rating"] == 4.5 and first["movieSlug"] == "godfather-1972"
    assert first["user"]["watched"] == ["godfather-1972"]
    assert first["user"]["watchlist"] == []
    assert first["viewerLiked"] is False and first["likes"] == 0

    second = {**LOG, "movieSlug": "godfather-1972", "rating": None, "text": "دوباره دیدم"}
    resp = await client.put("/api/v1/me/reviews/godfather-1972", json=second, headers=headers)
    assert resp.status_code == 200
    updated = resp.json()
    assert updated["id"] == first["id"]
    assert updated["rating"] is None and updated["text"] == "دوباره دیدم"
    assert len(await fetch("SELECT id FROM reviews")) == 1
    kinds = await fetch("SELECT kind FROM user_films")
    assert [k["kind"] for k in kinds] == ["watched"]

    page = (await client.get("/api/v1/users/parsa/reviews/godfather-1972")).json()
    assert page["id"] == first["id"] and page["movie"]["farsititle"] == "فیلم"


async def test_log_film_validation(client):
    await make_user("parsa")
    await make_movie("godfather-1972")
    headers = await login(client, "parsa")
    url = "/api/v1/me/reviews/godfather-1972"

    future = (datetime.now(UTC) + timedelta(days=3)).date().isoformat()
    cases = [
        ({**LOG, "rating": 4.3}, "امتیاز نامعتبر است."),
        ({**LOG, "rating": 0}, "امتیاز نامعتبر است."),
        ({**LOG, "rating": 5.5}, "امتیاز نامعتبر است."),
        ({**LOG, "text": "x" * 5001}, "متن نقد بیش از حد طولانی است."),
        ({**LOG, "watchedOn": future}, "تاریخ تماشا نامعتبر است."),
        ({**LOG, "movieSlug": "other"}, "فیلم درخواست با آدرس یکی نیست."),
    ]
    for body, error in cases:
        resp = await client.put(url, json=body, headers=headers)
        assert resp.status_code == 422, body
        assert resp.json() == {"error": error}

    resp = await client.put(url, json={**LOG, "watchedOn": "not-a-date"}, headers=headers)
    assert resp.status_code == 422
    resp = await client.put("/api/v1/me/reviews/ghost", json=LOG, headers=headers)
    assert resp.status_code == 404
    assert resp.json() == {"error": "فیلم پیدا نشد."}
    # 5000 characters is fine.
    resp = await client.put(url, json={**LOG, "text": "x" * 5000}, headers=headers)
    assert resp.status_code == 200


async def test_delete_review(client):
    await make_user("parsa")
    await make_user("neda")
    await make_movie("godfather-1972")
    headers = await login(client, "parsa")
    await client.put("/api/v1/me/reviews/godfather-1972", json=LOG, headers=headers)

    neda = await login(client, "neda")
    resp = await client.delete("/api/v1/me/reviews/godfather-1972", headers=neda)
    assert resp.status_code == 404  # neda has no review; parsa's stays
    assert len(await fetch("SELECT id FROM reviews")) == 1

    resp = await client.delete("/api/v1/me/reviews/godfather-1972", headers=headers)
    assert resp.status_code == 204
    assert await fetch("SELECT id FROM reviews") == []


async def test_review_sorts_and_popular(client):
    a, b = await make_user("a"), await make_user("b")
    mid = await make_movie("m")
    from datetime import date

    old = await make_review(a, mid, likes=10, created_at=date(2026, 1, 1))
    new = await make_review(b, mid, likes=1, created_at=date(2026, 6, 1))

    popular = (await client.get("/api/v1/movies/m/reviews")).json()
    assert [r["id"] for r in popular] == [str(old), str(new)]
    recent = (await client.get("/api/v1/movies/m/reviews?sort=recent")).json()
    assert [r["id"] for r in recent] == [str(new), str(old)]
    assert set(recent[0]) >= {"user", "movie", "viewerLiked", "watchedOn", "createdAt"}

    top = (await client.get("/api/v1/reviews/popular?limit=1")).json()
    assert [r["id"] for r in top] == [str(old)]
    keys = (await client.get("/api/v1/reviews/keys")).json()
    assert keys == [{"username": "a", "movieSlug": "m"}, {"username": "b", "movieSlug": "m"}]


async def test_rating_stats_buckets_and_average(client):
    mid = await make_movie("m")
    ratings = [5, 4.5, 4.5, 0.5, None]
    for i, rating in enumerate(ratings):
        await make_review(await make_user(f"u{i}"), mid, rating=rating)

    stats = (await client.get("/api/v1/movies/m/ratings")).json()
    assert stats["count"] == 4
    assert stats["average"] == (5 + 4.5 + 4.5 + 0.5) / 4
    assert [b["value"] for b in stats["buckets"]] == [0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5]
    assert {b["value"]: b["count"] for b in stats["buckets"] if b["count"]} == {
        0.5: 1,
        4.5: 2,
        5: 1,
    }

    empty = (await client.get("/api/v1/users/u4/ratings")).json()
    assert empty["average"] is None and empty["count"] == 0
    assert len(empty["buckets"]) == 10
    user = (await client.get("/api/v1/users/u1/ratings")).json()
    assert user["average"] == 4.5 and user["count"] == 1


async def test_user_films_and_stats(client):
    uid = await make_user("parsa")
    m1, m2 = await make_movie("m1"), await make_movie("m2")
    headers = await login(client, "parsa")
    await add_shelf(uid, m2, "watchlist")
    await fetch('INSERT INTO favorites ("user", movie, position) VALUES ({}, {}, 1)', uid, m2)
    await client.put("/api/v1/me/reviews/m1", json=LOG, headers=headers)
    blank = {**LOG, "text": "  ", "watchedOn": "2020-01-01"}
    await client.put("/api/v1/me/reviews/m2", json=blank, headers=headers)

    watched = (await client.get("/api/v1/users/parsa/films?shelf=watched")).json()
    assert [f["movie"]["slug"] for f in watched] == ["m1", "m2"]
    assert watched[0]["review"]["text"] == "عالی بود"
    favorites = (await client.get("/api/v1/users/parsa/films?shelf=favorites")).json()
    assert [f["movie"]["slug"] for f in favorites] == ["m2"]
    assert (await client.get("/api/v1/users/parsa/films?shelf=watchlist")).json() == []
    assert (await client.get("/api/v1/users/parsa/films?shelf=nope")).status_code == 422

    stats = (await client.get("/api/v1/users/parsa/stats")).json()
    this_year = 1 if datetime.now(UTC).year == 2026 else 0
    assert stats == {
        "films": 2,
        "thisYear": this_year,
        "reviews": 1,  # blank text doesn't count
        "lists": 0,
        "followers": 0,
        "following": 0,
    }
