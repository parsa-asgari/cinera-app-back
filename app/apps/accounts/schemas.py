from datetime import date, datetime

from app.schemas import CamelModel


class UserOut(CamelModel):
    """`User` in lib/types.ts."""

    username: str
    display_name: str
    avatar: str | None
    bio: str
    location: str
    joined_at: date
    favorites: list[str]
    watched: list[str]
    watchlist: list[str]
    following: list[str]


class UserProfileOut(UserOut):
    """A profile as seen by the viewer. `viewerFollows` is false when anonymous."""

    viewer_follows: bool


class SessionProfile(UserOut):
    is_staff: bool


class UserStats(CamelModel):
    films: int
    this_year: int
    reviews: int
    lists: int
    followers: int
    following: int


class LoginIn(CamelModel):
    email: str
    password: str


class SessionUser(CamelModel):
    username: str
    display_name: str
    avatar: str | None


class LoginOut(CamelModel):
    token: str
    expires_at: datetime
    user: SessionUser


class FollowOut(CamelModel):
    following: bool
    followers: int
