import os
import uuid

import psycopg
import pytest
from psycopg import sql


@pytest.fixture
def conn():
    """A connection to an empty temporary schema, which is dropped after the test."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        if os.environ.get("CI"):
            pytest.fail("TEST_DATABASE_URL must be set in CI")
        pytest.skip("set TEST_DATABASE_URL to run the PostgreSQL tests")
    schema = sql.Identifier(f"test_{uuid.uuid4().hex}")
    with psycopg.connect(url, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        connection.execute(sql.SQL("SET search_path TO {}").format(schema))
        yield connection
        connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))
