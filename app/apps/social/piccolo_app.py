from pathlib import Path

from piccolo.conf.apps import AppConfig

from .tables import Favorite, FilmList, ListEntry, ListLike, Review, ReviewLike, UserFilm

CURRENT_DIRECTORY = Path(__file__).parent

APP_CONFIG = AppConfig(
    app_name="social",
    migrations_folder_path=str(CURRENT_DIRECTORY / "piccolo_migrations"),
    table_classes=[Review, ReviewLike, UserFilm, Favorite, FilmList, ListEntry, ListLike],
    migration_dependencies=["app.apps.core.piccolo_app", "app.apps.catalog.piccolo_app"],
    commands=[],
)
