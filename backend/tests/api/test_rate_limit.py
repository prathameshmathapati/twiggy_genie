from app.core.config import get_settings


def test_token_endpoint_is_limited(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "auth_rate_limit_per_minute", 3)
    body = {"diet": "veg", "city": "Pune"}
    codes = [client.post("/api/eval/token", json=body).status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]
