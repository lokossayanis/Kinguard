"""Reuse the API client fixture (memory, and Postgres when a test database is set)."""

from tests.api.conftest import client  # noqa: F401
