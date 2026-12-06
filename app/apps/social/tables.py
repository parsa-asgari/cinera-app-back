from piccolo.columns import (
    Boolean,
    Date,
    DoublePrecision,
    ForeignKey,
    Integer,
    Text,
    Varchar,
)
from piccolo.columns.base import OnDelete
from piccolo.columns.defaults.date import DateNow
from piccolo.constraints import Check, Unique
from piccolo.table import Table

from app.apps.catalog.tables import Movie
from app.apps.core.tables import User


class Review(Table, tablename="reviews"):
    user = ForeignKey(User, null=False, on_delete=OnDelete.cascade, index=True)
    movie = ForeignKey(Movie, null=False, on_delete=OnDelete.cascade, index=True)
    rating = DoublePrecision(null=True, default=None)
    liked = Boolean(default=False)
    text = Text(default="")
    watched_on = Date(default=DateNow())
    created_at = Date(default=DateNow())
    rewatch = Boolean(default=False)
    spoilers = Boolean(default=False)
    like_count = Integer(default=0)

    reviews_user_movie_unique = Unique(["user", "movie"])
    reviews_rating_step = Check(
        "rating IS NULL OR (rating BETWEEN 0.5 AND 5 AND rating * 2 = floor(rating * 2))"
    )
    reviews_like_count_nonnegative = Check("like_count >= 0")


class ReviewLike(Table, tablename="review_likes"):
    user = ForeignKey(User, null=False, on_delete=OnDelete.cascade)
    review = ForeignKey(Review, null=False, on_delete=OnDelete.cascade, index=True)

    review_likes_unique = Unique(["user", "review"])


class UserFilm(Table, tablename="user_films"):
    user = ForeignKey(User, null=False, on_delete=OnDelete.cascade)
    movie = ForeignKey(Movie, null=False, on_delete=OnDelete.cascade, index=True)
    kind = Varchar(length=16)

    user_films_unique = Unique(["user", "movie", "kind"])
    user_films_kind = Check("kind IN ('watched', 'watchlist')")


class Favorite(Table, tablename="favorites"):
    user = ForeignKey(User, null=False, on_delete=OnDelete.cascade)
    movie = ForeignKey(Movie, null=False, on_delete=OnDelete.cascade)
    position = Integer()

    favorites_user_position_unique = Unique(["user", "position"])
    favorites_user_movie_unique = Unique(["user", "movie"])
    favorites_position_range = Check("position BETWEEN 1 AND 4")


class FilmList(Table, tablename="film_lists"):
    user = ForeignKey(User, null=False, on_delete=OnDelete.cascade)
    slug = Varchar(length=150)
    title = Varchar(length=120)
    description = Text(default="")
    ranked = Boolean(default=False)
    created_at = Date(default=DateNow())
    updated_at = Date(default=DateNow())
    like_count = Integer(default=0)

    film_lists_user_slug_unique = Unique(["user", "slug"])
    film_lists_like_count_nonnegative = Check("like_count >= 0")


class ListEntry(Table, tablename="list_entries"):
    list = ForeignKey(FilmList, null=False, on_delete=OnDelete.cascade)
    movie = ForeignKey(Movie, null=False, on_delete=OnDelete.cascade, index=True)
    position = Integer()
    note = Text(null=True, default=None)

    list_entries_list_movie_unique = Unique(["list", "movie"])
    list_entries_list_position_unique = Unique(["list", "position"])


class ListLike(Table, tablename="list_likes"):
    user = ForeignKey(User, null=False, on_delete=OnDelete.cascade)
    list = ForeignKey(FilmList, null=False, on_delete=OnDelete.cascade, index=True)

    list_likes_unique = Unique(["user", "list"])
