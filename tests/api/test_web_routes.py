def test_root_is_dashboard(client):
    r = client.get("/")
    assert (
        r.status_code == 200
        and "Wiremit" in r.text
        and 'class="nav"' in r.text
        and "Recent transfers" in r.text
    )


def test_home_landing_page_remains_available(client):
    r = client.get("/home")
    assert r.status_code == 200 and "Create a transfer" in r.text


def test_dashboard_shows_real_counts(client):
    client.post(
        "/transfers", json={"customerId": 1, "recipientId": 1, "amount": "100.00"}
    )
    r = client.get("/dashboard")
    assert r.status_code == 200 and "Recent transfers" in r.text and "103.00" in r.text


def test_branded_swagger_and_redoc_routes(client):
    docs = client.get("/docs")
    assert docs.status_code == 200
    assert "WIREMIT" in docs.text and "Developer Portal" in docs.text
    assert "Back to Dashboard" in docs.text and 'href="/"' in docs.text
    assert "SwaggerUIBundle" in docs.text and "/openapi.json" in docs.text

    redoc = client.get("/redoc")
    assert redoc.status_code == 200 and "/openapi.json" in redoc.text
    assert "Wiremit | API Reference" in redoc.text


def test_transfer_list_filter_and_empty_state(client):
    assert "No transfers found" in client.get("/ui/transfers").text
    client.post(
        "/transfers", json={"customerId": 1, "recipientId": 1, "amount": "100.00"}
    )
    assert "Customer One" in client.get("/ui/transfers").text
    assert "No transfers found" in client.get("/ui/transfers?status=PAID").text


def test_create_form_renders(client):
    r = client.get("/ui/transfers/new")
    assert (
        r.status_code == 200
        and 'name="amount"' in r.text
        and "Recipient One" in r.text
        and 'name="idempotency_key"' in r.text
    )


def test_form_post_creates_and_redirects_then_detail(client):
    r = client.post(
        "/ui/transfers",
        data={
            "customer_id": "1",
            "recipient_id": "1",
            "amount": "100.00",
            "idempotency_key": "k1",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303 and r.headers["location"].startswith("/ui/transfers/1")
    page = client.get(r.headers["location"])
    assert (
        "Transfer #1" in page.text
        and "103.00" in page.text
        and "Transfer created" in page.text
        and "Cancel transfer" in page.text
    )


def test_double_submit_with_same_key_creates_one_transfer(client):
    data = {
        "customer_id": "1",
        "recipient_id": "1",
        "amount": "100.00",
        "idempotency_key": "same",
    }
    a = client.post("/ui/transfers", data=data, follow_redirects=False)
    b = client.post("/ui/transfers", data=data, follow_redirects=False)
    assert a.headers["location"].split("?")[0] == b.headers["location"].split("?")[0]
    assert len(client.get("/customers/1/transfers").json()) == 1


def test_invalid_form_rerenders_with_error_and_keeps_input(client):
    r = client.post(
        "/ui/transfers", data={"customer_id": "1", "recipient_id": "1", "amount": "5"}
    )
    assert (
        r.status_code == 400 and "between USD 10.00" in r.text and 'value="5"' in r.text
    )
    r = client.post(
        "/ui/transfers", data={"customer_id": "", "recipient_id": "", "amount": "50"}
    )
    assert r.status_code == 400 and "choose a customer" in r.text


def test_script_in_input_is_escaped(client):
    r = client.post(
        "/ui/transfers",
        data={
            "customer_id": "1",
            "recipient_id": "1",
            "amount": '"><script>alert(1)</script>',
        },
    )
    assert "<script>alert(1)</script>" not in r.text


def test_cancel_from_ui_and_second_cancel_feedback(client):
    client.post(
        "/ui/transfers", data={"customer_id": "1", "recipient_id": "1", "amount": "100"}
    )
    r = client.post("/ui/transfers/1/cancel", follow_redirects=True)
    assert (
        "Transfer cancelled" in r.text
        and "CANCELLED" in r.text
        and "Cancel transfer" not in r.text
    )
    r = client.post("/ui/transfers/1/cancel", follow_redirects=True)
    assert "Only PENDING transfers can be cancelled" in r.text


def test_customer_page(client):
    client.post(
        "/transfers", json={"customerId": 1, "recipientId": 1, "amount": "100.00"}
    )
    r = client.get("/ui/customers/1")
    assert (
        r.status_code == 200
        and "Customer One" in r.text
        and "Transfer history" in r.text
    )


def test_html_404_pages_and_json_404_for_api(client):
    r = client.get("/ui/transfers/999")
    assert r.status_code == 404 and "<html" in r.text and "Traceback" not in r.text
    assert "<html" in client.get("/ui/customers/999").text
    assert (
        client.get("/no-such-page", headers={"accept": "text/html"}).status_code == 404
    )
    assert client.get("/transfers/999").json() == {"detail": "Transfer not found."}


def test_500_page_hides_internals(store):
    from fastapi.testclient import TestClient

    from app.main import create_app

    def boom():
        raise RuntimeError("secret internal detail")

    app = create_app(boom)
    c = TestClient(app, raise_server_exceptions=False)
    r = c.get("/dashboard")
    assert (
        r.status_code == 500
        and "secret internal detail" not in r.text
        and "Something went wrong" in r.text
    )
    j = c.get("/transfers/1")
    assert j.status_code == 500 and j.json() == {"detail": "Internal server error."}


def test_static_assets_served(client):
    assert client.get("/static/css/main.css").status_code == 200
    assert client.get("/static/js/api.js").status_code == 200
