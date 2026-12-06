from piccolo.conf.apps import AppRegistry
from piccolo.engine.postgres import PostgresEngine

from app.config import settings

DB = PostgresEngine(
    config={
        "host": settings.db_host,
        "port": settings.db_port,
        "database": settings.db_name,
        "user": settings.db_user,
        "password": settings.db_password,
    }
)

APP_REGISTRY = AppRegistry(
    apps=[
        "app.apps.core.piccolo_app",
        "app.apps.accounts.piccolo_app",
        "app.apps.catalog.piccolo_app",
        "app.apps.social.piccolo_app",
        "app.apps.journal.piccolo_app",
    ]
)
