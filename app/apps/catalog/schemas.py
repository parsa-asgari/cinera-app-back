from pydantic import Field

from app.schemas import CamelModel

STAR_VALUES = [0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5]


class DownloadQuality(CamelModel):
    label: str
    resolution: str
    size: str
    format: str


class Documentary(CamelModel):
    title: str
    runtime: str
    image: str


class Track(CamelModel):
    no: int
    title: str
    artist: str
    duration: str


class Soundtrack(CamelModel):
    composer: str
    tracks: list[Track]


class MovieOption(CamelModel):
    """Catalog fields needed by the list film picker."""

    slug: str
    title: str
    farsi_title: str = Field(alias="farsititle")
    year: int
    poster: str


class MovieOut(MovieOption):
    runtime: str
    rating: str
    genres: list[str]
    tagline: str
    synopsis: str
    director: str
    cast: list[str]
    banner: str
    score: float
    downloads: list[DownloadQuality]
    documentaries: list[Documentary]
    soundtrack: Soundtrack


class RatingBucket(CamelModel):
    value: float
    count: int


class RatingStats(CamelModel):
    average: float | None
    count: int
    buckets: list[RatingBucket]


class MovieStats(CamelModel):
    watched: int
    likes: int
    reviews: int
    lists: int
    ratings: RatingStats


class MovieWithStats(CamelModel):
    movie: MovieOut
    stats: MovieStats
