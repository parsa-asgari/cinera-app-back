from .factories import add_shelf, make_list, make_movie, make_review, make_user


async def _catalog():
    await make_movie(
        "godfather-1972", title="The Godfather", farsi_title="پدرخوانده", year=1972,
        genres=("Gangster", "Drama"), director="فرانسیس فورد کاپولا",
    )  # fmt: skip
    await make_movie(
        "the-matrix-1999", title="The Matrix", farsi_title="ماتریکس", year=1999,
        genres=("Action", "Sci-Fi"), director="Wachowski",
    )  # fmt: skip
    await make_movie(
        "a-separation-2011", title="A Separation", farsi_title="جدایی نادر از سیمین", year=2011,
        genres=("Drama",), director="اصغر فرهادی",
    )  # fmt: skip


def slugs(resp):
    assert resp.status_code == 200, resp.text
    return [item["movie"]["slug"] for item in resp.json()]


async def test_filters(client):
    await _catalog()
    assert slugs(await client.get("/api/v1/movies?genre=Drama&sort=oldest")) == [
        "godfather-1972",
        "a-separation-2011",
    ]
    assert slugs(await client.get("/api/v1/movies?decade=1990")) == ["the-matrix-1999"]
    assert slugs(await client.get("/api/v1/movies?q=MATRIX")) == ["the-matrix-1999"]
    assert slugs(await client.get("/api/v1/movies?q=پدرخوانده")) == ["godfather-1972"]
    assert slugs(await client.get("/api/v1/movies?q=wachowski")) == ["the-matrix-1999"]
    assert slugs(await client.get("/api/v1/movies?q=%25")) == []  # LIKE wildcards are literal
    assert slugs(await client.get("/api/v1/movies?genre=Drama&decade=2010")) == [
        "a-separation-2011"
    ]
    assert (await client.get("/api/v1/movies?decade=1995")).status_code == 422


async def test_sorts(client):
    await _catalog()
    assert slugs(await client.get("/api/v1/movies?sort=newest")) == [
        "a-separation-2011",
        "the-matrix-1999",
        "godfather-1972",
    ]
    assert slugs(await client.get("/api/v1/movies?sort=oldest"))[0] == "godfather-1972"
    # Persian collation: پ < ج < م
    assert slugs(await client.get("/api/v1/movies?sort=title")) == [
        "godfather-1972",
        "a-separation-2011",
        "the-matrix-1999",
    ]

    a, b = await make_user("a"), await make_user("b")
    matrix = 2
    await make_review(a, matrix, rating=5, liked=True, text="x")
    await make_review(b, 3, rating=3)
    await add_shelf(b, matrix, "watched")
    await make_list(a, [matrix])

    assert slugs(await client.get("/api/v1/movies?sort=rating")) == [
        "the-matrix-1999",
        "a-separation-2011",
        "godfather-1972",  # unrated last
    ]
    resp = await client.get("/api/v1/movies?sort=popular&limit=1")
    assert slugs(resp) == ["the-matrix-1999"]
    stats = resp.json()[0]["stats"]
    assert {k: stats[k] for k in ("watched", "likes", "reviews", "lists")} == {
        "watched": 1,
        "likes": 1,
        "reviews": 1,
        "lists": 1,
    }
    assert stats["ratings"]["average"] == 5
    assert slugs(await client.get("/api/v1/movies?sort=popular&limit=1&offset=1")) != [
        "the-matrix-1999"
    ]


async def test_movie_detail_genres_decades(client):
    await _catalog()
    movie = (await client.get("/api/v1/movies/godfather-1972")).json()
    assert movie["farsititle"] == "پدرخوانده"
    assert movie["soundtrack"] == {"composer": "", "tracks": []}
    assert movie["downloads"][0]["label"] == "4K"
    assert "tmdbId" not in movie and "farsiTitle" not in movie
    assert (await client.get("/api/v1/movies/genres")).json() == [
        "Action",
        "Drama",
        "Gangster",
        "Sci-Fi",
    ]
    assert (await client.get("/api/v1/movies/decades")).json() == [2010, 1990, 1970]
    stats = (await client.get("/api/v1/movies/godfather-1972/stats")).json()
    assert stats["watched"] == 0 and stats["ratings"]["count"] == 0


async def test_movie_picker_options_are_paginated(client):
    await _catalog()
    response = await client.get("/api/v1/movies/options?limit=1&offset=1")
    assert response.status_code == 200
    options = response.json()
    assert len(options) == 1
    option = options[0]
    assert set(option) == {"slug", "title", "farsititle", "year", "poster"}
    assert option["slug"] == "the-matrix-1999"
    assert option["farsititle"] == "ماتریکس"
