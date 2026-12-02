from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.frontend import register_frontend
from app.main import http_exception_handler


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text("<div id=root></div>", encoding="utf-8")
    (root / "assets" / "index-abc123.js").write_text("console.log(1)", encoding="utf-8")
    (root / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("gizli", encoding="utf-8")
    return root


@pytest.fixture
def spa_client(dist: Path) -> TestClient:
    app = FastAPI()
    app.add_exception_handler(404, http_exception_handler)  # type: ignore[arg-type]

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    register_frontend(app, dist)
    return TestClient(app)


def test_client_route_returns_index_without_cache(spa_client: TestClient) -> None:
    response = spa_client.get("/jobs/3")

    assert response.status_code == 200
    assert "<div id=root>" in response.text
    assert response.headers["cache-control"] == "no-cache"


def test_hashed_assets_are_cached_long(spa_client: TestClient) -> None:
    response = spa_client.get("/assets/index-abc123.js")

    assert response.status_code == 200
    assert "immutable" in response.headers["cache-control"]


def test_root_level_file_is_served(spa_client: TestClient) -> None:
    assert spa_client.get("/favicon.svg").text == "<svg/>"


def test_api_routes_take_precedence(spa_client: TestClient) -> None:
    assert spa_client.get("/api/health").json() == {"status": "ok"}


def test_unknown_api_path_is_json_404_not_page(spa_client: TestClient) -> None:
    response = spa_client.get("/api/olmayan")

    assert response.status_code == 404
    assert response.json() == {"detail": "Kaynak bulunamadı"}


def test_files_outside_dist_are_not_served(spa_client: TestClient) -> None:
    response = spa_client.get("/..%2Fsecret.txt")

    assert "gizli" not in response.text


def test_missing_index_fails_fast(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match=r"index\.html"):
        register_frontend(FastAPI(), tmp_path)


def test_empty_frontend_dist_dir_means_disabled() -> None:
    settings = Settings.model_validate({"jwt_secret": "x" * 48, "frontend_dist_dir": ""})

    assert settings.frontend_dist_dir is None
