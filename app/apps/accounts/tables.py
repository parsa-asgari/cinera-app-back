from piccolo.columns import ForeignKey, Timestamptz, Varchar
from piccolo.columns.base import OnDelete
from piccolo.constraints import Check, Unique
from piccolo.table import Table

from app.apps.core.tables import User


class Session(Table, tablename="sessions"):
    user = ForeignKey(User, null=False, on_delete=OnDelete.cascade, index=True)
    # SHA-256 hex of the bearer token; the token itself is never stored.
    token_hash = Varchar(length=64, unique=True)
    created_at = Timestamptz()
    expires_at = Timestamptz()


class Follow(Table, tablename="follows"):
    follower = ForeignKey(User, null=False, on_delete=OnDelete.cascade, index=True)
    followee = ForeignKey(User, null=False, on_delete=OnDelete.cascade, index=True)
    created_at = Timestamptz()

    follows_unique = Unique(["follower", "followee"])
    follows_not_self = Check("follower <> followee")
