def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_health_error_when_db_down(client, store):
    store.healthy = False
    r = client.get("/health")
    assert r.status_code == 503 and r.json()["status"] == "error"


def test_api_prefix_alias(client):
    assert client.get("/api/health").json() == {"status": "ok"}
