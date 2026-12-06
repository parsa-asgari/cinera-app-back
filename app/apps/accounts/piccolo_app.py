from pathlib import Path

from piccolo.conf.apps import AppConfig

from .tables import Follow, Session

CURRENT_DIRECTORY = Path(__file__).parent

APP_CONFIG = AppConfig(
    app_name="accounts",
    migrations_folder_path=str(CURRENT_DIRECTORY / "piccolo_migrations"),
    table_classes=[Session, Follow],
    migration_dependencies=["app.apps.core.piccolo_app"],
    commands=[],
)
