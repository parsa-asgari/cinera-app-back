from datetime import date

from app.apps.accounts.schemas import UserOut, UserProfileOut, UserStats
from app.apps.catalog.schemas import MovieOut
from app.schemas import CamelModel


class ReviewOut(CamelModel):
    """`Review` in lib/types.ts, plus `viewerLiked`."""

    id: str
    username: str
    movie_slug: str
    rating: float | None
    liked: bool
    text: str
    watched_on: date
    created_at: date
    rewatch: bool
    spoilers: bool
    likes: int
    viewer_liked: bool


class ReviewWithContext(ReviewOut):
    user: UserOut
    movie: MovieOut


class ReviewKey(CamelModel):
    username: str
    movie_slug: str


class LogFilmInput(CamelModel):
    """`LogFilmInput` in lib/types.ts. `movieSlug` is optional here: the URL names the film."""

    movie_slug: str | None = None
    rating: float | None = None
    liked: bool = False
    text: str = ""
    watched_on: date
    rewatch: bool = False
    spoilers: bool = False


class LikeOut(CamelModel):
    liked: bool
    likes: int


class UserFilmOut(CamelModel):
    """`UserFilm` in lib/data/users.ts: a film on a shelf with the user's own review."""

    movie: MovieOut
    review: ReviewOut | None


class UserCard(CamelModel):
    user: UserProfileOut
    stats: UserStats
    favorites: list[UserFilmOut]


class ListEntryOut(CamelModel):
    movie: MovieOut
    note: str | None


class FilmListWithContext(CamelModel):
    """`FilmListWithContext` in lib/types.ts, plus `viewerLiked`."""

    id: str
    slug: str
    username: str
    title: str
    description: str
    ranked: bool
    created_at: date
    updated_at: date
    likes: int
    user: UserOut
    entries: list[ListEntryOut]
    viewer_liked: bool


class ListKey(CamelModel):
    username: str
    slug: str


class CreateListInput(CamelModel):
    title: str
    description: str = ""
    ranked: bool = False
    movie_slugs: list[str]


class CreateListOut(CamelModel):
    slug: str
