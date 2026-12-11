"""Tests for security headers and CORS configuration."""


def test_x_content_type_options_on_success(client):
    r = client.get("/health")
    assert r.headers.get("X-Content-Type-Options") == "nosniff"


def test_x_frame_options_deny(client):
    r = client.get("/health")
    assert r.headers.get("X-Frame-Options") == "DENY"


def test_referrer_policy(client):
    r = client.get("/health")
    assert "strict-origin" in r.headers.get("Referrer-Policy", "")


def test_content_security_policy_present(client):
    r = client.get("/health")
    assert "Content-Security-Policy" in r.headers


def test_hsts_not_set_in_non_production(client):
    # The test client uses the default (development) settings.
    r = client.get("/health")
    assert "Strict-Transport-Security" not in r.headers


def test_security_headers_on_error_response(client):
    r = client.get("/transfers/9999")
    assert r.status_code == 404
    assert r.headers.get("X-Content-Type-Options") == "nosniff"


def test_cors_preflight_allowed_origin(client):
    r = client.options(
        "/transfers",
        headers={
            "Origin": "https://example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    # With allow_origins=["*"], the response allows the origin.
    assert r.status_code in (200, 204)
