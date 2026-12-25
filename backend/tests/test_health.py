from fastapi.testclient import TestClient
from sqlalchemy import event

from app.db.base import engine
from app.main import create_app


def test_health_answers_a_monitor_without_waking_the_database():
    queries = []
    record = lambda *args: queries.append(args)
    client = TestClient(create_app())
    event.listen(engine, "before_cursor_execute", record)
    try:
        assert client.get("/api/health").json() == {"status": "ok"}
        assert client.head("/api/health").status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", record)
    assert queries == []
