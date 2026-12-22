"""Aplicación principal FastAPI del Sistema de Gestión Notarial — Escribanía López."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.config import FRONTEND_DIST_DIR
from backend.app.routers import actas, configuracion, escrituras, fotocopias, inmuebles, personas

app = FastAPI(
    title="Sistema de Gestión Notarial — Escribanía López",
    description="Automatización de certificaciones de firma, Libro de Requerimientos, contratos y fotocopias con sincronización segura por Google Drive.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers de la API
app.include_router(configuracion.router)
app.include_router(personas.router)
app.include_router(inmuebles.router)
app.include_router(actas.router)
app.include_router(fotocopias.router)
app.include_router(escrituras.router)


@app.get("/api/salud")
def salud():
    return {"estado": "ok", "sistema": "Escribanía López v1.0"}


# Servir el frontend compilado (React) cuando exista `frontend/dist`
if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def servir_spa(full_path: str):
        if full_path.startswith("api/"):
            return {"detail": "Ruta no encontrada"}
        archivo = FRONTEND_DIST_DIR / full_path
        if full_path and archivo.is_file():
            return FileResponse(str(archivo))
        return FileResponse(
            str(FRONTEND_DIST_DIR / "index.html"),
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "Expires": "0",
            },
        )
