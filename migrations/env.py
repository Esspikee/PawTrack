"""Alembic setup. The app runs this at startup; see migrate.py for the commands."""
from alembic import context

from database import Base, engine
import models  # noqa: F401  (registers the tables)


def run(connection):
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=connection.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


shared = context.config.attributes.get("connection")
if shared is not None:
    run(shared)
else:
    with engine.begin() as own_connection:
        run(own_connection)
