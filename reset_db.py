"""
Drop all tables and recreate schema from SQLAlchemy models (destructive).
Then seed `niveles` with default entries.
Run with the project's Python executable.
"""
from database import engine, SessionLocal
from levels import LEVELS
from migrate import upgrade_database
import models
from sqlalchemy import text
from datetime import datetime
import logging_config

logger = logging_config.get_logger(__name__)

logger.info('Dropping all tables...')
models.Base.metadata.drop_all(bind=engine)
with engine.begin() as connection:
    connection.execute(text('DROP TABLE IF EXISTS alembic_version'))
logger.info('Creating all tables from models...')
upgrade_database(engine)

logger.info('Seeding niveles...')
s = SessionLocal()
try:
    # Clear any existing rows (should be empty after drop)
    s.query(models.Nivel).delete()
    # Insert default levels
    niveles = [models.Nivel(nivel=n, titulo=titulo, puntos_requeridos=xp) for n, titulo, xp in LEVELS]
    s.add_all(niveles)
    s.commit()
    logger.info('Seeded niveles successfully.')
finally:
    s.close()

logger.info('DB reset complete.')
