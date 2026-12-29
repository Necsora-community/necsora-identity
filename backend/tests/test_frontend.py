"""The built frontend, served by the component."""

import base64

import pytest
from fastapi.testclient import TestClient
from necsora_core import ConfigurationError

from necsora_identity.main import build_app

KEY = "pk_test_" + base64.b64encode(b"sample.clerk.accounts.dev$").decode().rstrip("=")


@pytest.fixture
def built(tmp_path):
    root = tmp_path / "frontend"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text("<div id=root></div>")
    (root / "assets" / "app.js").write_text("app()")
    return root


def serve(settings, **options):
    return TestClient(build_app(settings.model_copy(update=options)))


def test_pages_and_assets_with_their_headers(settings, built):
    with serve(settings, necsora_identity_frontend_dir=str(built)) as client:
        page = client.get("/")
        assert page.text == "<div id=root></div>"
        assert "script-src 'self';" in page.headers["content-security-policy"]
        assert "clerk" not in page.headers["content-security-policy"]
        assert page.headers["x-frame-options"] == "DENY"
        asset = client.get("/assets/app.js")
        assert asset.text == "app()"
        assert "immutable" in asset.headers["cache-control"]
        assert client.get("/assets/../index.html").headers.get("cache-control") != "immutable"
        # the API is not shadowed
        assert client.get("/health").status_code == 200
        assert client.get("/v1/me/avatar").status_code == 401
        assert client.post("/v1/me/avatar").status_code == 405


def test_the_sign_in_is_configured_at_run_time(settings, built):
    options = {
        "necsora_identity_frontend_dir": str(built),
        "necsora_identity_frontend_clerk_publishable_key": KEY,
        "necsora_identity_frontend_tenant": "fit-point",
        "necsora_identity_clerk_secret_key": "",
    }
    with serve(settings, **options) as client:
        script = client.get("/config.js")
        assert KEY in script.text and '"tenantId": "fit-point"' in script.text
        policy = client.get("/").headers["content-security-policy"]
        assert "https://sample.clerk.accounts.dev" in policy


def test_not_served_without_a_directory(settings):
    with serve(settings) as client:
        assert client.get("/").status_code == 404
        assert client.get("/config.js").status_code == 404


@pytest.mark.parametrize("key", ["sk_test_secret", "pk_test_!!"])
def test_a_wrong_key_stops_the_start(settings, built, key):
    with pytest.raises(ConfigurationError):
        serve(
            settings,
            necsora_identity_frontend_dir=str(built),
            necsora_identity_frontend_clerk_publishable_key=key,
        )
