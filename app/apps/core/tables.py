from piccolo.columns import Boolean, Timestamptz, Varchar
from piccolo.table import Table


class User(Table, tablename="users"):
    email = Varchar(length=255, unique=True, index=True)
    username = Varchar(length=50, unique=True)
    is_active = Boolean(default=True)
    created_at = Timestamptz()
