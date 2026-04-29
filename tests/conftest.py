from __future__ import annotations

import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


os.environ["DATABASE_URL"] = "sqlite:///./tests/test.db"
os.environ["REDIS_URL"] = "redis://localhost:6379/0"
os.environ["REDIS_QUEUE_NAME"] = "cronflow:test:jobs"
os.environ["S3_BUCKET"] = "cronflow-test-logs"

from api.database import get_db_session  # noqa: E402
from api.main import app  # noqa: E402
from api.models import Base  # noqa: E402


class FakeRedis:
    def __init__(self):
        self.queue = []

    def lpush(self, queue_name: str, message: str) -> None:
        self.queue.insert(0, (queue_name, message))

    def blpop(self, queue_name: str, timeout: int = 0):
        for index, item in enumerate(self.queue):
            if item[0] == queue_name:
                return self.queue.pop(index)
        return None

    def llen(self, queue_name: str) -> int:
        return sum(1 for item in self.queue if item[0] == queue_name)

    def ping(self) -> bool:
        return True


TEST_ENGINE = create_engine("sqlite:///./tests/test.db", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(bind=TEST_ENGINE, autoflush=False, autocommit=False, expire_on_commit=False)


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=TEST_ENGINE)
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield
    Base.metadata.drop_all(bind=TEST_ENGINE)


@pytest.fixture
def db_session():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def fake_redis(monkeypatch):
    client = FakeRedis()
    monkeypatch.setattr("api.routers.jobs.get_redis_client", lambda: client)
    monkeypatch.setattr("api.metrics.get_redis_client", lambda: client)
    monkeypatch.setattr("worker.main.get_redis_client", lambda: client)
    monkeypatch.setattr("scheduler.main.get_redis_client", lambda: client)
    return client


@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db_session] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
