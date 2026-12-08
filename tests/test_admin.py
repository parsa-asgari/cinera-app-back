import asyncio
from base64 import b64decode

from app.db import fetch, load_json
from app.staff import set_staff

from .factories import login, make_article, make_list, make_movie, make_review, make_user

ADMIN = "/api/v1/admin"
MOVIES = f"{ADMIN}/movies"


async def test_staff_permissions_follow_account_role(client):
    await make_user("editor")
    await make_movie("film")
    auth = await login(client, "editor")
    for method, path, body in (
        ("GET", MOVIES, None),
        ("GET", f"{MOVIES}/film", None),
        ("PUT", f"{MOVIES}/film", {}),
        ("GET", f"{ADMIN}/counts", None),
        ("GET", f"{ADMIN}/users", None),
        ("GET", f"{ADMIN}/reviews", None),
        ("GET", f"{ADMIN}/reviews/1", None),
        ("GET", f"{ADMIN}/lists", None),
        ("GET", f"{ADMIN}/articles", None),
        ("POST", f"{ADMIN}/articles", {}),
        ("GET", f"{ADMIN}/articles/story", None),
        ("PUT", f"{ADMIN}/articles/story", {}),
        ("POST", f"{ADMIN}/images", None),
    ):
        assert (await client.request(method, path, json=body)).status_code == 401
        assert (await client.request(method, path, json=body, headers=auth)).status_code == 403

    await set_staff("editor", True)
    assert (await client.get(MOVIES, headers=auth)).status_code == 200
    await set_staff("editor", False)
    assert (await client.get(MOVIES, headers=auth)).status_code == 403
    assert (await client.get("/api/v1/auth/me", headers=auth)).status_code == 200


async def test_admin_catalog_search_and_paging(client):
    await make_user("editor")
    await set_staff("editor", True)
    auth = await login(client, "editor")
    await make_movie("first", title="The Sample", farsi_title="نمونهٔ اول", year=2001)
    await make_movie("second", title="Another sample", farsi_title="نمونهٔ دوم", year=2000)
    await make_movie("other", title="Other 100% film", year=1999)

    response = await client.get(MOVIES, headers=auth, params={"q": "نمونه", "limit": 1})
    assert response.status_code == 200
    assert response.json() == {
        "movies": [
            {"slug": "first", "title": "The Sample", "farsiTitle": "نمونهٔ اول", "year": 2001}
        ],
        "hasMore": True,
    }
    response = await client.get(
        MOVIES, headers=auth, params={"q": "SAMPLE", "limit": 1, "offset": 1}
    )
    assert response.json()["movies"][0]["slug"] == "second"
    assert not response.json()["hasMore"]
    response = await client.get(MOVIES, headers=auth, params={"q": "%"})
    assert [movie["slug"] for movie in response.json()["movies"]] == ["other"]


async def test_admin_update_validates_fields_and_audits_concurrent_save(client):
    actor_id = await make_user("editor")
    await set_staff("editor", True)
    auth = await login(client, "editor")
    await make_movie("film", title="Original", tmdb_id=101)
    path = f"{MOVIES}/film"
    movie = (await client.get(path, headers=auth)).json()
    assert movie.pop("slug") == "film"
    assert movie.pop("tmdbId") == 101
    assert movie["editVersion"] == 0

    for invalid in ({"slug": "new"}, {"tmdbId": 2}, {"year": -1}, {"poster": "//other.test/p"}):
        response = await client.put(path, headers=auth, json=movie | invalid)
        assert response.status_code == 422

    first, second = await asyncio.gather(
        client.put(path, headers=auth, json=movie | {"title": "One", "cast": ["بازیگر ۱"]}),
        client.put(path, headers=auth, json=movie | {"title": "Two", "cast": ["بازیگر ۲"]}),
    )
    assert sorted([first.status_code, second.status_code]) == [200, 409]
    saved = (first if first.status_code == 200 else second).json()
    assert saved["slug"] == "film"
    assert saved["tmdbId"] == 101
    assert saved["editVersion"] == 1
    public = (await client.get("/api/v1/movies/film")).json()
    assert public["title"] == saved["title"]
    assert public["cast"] == saved["cast"]
    assert public["downloads"][0]["label"] == "4K"

    audit, = await fetch("SELECT * FROM movie_edits")
    assert audit["movie_slug"] == "film"
    assert audit["actor_id"] == actor_id
    assert audit["actor_username"] == "editor"
    assert audit["created_at"] is not None
    assert load_json(audit["changes"]) == {
        "title": {"before": "Original", "after": saved["title"]},
        "cast": {"before": movie["cast"], "after": saved["cast"]},
    }
    saved.pop("slug")
    saved.pop("tmdbId")
    assert (await client.put(path, headers=auth, json=saved)).json()["editVersion"] == 1
    assert len(await fetch("SELECT id FROM movie_edits")) == 1
    assert (await client.get(f"{MOVIES}/missing", headers=auth)).status_code == 404


