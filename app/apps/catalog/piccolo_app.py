from pathlib import Path

from piccolo.conf.apps import AppConfig

from .tables import Movie

CURRENT_DIRECTORY = Path(__file__).parent

APP_CONFIG = AppConfig(
    app_name="catalog",
    migrations_folder_path=str(CURRENT_DIRECTORY / "piccolo_migrations"),
    table_classes=[Movie],
    migration_dependencies=[],
    commands=[],
)
