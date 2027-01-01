"""Start-up, headers, error handling and settings."""

import json

from fastapi.testclient import TestClient

from app.ai.llm import get_language_model
from app.cli import OPENAPI
from app.core.config import get_settings
from app.main import app, create_app


def test_health_and_capabilities_describe_this_server(api, vision):
    assert api.get("/health") == {"status": "ok"}
    assert api.get("/capabilities") == {
        "language_model": {"available": False, "provider": None, "model": None, "online": False},
        "vision": {"available": True, "provider": "fake", "model": "fake-vision"},
        "photos": {"max_mb": 8, "max_per_upload": 10},
    }


def test_responses_carry_security_headers(client):
    headers = client.get("/api/health").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["cache-control"] == "no-store"


def test_only_the_configured_origin_may_call_the_api(client):
    ask = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    allowed = client.options("/api/devices", headers={"Origin": "http://localhost:5173", **ask})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    refused = client.options("/api/devices", headers={"Origin": "http://evil.test", **ask})
    assert "access-control-allow-origin" not in refused.headers


def test_unexpected_errors_do_not_leak_details(client):
    def broken():
        raise RuntimeError("password=hunter2 in a stack trace")

    app.dependency_overrides[get_language_model] = broken
    quiet = TestClient(app, raise_server_exceptions=False)
    response = quiet.get("/api/capabilities")
    assert response.status_code == 500
    assert response.json()["code"] == "server_error" and "hunter2" not in response.text


def test_a_foreign_host_name_is_refused(client):
    """Another website can point its own name at this computer. It must not get to the data that way."""
    assert client.get("/api/devices", headers={"Host": "evil.test"}).status_code == 400
    assert client.get("/api/devices", headers={"Host": "localhost:5173"}).status_code == 200


def test_production_serves_no_page_with_foreign_scripts(client, monkeypatch):
    """The interactive documentation loads scripts from a CDN, which must not reach the user's data."""
    assert "cdn." in client.get("/api/docs").text
    monkeypatch.setenv("ENVIRONMENT", "production")
    get_settings.cache_clear()
    try:
        production = TestClient(create_app())
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
    assert production.get("/api/docs").status_code == 404
    assert production.get("/api/openapi.json").status_code == 200


def test_the_exported_api_description_is_current():
    exported = json.loads(OPENAPI.read_text(encoding="utf-8"))
    assert exported == json.loads(json.dumps(app.openapi())), "run: python -m app.cli export-openapi"


def test_the_openapi_document_describes_every_route(client):
    document = client.get("/api/openapi.json").json()
    assert len(document["paths"]) >= 25
    assert all(operation.get("tags") for item in document["paths"].values() for operation in item.values())
