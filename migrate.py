"""Database updates (Alembic).

The app brings its database up to date when it starts, so players' data survives
every new version. After changing models.py, write the matching update with:

    python migrate.py new "add something"     then read the file it creates
    python migrate.py                          to apply it now
"""
from pathlib import Path
import sys

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import Engine

ROOT = Path(__file__).resolve().parent
LOCK_ID = 7_214_001  # Any fixed number: it makes servers that start together take turns.


def alembic_config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(ROOT / "migrations").replace("%", "%%"))
    return config


def upgrade_database(engine: Engine) -> None:
    config = alembic_config()
    with engine.begin() as connection:
        if connection.dialect.name == "postgresql":
            connection.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": LOCK_ID})
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


if __name__ == "__main__":
    from database import engine as app_engine

    if sys.argv[1:2] == ["new"] and len(sys.argv) == 3:
        upgrade_database(app_engine)
        command.revision(alembic_config(), message=sys.argv[2], autogenerate=True)
    elif len(sys.argv) == 1:
        upgrade_database(app_engine)
        print("The database is up to date.")
    else:
        raise SystemExit(__doc__)
