from pytest_django import Settings

from config import celery_app
from config.celery import ping


def test_a_job_handed_to_the_worker_runs() -> None:
    assert ping.delay().get() == "pong"


def test_the_worker_takes_its_jobs_from_redis(settings: Settings) -> None:
    assert celery_app.conf.broker_url == settings.REDIS_URL
