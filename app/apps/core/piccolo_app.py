from pathlib import Path

from piccolo.conf.apps import AppConfig

from .tables import ImageAsset, User

CURRENT_DIRECTORY = Path(__file__).parent

APP_CONFIG = AppConfig(
    app_name="core",
    migrations_folder_path=str(CURRENT_DIRECTORY / "piccolo_migrations"),
    table_classes=[User, ImageAsset],
    migration_dependencies=[],
    commands=[],
)
