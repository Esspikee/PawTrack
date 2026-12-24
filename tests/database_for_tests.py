"""The empty database each test starts with.

SQLite by default. With TEST_DATABASE_URL the same tests run on PostgreSQL, the
database real players use. That database is wiped, so its name must contain "test".
"""
import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough")


def test_engine(sqlite_file=None):
    url = os.getenv("TEST_DATABASE_URL")
    if url:
        if "test" not in (make_url(url).database or ""):
            raise RuntimeError("TEST_DATABASE_URL must point to a database with 'test' in its name: it is wiped.")
        engine = create_engine(url)
        with engine.begin() as connection:
            connection.execute(text("DROP SCHEMA public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
        return engine
    if sqlite_file:
        return create_engine(f"sqlite:///{sqlite_file}", connect_args={"check_same_thread": False, "timeout": 20})
    return create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


test_engine.__test__ = False
