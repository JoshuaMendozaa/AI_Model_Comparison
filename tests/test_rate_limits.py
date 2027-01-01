"""Spending limits on /battle/start. Uses a tiny in-memory stand-in for Redis."""
import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import app
from app.routers import battle
from app.services import redis_service

client = TestClient(app)

VALID_BATTLE = {"category": "reasoning", "models": ["a", "b"], "judge": "c"}


class FakeRedis:
    """Just enough of Redis for the counter: SET with NX/EX, and INCR."""
    def __init__(self):
        self.store = {}

    async def set(self, key, value, ex=None, nx=False):
        if nx and key in self.store:
            return None
        self.store[key] = value
        return True

    async def incr(self, key):
        self.store[key] = int(self.store.get(key, 0)) + 1
        return self.store[key]


class BrokenRedis:
    async def set(self, *args, **kwargs):
        raise ConnectionError("redis is down")


@pytest.fixture
def fake_redis(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(redis_service, "redis_client", fake)
    monkeypatch.setattr(config, "BATTLE_MODELS", ["a", "b", "c", "d", "e", "f"])
    return fake


# ---------- the counter ----------

async def test_counter_allows_up_to_the_limit_then_blocks(fake_redis):
    results = [await redis_service.over_limit("k", 2, 60) for _ in range(3)]
    assert results == [False, False, True]


# ---------- the endpoint ----------

def test_visitor_over_their_hourly_limit_gets_429(fake_redis, monkeypatch):
    monkeypatch.setattr(config, "BATTLES_PER_IP_PER_HOUR", 0)
    response = client.post("/battle/start", json=VALID_BATTLE)
    assert response.status_code == 429


def test_blocked_visitors_do_not_use_up_the_daily_budget(fake_redis, monkeypatch):
    monkeypatch.setattr(config, "BATTLES_PER_IP_PER_HOUR", 0)
    for _ in range(3):
        client.post("/battle/start", json=VALID_BATTLE)
    assert "ratelimit:global" not in fake_redis.store


def test_daily_limit_applies_to_everyone(fake_redis, monkeypatch):
    monkeypatch.setattr(config, "BATTLES_PER_DAY", 0)
    response = client.post("/battle/start", json=VALID_BATTLE)
    assert response.status_code == 429
    assert "daily" in response.json()["detail"]


def test_battles_pause_when_the_limiter_is_down(monkeypatch):
    monkeypatch.setattr(redis_service, "redis_client", BrokenRedis())
    monkeypatch.setattr(config, "BATTLE_MODELS", ["a", "b", "c"])
    response = client.post("/battle/start", json=VALID_BATTLE)
    assert response.status_code == 503


def test_too_many_fighters_rejected_before_counting(fake_redis):
    battle_with_5 = {"category": "reasoning", "models": ["a", "b", "c", "d", "e"], "judge": "f"}
    response = client.post("/battle/start", json=battle_with_5)
    assert response.status_code == 400
    assert fake_redis.store == {}   # a rejected request costs nothing


# ---------- helpers ----------

class FakeHTTP:
    def __init__(self, headers, host="10.0.0.1"):
        self.headers = headers
        self.client = type("Client", (), {"host": host})()


def test_client_ip_uses_the_forwarded_header_behind_a_proxy():
    assert battle.client_ip(FakeHTTP({"x-forwarded-for": "203.0.113.7, 10.0.0.1"})) == "203.0.113.7"


def test_client_ip_falls_back_to_the_direct_connection():
    assert battle.client_ip(FakeHTTP({})) == "10.0.0.1"


def test_provider_details_are_not_shown_to_visitors():
    raw = 'HTTP 404: {"error":{"message":"unavailable"},"user_id":"user_abc123"}'
    shown = battle.public_error(raw)
    assert "user_abc123" not in shown
    assert "404" in shown
