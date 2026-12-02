"""Canlıda derlenmiş arayüzü (frontend/dist) API ile aynı origin'den sunar.

Aynı origin sayesinde oturum cookie'si SameSite=Lax ile çalışır ve CORS gerekmez; geliştirmede
bu işi Vite'ın /api proxy'si yapar.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response
from starlette.types import Scope

# Vite dosya adlarına içerik özeti ekler; bu dosyalar değişmez, uzun süre önbelleklenebilir.
_IMMUTABLE_CACHE = "public, max-age=31536000, immutable"
# index.html her dağıtımda yeni paket adlarını gösterir; tarayıcı eski sürümde kalmamalı.
_NO_CACHE = "no-cache"


class _CachedStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = _IMMUTABLE_CACHE
        return response


def register_frontend(app: FastAPI, dist_dir: Path) -> None:
    """API router'larından SONRA çağrılmalı: yakalayıcı rota /api dışındaki her GET'i alır."""
    dist = dist_dir.resolve()
    index = dist / "index.html"
    if not index.is_file():
        raise RuntimeError(f"FRONTEND_DIST_DIR içinde index.html yok: {dist}")

    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", _CachedStaticFiles(directory=assets), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        # Bilinmeyen API yolu JSON 404 dönmeli, arayüz sayfası değil.
        if path == "api" or path.startswith("api/"):
            raise StarletteHTTPException(status_code=404)
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(dist):
            return FileResponse(candidate)
        # React Router rotaları (/jobs/3 gibi) tarayıcıda çözülür.
        return FileResponse(index, headers={"Cache-Control": _NO_CACHE})
