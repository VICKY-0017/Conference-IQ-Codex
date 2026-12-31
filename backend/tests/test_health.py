def test_health_returns_standard_envelope(empty_client):
    r = empty_client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["error"] is None
    assert body["data"]["status"] == "ok"


def test_unknown_route_uses_error_envelope(empty_client):
    r = empty_client.get("/api/v1/does-not-exist")
    assert r.status_code == 404
    body = r.json()
    assert body["success"] is False
    assert body["error"]["code"] == "NOT_FOUND"
