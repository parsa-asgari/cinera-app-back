from .factories import login, make_user


async def test_follow_unfollow_and_viewer_follows(client):
    await make_user("parsa")
    await make_user("neda")
    headers = await login(client, "parsa")

    # Anonymous: viewerFollows is false.
    assert (await client.get("/api/v1/users/neda")).json()["viewerFollows"] is False

    resp = await client.put("/api/v1/users/neda/follow", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == {"following": True, "followers": 1}
    # Idempotent.
    resp = await client.put("/api/v1/users/neda/follow", headers=headers)
    assert resp.json() == {"following": True, "followers": 1}

    neda = (await client.get("/api/v1/users/neda", headers=headers)).json()
    assert neda["viewerFollows"] is True
    parsa = (await client.get("/api/v1/users/parsa", headers=headers)).json()
    assert parsa["following"] == ["neda"] and parsa["viewerFollows"] is False

    followers = (await client.get("/api/v1/users/neda/followers", headers=headers)).json()
    assert [u["username"] for u in followers] == ["parsa"]
    following = (await client.get("/api/v1/users/parsa/following", headers=headers)).json()
    assert [(u["username"], u["viewerFollows"]) for u in following] == [("neda", True)]

    stats = (await client.get("/api/v1/users/neda/stats")).json()
    assert stats["followers"] == 1 and stats["following"] == 0

    resp = await client.delete("/api/v1/users/neda/follow", headers=headers)
    assert resp.json() == {"following": False, "followers": 0}
    resp = await client.delete("/api/v1/users/neda/follow", headers=headers)
    assert resp.json() == {"following": False, "followers": 0}


async def test_cannot_follow_self_or_unknown(client):
    await make_user("parsa")
    headers = await login(client, "parsa")
    resp = await client.put("/api/v1/users/parsa/follow", headers=headers)
    assert resp.status_code == 422
    assert resp.json() == {"error": "نمی‌توانید خودتان را دنبال کنید."}
    resp = await client.put("/api/v1/users/ghost/follow", headers=headers)
    assert resp.status_code == 404
    assert resp.json() == {"error": "کاربر پیدا نشد."}


async def test_users_sorted_by_followers(client):
    for name in ("a", "b", "c"):
        await make_user(name)
    for follower in ("a", "b"):
        await client.put("/api/v1/users/c/follow", headers=await login(client, follower))
    await client.put("/api/v1/users/b/follow", headers=await login(client, "a"))

    cards = (await client.get("/api/v1/users")).json()
    assert [c["user"]["username"] for c in cards] == ["c", "b", "a"]
    assert cards[0]["stats"]["followers"] == 2
    assert set(cards[0]) == {"user", "stats", "favorites"}
