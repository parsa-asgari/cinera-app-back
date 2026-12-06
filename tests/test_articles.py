from datetime import date

import pytest
from pydantic import ValidationError

from app.apps.journal.schemas import ArticleBody

from .factories import make_article, make_movie, make_user


async def test_articles_listing_and_context(client):
    author = await make_user("arash")
    gf, matrix = await make_movie("godfather-1972"), await make_movie("the-matrix-1999")
    body = [
        {"type": "paragraph", "text": " ".join(["کلمه"] * 300)},
        {"type": "heading", "text": "تیتر"},
        {"type": "film", "movieSlug": "godfather-1972"},
        {"type": "image", "src": "/movies/x.jpg", "caption": "ignored words here"},
    ]
    await make_article(
        author, "old", category="feature", movie_ids=(gf,), published_at=date(2026, 1, 1),
        body=body, featured=True,
    )  # fmt: skip
    await make_article(author, "new", category="essay", published_at=date(2026, 3, 1))
    await make_article(
        author, "shares-film", category="craft", movie_ids=(gf, matrix),
        published_at=date(2026, 2, 1),
    )  # fmt: skip
    await make_article(author, "unrelated", category="craft", published_at=date(2025, 1, 1))

    listing = (await client.get("/api/v1/articles")).json()
    assert [a["slug"] for a in listing] == ["new", "shares-film", "old", "unrelated"]
    crafts = (await client.get("/api/v1/articles?category=craft")).json()
    assert [a["slug"] for a in crafts] == ["shares-film", "unrelated"]
    assert (await client.get("/api/v1/articles?category=news")).status_code == 422

    article = (await client.get("/api/v1/articles/old")).json()
    assert article["readingMinutes"] == 2  # 301 words / 200, rounded
    assert article["movieSlugs"] == ["godfather-1972"]
    assert article["movies"][0]["slug"] == "godfather-1972"
    assert article["author"] == "arash" and article["user"]["username"] == "arash"
    assert article["body"][2] == {"type": "film", "movieSlug": "godfather-1972"}
    assert article["publishedAt"] == "2026-01-01" and article["viewerLiked"] is False

    assert (await client.get("/api/v1/articles/featured")).json()["slug"] == "old"
    related = (await client.get("/api/v1/articles/old/related")).json()
    assert [a["slug"] for a in related] == ["shares-film"]
    related = (await client.get("/api/v1/articles/shares-film/related?limit=1")).json()
    assert [a["slug"] for a in related] == ["old"]

    by_movie = (await client.get("/api/v1/movies/the-matrix-1999/articles")).json()
    assert [a["slug"] for a in by_movie] == ["shares-film"]
    assert len((await client.get("/api/v1/users/arash/articles")).json()) == 4
    assert (await client.get("/api/v1/articles/slugs?limit=2")).json() == ["old", "new"]


async def test_featured_is_null_when_none(client):
    assert (await client.get("/api/v1/articles/featured")).json() is None
    assert (await client.get("/api/v1/articles/ghost")).json() == {"error": "مقاله پیدا نشد."}


def test_body_is_a_discriminated_union():
    ArticleBody.validate_python([{"type": "quote", "text": "x"}])
    with pytest.raises(ValidationError):
        ArticleBody.validate_python([{"type": "video", "src": "x"}])
    with pytest.raises(ValidationError):
        ArticleBody.validate_python([{"type": "image", "src": "x"}])
