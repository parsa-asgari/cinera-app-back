from app.db import fetch, fetchval

from .factories import login, make_article, make_list, make_movie, make_review, make_user


async def _check_idempotent(client, url, headers, start):
    assert (await client.put(url, headers=headers)).json() == {"liked": True, "likes": start + 1}
    assert (await client.put(url, headers=headers)).json() == {"liked": True, "likes": start + 1}
    assert (await client.delete(url, headers=headers)).json() == {"liked": False, "likes": start}
    assert (await client.delete(url, headers=headers)).json() == {"liked": False, "likes": start}


async def test_review_like_idempotent_and_counter(client):
    author = await make_user("sara")
    await make_user("parsa")
    review_id = await make_review(author, await make_movie("m"), likes=48)
    headers = await login(client, "parsa")
    await _check_idempotent(client, f"/api/v1/reviews/{review_id}/like", headers, 48)

    await client.put(f"/api/v1/reviews/{review_id}/like", headers=headers)
    assert await fetchval("SELECT like_count FROM reviews") == 49
    assert len(await fetch("SELECT id FROM review_likes")) == 1
    assert (await client.put("/api/v1/reviews/999/like", headers=headers)).status_code == 404


async def test_list_and_article_likes(client):
    author = await make_user("sara")
    await make_user("parsa")
    mid = await make_movie("m")
    list_id = await make_list(author, [mid], likes=120)
    await make_article(author, "post", likes=7)
    headers = await login(client, "parsa")
    await _check_idempotent(client, f"/api/v1/lists/{list_id}/like", headers, 120)
    await _check_idempotent(client, "/api/v1/articles/post/like", headers, 7)
    assert (await client.put("/api/v1/articles/ghost/like", headers=headers)).status_code == 404
    assert (await client.put("/api/v1/lists/999/like", headers=headers)).status_code == 404


async def test_viewer_liked_flags(client):
    author = await make_user("sara")
    await make_user("parsa")
    mid = await make_movie("m")
    review_id = await make_review(author, mid, text="متن")
    list_id = await make_list(author, [mid], slug="best")
    await make_article(author, "post", movie_ids=(mid,))
    headers = await login(client, "parsa")

    await client.put(f"/api/v1/reviews/{review_id}/like", headers=headers)
    await client.put(f"/api/v1/lists/{list_id}/like", headers=headers)
    await client.put("/api/v1/articles/post/like", headers=headers)

    for url, signed_in in [
        ("/api/v1/movies/m/reviews", True),
        ("/api/v1/users/sara/lists", True),
        ("/api/v1/movies/m/articles", True),
    ]:
        assert (await client.get(url, headers=headers)).json()[0]["viewerLiked"] is signed_in
        assert (await client.get(url)).json()[0]["viewerLiked"] is False
    assert (await client.get("/api/v1/users/sara/lists/best", headers=headers)).json()[
        "viewerLiked"
    ]
    assert (await client.get("/api/v1/articles/post", headers=headers)).json()["viewerLiked"]
    # The author's own view: not liked.
    sara = await login(client, "sara")
    assert (await client.get("/api/v1/articles/post", headers=sara)).json()["viewerLiked"] is False
