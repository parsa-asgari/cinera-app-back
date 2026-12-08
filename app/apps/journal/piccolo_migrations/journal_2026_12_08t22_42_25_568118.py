from piccolo.apps.migrations.auto.migration_manager import MigrationManager
from piccolo.columns.column_types import Integer
from piccolo.columns.indexes import IndexMethod

ID = "2026-12-08T22:42:25:568118"
VERSION = "1.39.0"
DESCRIPTION = "Version article edits"


async def forwards():
    manager = MigrationManager(
        migration_id=ID, app_name="journal", description=DESCRIPTION
    )

    manager.add_column(
        table_class_name="Article",
        tablename="articles",
        column_name="edit_version",
        db_column_name="edit_version",
        column_class_name="Integer",
        column_class=Integer,
        params={
            "default": 0,
            "generated": None,
            "null": False,
            "primary_key": False,
            "unique": False,
            "index": False,
            "index_method": IndexMethod.btree,
            "choices": None,
            "db_column_name": None,
            "secret": False,
        },
        schema=None,
    )

    return manager
