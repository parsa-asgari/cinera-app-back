from piccolo.columns import (
    JSONB,
    Array,
    DoublePrecision,
    Integer,
    Text,
    Timestamptz,
    Varchar,
)
from piccolo.table import Table


class Movie(Table, tablename="movies"):
    slug = Varchar(length=120, unique=True)
    title = Varchar(length=255)
    farsi_title = Varchar(length=255)
    year = Integer(index=True)
    runtime = Varchar(length=32)
    rating = Varchar(length=16)
    genres = Array(base_column=Varchar(length=64))
    tagline = Text(default="")
    synopsis = Text(default="")
    director = Varchar(length=255)
    cast = Array(base_column=Varchar(length=255))
    banner = Varchar(length=255)
    poster = Varchar(length=255)
    score = DoublePrecision()
    tmdb_id = Integer(null=True, default=None, unique=True)
    downloads = JSONB(default=[])
    documentaries = JSONB(default=[])
    soundtrack_composer = Varchar(length=255, default="")
    soundtrack_tracks = JSONB(default=[])
    edit_version = Integer(default=0)


class MovieEdit(Table, tablename="movie_edits"):
    movie_slug = Varchar(length=120, index=True)
    actor_id = Integer()
    actor_username = Varchar(length=50)
    changes = JSONB()
    created_at = Timestamptz()
