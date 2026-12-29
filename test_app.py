import os
from types import SimpleNamespace

import psycopg
import pytest
from fastapi.testclient import TestClient

import app

client = TestClient(app.app)


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    app.cache.clear()
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


@pytest.mark.parametrize(
    "cash,tvl,status",
    [
        (4, 100, "Critical"),
        (5, 100, "Watch"),
        (15, 100, "Normal"),
        (80, 79, "Watch"),
        (80, 80, "Watch"),
    ],
)
def test_thresholds(cash, tvl, status):
    market = dict(cash=cash, supply=100, history=[{"tvl": 100}] * 7 + [{"tvl": tvl}])
    assert app.assess({"market": market})["status"] == status


def test_snapshot():
    data = client.get("/api/report").json()
    assert data["source"] == "Rules"
    assert data["market"]["block"] == 26736210
    assert data["buffer"] == pytest.approx(13.98, abs=0.01)


def test_no_silent_fallback(monkeypatch):
    def offline():
        raise TimeoutError()

    monkeypatch.setattr(app, "read_market", offline)
    assert client.get("/api/report?live=true").status_code == 503


@pytest.mark.parametrize("online", [True, False])
def test_ai(monkeypatch, online):
    def generate(**kwargs):
        if not online:
            raise TimeoutError()
        return SimpleNamespace(output_text="Mock brief")

    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setattr(
        app,
        "OpenAI",
        lambda **kw: SimpleNamespace(responses=SimpleNamespace(create=generate)),
    )
    result = app.report()
    assert result["source"] == ("OpenAI" if online else "Rules · AI unavailable")
    assert result["status"] == "Watch"


@pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"), reason="requires disposable PostgreSQL"
)
def test_archive(monkeypatch):
    url = os.environ["TEST_DATABASE_URL"]
    monkeypatch.setenv("DATABASE_URL", url)
    report = app.report()
    app.archive(report)
    app.archive(report)
    with psycopg.connect(url) as db:
        assert db.execute(
            "SELECT count(*) FROM snapshots WHERE block=26736210"
        ).fetchone() == (1,)
