"""How the app behaves once deployed: one server for the API, the page, and the WebSocket."""
from fastapi.testclient import TestClient

from app import database
from app.main import app

client = TestClient(app)


def test_root_serves_the_frontend():
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_api_routes_are_not_swallowed_by_the_frontend():
    assert client.get("/health").json()["status"] == "online"
    assert "prompts" in client.get("/battle/prompts/reasoning").json()


def test_websocket_answers_ping():
    with client.websocket_connect("/ws/leaderboard") as ws:
        ws.send_text("ping")
        assert ws.receive_json() == {"type": "pong"}


def test_platform_database_url_gets_the_async_driver(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db.internal:5432/railway")
    assert database._database_url() == "postgresql+asyncpg://u:p@db.internal:5432/railway"


def test_old_style_postgres_url_also_works(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@host:5432/db")
    assert database._database_url() == "postgresql+asyncpg://u:p@host:5432/db"
