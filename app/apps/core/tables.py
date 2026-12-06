from piccolo.columns import Boolean, Date, Text, Timestamptz, Varchar
from piccolo.columns.defaults.date import DateNow
from piccolo.table import Table


class User(Table, tablename="users"):
    email = Varchar(length=255, unique=True, index=True)
    username = Varchar(length=50, unique=True)
    display_name = Varchar(length=100)
    password_hash = Varchar(length=255, secret=True)
    avatar = Varchar(length=255, null=True, default=None)
    bio = Text(default="")
    location = Varchar(length=100, default="")
    joined_at = Date(default=DateNow())
    is_active = Boolean(default=True)
    created_at = Timestamptz()
