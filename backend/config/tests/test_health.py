import pytest
from django.db import OperationalError
from django.test import Client
from redis import Redis
from redis.exceptions import ConnectionError as RedisConnectionError

from config import health

pytestmark = pytest.mark.django_db


class _RedisThatIsDown:
    def ping(self) -> bool:
        raise RedisConnectionError


class _DatabaseThatIsDown:
    def cursor(self) -> None:
        raise OperationalError


def test_reports_healthy_when_the_database_and_redis_answer(client: Client) -> None:
    response = client.get("/healthz/")

    assert response.status_code == 200
    assert response.json() == {"database": True, "redis": True}


def test_reports_which_one_is_down_when_redis_does_not_answer(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Redis, "from_url", lambda *_args, **_kwargs: _RedisThatIsDown())

    response = client.get("/healthz/")

    assert response.status_code == 503
    assert response.json() == {"database": True, "redis": False}


def test_reports_which_one_is_down_when_the_database_does_not_answer(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(health, "connection", _DatabaseThatIsDown())

    response = client.get("/healthz/")

    assert response.status_code == 503
    assert response.json() == {"database": False, "redis": True}
