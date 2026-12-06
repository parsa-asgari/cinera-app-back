from app.db import fetch, fetchval
from app.seed import loader


def test_fixtures_are_consistent():
    data = loader.load_fixtures()
    assert loader.dangling_references(data) == []
    assert loader.invalid_values(data) == []


async def test_loader_loads_and_resets(client):
    data = loader.load_fixtures()
    for _ in range(2):  # running twice resets instead of duplicating
        counts = await loader.load(data, "pw")
    assert counts["movies"] == await fetchval("SELECT count(*) FROM movies")
    assert counts["users"] == await fetchval("SELECT count(*) FROM users")

    resp = await client.post(
        "/api/v1/auth/login", json={"email": "faramarz@philmera.test", "password": "pw"}
    )
    assert resp.status_code == 200
    faramarz = (await client.get("/api/v1/users/faramarz")).json()
    source = next(u for u in data["users"] if u["username"] == "faramarz")
    for key in ("favorites", "watched", "watchlist"):
        assert faramarz[key] == source[key]

    review = data["reviews"][0]
    got = (
        await client.get(f"/api/v1/users/{review['username']}/reviews/{review['movieSlug']}")
    ).json()
    assert got["likes"] == review["likes"] and got["createdAt"] == review["createdAt"]
    tmdb = await fetch("SELECT downloads, documentaries FROM movies WHERE tmdb_id IS NOT NULL")
    assert tmdb and all(len(loader.json.loads(r["downloads"])) == 3 for r in tmdb)


async def test_seed_refuses_production(monkeypatch, capsys):
    monkeypatch.setattr(loader.settings, "env", "production")
    assert await loader.main() == 2
    assert "production" in capsys.readouterr().err
