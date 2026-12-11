"""API tests. Run against the app built by ``create_app``; no network."""

import pytest
from degeneric_api.config import Settings
from degeneric_api.main import create_app
from fastapi.testclient import TestClient


def make_client(**overrides: object) -> TestClient:
    values = {"app_env": "test", "log_level": "ERROR", "cors_origins": "http://localhost:3000"}
    values.update(overrides)
    return TestClient(create_app(Settings(**values)))


@pytest.fixture
def client() -> TestClient:
    return make_client()


def test_health_returns_status_and_version(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "Degeneric API",
        "version": "0.1.0",
        "environment": "test",
    }


def test_health_sets_and_echoes_request_id(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "abc123"})
    assert response.headers["x-request-id"] == "abc123"
    # An unsafe inbound id is replaced with a generated one.
    replacement = client.get("/health", headers={"X-Request-ID": "bad id!"})
    assert len(replacement.headers["x-request-id"]) == 32


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["request_id"]


def test_validation_error_envelope() -> None:
    app = create_app(Settings(app_env="test", log_level="ERROR"))

    @app.get("/_ping")
    def ping(slug: str) -> dict[str, str]:
        return {"slug": slug}

    response = TestClient(app).get("/_ping")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_FAILED"


def test_cors_header_comes_from_settings() -> None:
    client = make_client(cors_origins="https://degeneric.dev")
    response = client.get("/health", headers={"Origin": "https://degeneric.dev"})
    assert response.headers["access-control-allow-origin"] == "https://degeneric.dev"
