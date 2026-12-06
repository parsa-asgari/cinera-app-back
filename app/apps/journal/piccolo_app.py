from pathlib import Path

from piccolo.conf.apps import AppConfig

from .tables import Article, ArticleLike, ArticleMovie

CURRENT_DIRECTORY = Path(__file__).parent

APP_CONFIG = AppConfig(
    app_name="journal",
    migrations_folder_path=str(CURRENT_DIRECTORY / "piccolo_migrations"),
    table_classes=[Article, ArticleMovie, ArticleLike],
    migration_dependencies=["app.apps.core.piccolo_app", "app.apps.catalog.piccolo_app"],
    commands=[],
)