async def test_overview_counts_review_details_and_user_list_filter(client):
    editor = await make_user("editor")
    member = await make_user("member")
    await set_staff("editor", True)
    await fetch("UPDATE users SET is_active = false WHERE id = {}", member)
    first = await make_movie("first")
    second = await make_movie("second")
    written = await make_review(member, first, text="A written review", likes=2)
    rating_only = await make_review(editor, first)
    await make_list(member, [first, second], slug="my-films", likes=3)
    await make_article(editor, "story")
    auth = await login(client, "editor")

    counts = await client.get(f"{ADMIN}/counts", headers=auth)
    assert counts.json() == {"users": 2, "reviews": 1, "lists": 1, "movies": 2, "articles": 1}
    users = (await client.get(f"{ADMIN}/users?limit=1", headers=auth)).json()
    assert users["total"] == 2
    assert users["items"][0]["username"] == "member"
    assert not users["items"][0]["isActive"]

    reviews = (await client.get(f"{ADMIN}/reviews?username=member", headers=auth)).json()
    assert reviews["total"] == 1
    assert reviews["items"][0]["id"] == written
    detail = (await client.get(f"{ADMIN}/reviews/{written}", headers=auth)).json()
    assert detail["text"] == "A written review"
    assert detail["likeCount"] == 2
    assert (await client.get(f"{ADMIN}/reviews/{rating_only}", headers=auth)).status_code == 404

    empty = (await client.get(f"{ADMIN}/lists?username=editor", headers=auth)).json()
    assert empty == {"items": [], "total": 0}
    lists = (await client.get(f"{ADMIN}/lists?username=member", headers=auth)).json()
    assert lists["total"] == 1
    assert lists["items"][0]["filmCount"] == 2


async def test_image_upload_serving_and_attachment_to_movie_and_article(client):
    editor = await make_user("editor")
    await set_staff("editor", True)
    await make_movie("film")
    await make_article(editor, "story")
    auth = await login(client, "editor")

    png = b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jVw0AAAAASUVORK5CYII="
    )
    upload = f"{ADMIN}/images"
    assert (await client.post(upload, content=b"<svg/>", headers=auth)).status_code == 415
    oversized = await client.post(upload, content=bytes(5 * 1024 * 1024 + 1), headers=auth)
    assert oversized.status_code == 413
    image = await client.post(upload, content=png, headers=auth)
    assert image.status_code == 201
    src = image.json()["src"]
    assert (await client.post(upload, content=png, headers=auth)).json()["src"] == src
    assert len(await fetch("SELECT id FROM image_assets")) == 1
    public_image = await client.get(f"/api/v1{src}")
    assert public_image.content == png
    assert public_image.headers["content-type"] == "image/png"

    movie_path = f"{MOVIES}/film"
    movie = (await client.get(movie_path, headers=auth)).json()
    del movie["slug"], movie["tmdbId"]
    saved = await client.put(movie_path, json=movie | {"poster": src, "banner": ""}, headers=auth)
    assert saved.status_code == 200
    assert (await client.get("/api/v1/movies/film")).json()["poster"] == src

    path = f"{ADMIN}/articles/story"
    overview = (await client.get(f"{ADMIN}/articles", headers=auth)).json()
    assert overview["items"][0]["slug"] == "story"
    article = (await client.get(path, headers=auth)).json()
    del article["slug"], article["author"]
    body = [
        {"type": "paragraph", "text": "Revised text"},
        {"type": "image", "src": src, "caption": "Sample"},
        {"type": "film", "movieSlug": "film"},
    ]
    invalid = await client.put(path, json=article | {"movieSlugs": ["missing"]}, headers=auth)
    assert invalid.status_code == 422
    response = await client.put(path, json=article | {"body": body, "cover": src}, headers=auth)
    assert response.status_code == 200, response.text
    assert response.json()["movieSlugs"] == ["film"]
    assert response.json()["editVersion"] == 1
    public = (await client.get("/api/v1/articles/story")).json()
    assert public["body"] == body
    assert public["cover"] == src
    assert (await client.put(path, json=article, headers=auth)).status_code == 409

    removed = await client.put(
        path, json=article | {"editVersion": 1, "body": [], "cover": ""}, headers=auth
    )
    assert removed.status_code == 200
    assert removed.json()["cover"] == ""
    assert removed.json()["body"] == []
    assert removed.json()["movieSlugs"] == []
    assert (await client.get(f"/api/v1{src}")).status_code == 200


async def test_staff_can_publish_articles_with_their_own_byline(client):
    await make_user("editor")
    member = await make_user("member")
    await set_staff("editor", True)
    film = await make_movie("film")
    await make_article(member, "legacy", movie_ids=(film,))
    auth = await login(client, "editor")
    member_auth = await login(client, "member")
    path = f"{ADMIN}/articles"
    body = {
        "title": "Featured",
        "excerpt": "A new release",
        "category": "essay",
        "cover": "",
        "body": [
            {"type": "paragraph", "text": "Editorial content"},
            {"type": "film", "movieSlug": "film"},
        ],
        "movieSlugs": [],
        "featured": True,
    }

    assert (await client.post(path, json=body, headers=member_auth)).status_code == 403
    assert (await client.post(path, json=body | {"author": "member"}, headers=auth)).status_code == 422
    assert (await client.post(path, json=body | {"title": "  "}, headers=auth)).status_code == 422
    assert (await client.post(path, json=body | {"body": []}, headers=auth)).status_code == 422
    assert (
        await client.post(path, json=body | {"movieSlugs": ["missing"]}, headers=auth)
    ).status_code == 422
    assert (await client.get(path, headers=auth)).json()["total"] == 1

    first, second = await asyncio.gather(
        client.post(path, json=body, headers=auth),
        client.post(path, json=body, headers=auth),
    )
    assert first.status_code == second.status_code == 201
    published = [first.json(), second.json()]
    assert {item["slug"] for item in published} == {"featured-2", "featured-3"}
    for item in published:
        assert item["author"] == "editor"
        assert item["editVersion"] == 0
        assert item["movieSlugs"] == ["film"]
        public = (await client.get(f"/api/v1/articles/{item['slug']}")).json()
        assert public["body"] == body["body"]
        assert public["author"] == "editor"

    legacy = (await client.get("/api/v1/articles/legacy")).json()
    assert legacy["author"] == "member"
