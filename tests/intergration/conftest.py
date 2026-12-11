import os
from pathlib import Path

import psycopg
from psycopg import sql
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parents[2]
URL = os.getenv("TEST_DATABASE_URL")

pytestmark = pytest.mark.postgres


def _psycopg_dsn(url: str) -> str:
    return url.replace("postgresql+psycopg://", "postgresql://")


def _load_sql(filename: str) -> sql.Composed:
    raw_sql = (ROOT / "database" / filename).read_text(encoding="utf-8")
    return sql.Composed([raw_sql])


@pytest.fixture(scope="session")
def engine():
    if not URL:
        pytest.skip(
            "TEST_DATABASE_URL not set (PostgreSQL integration tests run in CI / docker compose)"
        )
    return create_engine(URL)


@pytest.fixture()
def db(engine):
    """Fresh schema from the delivered database/schema.sql (the ORM never creates tables)."""
    assert URL is not None
    with psycopg.connect(_psycopg_dsn(URL), autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        conn.execute(_load_sql("schema.sql"))
    return engine

# @pytest.fixture()
# def db(engine):
#     """Fresh schema from the delivered database/schema.sql (the ORM never creates tables)."""
#     with engine.begin() as conn:
#         conn.exec_driver_sql("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
#         conn.exec_driver_sql((ROOT / "database" / "schema.sql").read_text(encoding="utf-8"))
#     return engine

@pytest.fixture()
def seeded(db):
    assert URL is not None
    with psycopg.connect(_psycopg_dsn(URL), autocommit=True) as conn:
        conn.execute(_load_sql("sample_data.sql"))
    return db


@pytest.fixture()
def session_factory(db):
    return sessionmaker(bind=db, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def raw(db):
    assert URL is not None
    with psycopg.connect(_psycopg_dsn(URL), autocommit=True) as conn:
        yield conn
