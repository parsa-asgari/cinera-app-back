from .factories import login, make_user


async def test_unknown_route_uses_error_shape(client):
    resp = await client.get("/api/v1/nope")
    assert resp.status_code == 404
    assert resp.json() == {"error": "پیدا نشد."}


async def test_not_found_resource_has_farsi_message(client):
    resp = await client.get("/api/v1/users/ghost")
    assert resp.status_code == 404
    assert resp.json() == {"error": "کاربر پیدا نشد."}
    resp = await client.get("/api/v1/movies/ghost")
    assert resp.json() == {"error": "فیلم پیدا نشد."}


async def test_validation_errors_use_error_shape(client):
    for url in ("/api/v1/movies?limit=101", "/api/v1/movies?offset=-1", "/api/v1/movies?sort=x"):
        resp = await client.get(url)
        assert resp.status_code == 422
        assert resp.json() == {"error": "اطلاعات ارسالی نامعتبر است."}

    resp = await client.post("/api/v1/auth/login", json={"email": "x"})
    assert resp.status_code == 422
    assert set(resp.json()) == {"error"}


async def test_writes_require_auth(client):
    await make_user("parsa")
    for method, url in [
        ("PUT", "/api/v1/users/parsa/follow"),
        ("PUT", "/api/v1/reviews/1/like"),
        ("DELETE", "/api/v1/me/reviews/x"),
        ("POST", "/api/v1/auth/logout"),
    ]:
        resp = await client.request(method, url)
        assert resp.status_code == 401
        assert resp.json() == {"error": "ابتدا وارد شوید."}
        assert resp.headers["www-authenticate"] == "Bearer"


async def test_method_not_allowed_shape(client):
    await make_user("parsa")
    headers = await login(client, "parsa")
    resp = await client.patch("/api/v1/lists", headers=headers)
    assert resp.status_code == 405
    assert set(resp.json()) == {"error"}
