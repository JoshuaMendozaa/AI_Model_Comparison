"""Leaderboard ranking. The first tests need no database; the last one runs the real query."""
import os
import uuid

import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import app
from app.services import influx

client = TestClient(app)


# ---------- building and ranking the leaderboard (no database) ----------

def test_ranks_by_average_not_by_latest_battle():
    averages = {"steady": 80.0, "lucky": 60.0}   # lucky scored 100 once, then 20
    counts = {"steady": 3, "lucky": 3}
    board = influx.build_leaderboard(averages, counts, "accuracy")
    assert [r["model_name"] for r in board] == ["steady", "lucky"]


def test_reports_how_many_battles_each_average_is_based_on():
    board = influx.build_leaderboard({"a": 75.0}, {"a": 4}, "accuracy")
    assert board[0]["battles"] == 4
    assert board[0]["provisional"] is False


def test_models_with_few_battles_rank_below_established_ones():
    averages = {"one_lucky_battle": 100.0, "established": 70.0}
    counts = {"one_lucky_battle": 1, "established": 5}
    board = influx.build_leaderboard(averages, counts, "accuracy")
    assert [r["model_name"] for r in board] == ["established", "one_lucky_battle"]
    assert board[1]["provisional"] is True


def test_latency_ranks_lowest_first():
    board = influx.build_leaderboard({"slow": 900.0, "fast": 300.0}, {"slow": 3, "fast": 3}, "provider_latency_ms")
    assert board[0]["model_name"] == "fast"


def test_tokens_per_second_ranks_highest_first():
    board = influx.build_leaderboard({"slow": 40.0, "fast": 200.0}, {"slow": 3, "fast": 3}, "tokens_per_second")
    assert board[0]["model_name"] == "fast"


# ---------- the endpoint rejects values it would paste into a query ----------

@pytest.fixture
def judges(monkeypatch):
    monkeypatch.setattr(config, "BATTLE_MODELS", ["judge-model"])


def test_rejects_unknown_category(judges):
    r = client.get("/benchmarks/leaderboard", params={"category": "nope", "judge": "judge-model"})
    assert r.status_code == 400


def test_rejects_unknown_metric(judges):
    r = client.get("/benchmarks/leaderboard", params={"category": "reasoning", "judge": "judge-model", "metric": "nope"})
    assert r.status_code == 400


def test_rejects_query_injection_in_judge(judges):
    evil = 'x") |> drop(columns: ["judge"]) |> filter(fn: (r) => true or r.judge == "x'
    r = client.get("/benchmarks/leaderboard", params={"category": "reasoning", "judge": evil})
    assert r.status_code == 400


# ---------- the real query, against a real InfluxDB ----------

def _influx_reachable() -> bool:
    try:
        return influx.client.ping()
    except Exception:
        return False


# Locally, skip if InfluxDB isn't running. In CI (where GitHub sets CI=true), never skip:
# a skipped test in CI is a silent hole.
@pytest.mark.skipif(not os.getenv("CI") and not _influx_reachable(), reason="InfluxDB not reachable")
def test_query_averages_every_battle_in_a_real_database():
    category = f"test-{uuid.uuid4().hex[:8]}"   # unique, so no real data mixes in
    for score in [80, 80, 80]:
        influx.write_benchmark("steady", "accuracy", score, category=category, judge="test-judge")
    for score in [100, 20]:
        influx.write_benchmark("lucky", "accuracy", score, category=category, judge="test-judge")

    board = influx.query_leaderboard(category, "test-judge", "accuracy")

    assert [r["model_name"] for r in board] == ["steady", "lucky"]
    assert board[0]["average"] == 80.0 and board[0]["battles"] == 3
    assert board[1]["average"] == 60.0 and board[1]["battles"] == 2