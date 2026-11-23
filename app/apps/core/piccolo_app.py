from pathlib import Path

from piccolo.conf.apps import AppConfig

from .tables import User

CURRENT_DIRECTORY = Path(__file__).parent

APP_CONFIG = AppConfig(
    app_name="core",
    migrations_folder_path=str(CURRENT_DIRECTORY / "piccolo_migrations"),
    table_classes=[User],
    migration_dependencies=[],
    commands=[],
)
