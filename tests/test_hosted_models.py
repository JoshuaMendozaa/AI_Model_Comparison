"""Tests for the hosted-model layer. None of these call a real API: chat() is swapped for a fake."""
import json

from fastapi.testclient import TestClient

from app import config
from app.main import app
from app.services import judge
from app.services.llm_client import ChatResult
from app.services.providers import llm_provider

client = TestClient(app)


def fake_chat(text="", error="", latency_ms=1000, completion_tokens=0):
    """Build a stand-in for chat() that returns a fixed result and remembers how it was called."""
    async def _fake(model, prompt, temperature=0.7, max_tokens=512):
        _fake.max_tokens = max_tokens
        return ChatResult(text=text, latency_ms=latency_ms, prompt_tokens=10,
                          completion_tokens=completion_tokens, error=error)
    return _fake


def judge_reply(correctness, others=8, extra=None):
    scores = {"correctness": correctness, "reasoning": others, "completeness": others,
              "conciseness": others, "coherence": others, "summary": "ok", **(extra or {})}
    return json.dumps(scores)


# ---------- judge ----------

async def test_wrong_answer_is_capped(monkeypatch):
    monkeypatch.setattr(judge, "chat", fake_chat(text=judge_reply(correctness=0, others=10)))
    scores = await judge.judge_response("q", "a long enough answer", "j", "reasoning")
    assert scores["overall"] <= judge.WRONG_ANSWER_CAP   # uncapped, this would be 80


async def test_creative_answers_are_not_capped(monkeypatch):
    monkeypatch.setattr(judge, "chat", fake_chat(text=judge_reply(correctness=0, others=10)))
    scores = await judge.judge_response("q", "a long enough story", "j", "creative")
    assert scores["overall"] == 80.0


async def test_judge_accepts_scores_sent_as_strings(monkeypatch):
    reply = '{"correctness": "9", "reasoning": "9", "completeness": "9", "conciseness": "9", "coherence": "9"}'
    monkeypatch.setattr(judge, "chat", fake_chat(text=reply))
    scores = await judge.judge_response("q", "a long enough answer", "j", "reasoning")
    assert scores["overall"] == 90.0


async def test_judge_strips_think_tags_and_ignores_its_own_overall(monkeypatch):
    reply = "<think>hmm, {not json}</think>" + judge_reply(correctness=10, others=8, extra={"overall": 999})
    monkeypatch.setattr(judge, "chat", fake_chat(text=reply))
    scores = await judge.judge_response("q", "a long enough answer", "j", "reasoning")
    assert scores["overall"] == 84.0   # (10+8+8+8+8)/5 * 10, computed by us


async def test_failed_judge_returns_none_not_zero(monkeypatch):
    monkeypatch.setattr(judge, "chat", fake_chat(error="HTTP 429: rate limited upstream"))
    assert await judge.judge_response("q", "a long enough answer", "j", "reasoning") is None


# ---------- fighters ----------

async def test_empty_answer_counts_as_a_failure(monkeypatch):
    monkeypatch.setattr(llm_provider, "chat", fake_chat(text="", completion_tokens=512))
    result = await llm_provider.run_model("m", "q")
    assert result.error


async def test_fighters_get_room_to_reason(monkeypatch):
    fake = fake_chat(text="an answer", completion_tokens=50)
    monkeypatch.setattr(llm_provider, "chat", fake)
    await llm_provider.run_model("m", "q")
    assert fake.max_tokens >= 2048


async def test_tokens_per_second_uses_round_trip_time(monkeypatch):
    monkeypatch.setattr(llm_provider, "chat", fake_chat(text="hi", latency_ms=2000, completion_tokens=100))
    result = await llm_provider.run_model("m", "q")
    assert result.tokens_per_second == 50   # 100 tokens / 2.0 seconds


# ---------- battle API ----------

def test_rejects_models_not_on_allowlist(monkeypatch):
    monkeypatch.setattr(config, "BATTLE_MODELS", ["a", "b", "c"])
    response = client.post("/battle/start", json={
        "category": "reasoning", "models": ["a", "expensive-model"], "judge": "c"})
    assert response.status_code == 400
    assert "expensive-model" in response.json()["detail"]


def test_rejects_the_same_model_twice(monkeypatch):
    monkeypatch.setattr(config, "BATTLE_MODELS", ["a", "b", "c"])
    response = client.post("/battle/start", json={
        "category": "reasoning", "models": ["a", "a"], "judge": "c"})
    assert response.status_code == 400


def test_available_models_come_from_config(monkeypatch):
    monkeypatch.setattr(config, "BATTLE_MODELS", ["a", "b"])
    assert client.get("/battle/models/available").json() == {"models": ["a", "b"]}
