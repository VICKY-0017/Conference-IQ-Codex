import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

# keep importing app.main from touching a real db file during tests
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SEED_ON_STARTUP", "false")

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


def _settings(url: str, seed: bool) -> Settings:
    return Settings(database_url=url, seed_on_startup=seed, log_level="WARNING",
                    scheduler_time_limit_s=5, scheduler_node_limit=100_000)


@pytest.fixture
def empty_client():
    app = create_app(_settings("sqlite://", seed=False))
    with TestClient(app) as c:
        yield c


@pytest.fixture
def client():
    """Client backed by an in-memory DB seeded with the primary dataset."""
    app = create_app(_settings("sqlite://", seed=True))
    with TestClient(app) as c:
        yield c


@pytest.fixture
def file_db_url(tmp_path):
    return f"sqlite:///{(tmp_path / 'test.db').as_posix()}"


@pytest.fixture
def make_client():
    def _make(url: str, seed: bool = True):
        return TestClient(create_app(_settings(url, seed)))

    return _make
