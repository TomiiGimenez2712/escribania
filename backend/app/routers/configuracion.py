"""Router de configuración global y estado de sincronización con Google Drive."""

from __future__ import annotations

import os
from pathlib import Path
from fastapi import APIRouter, HTTPException

from backend.app.models.schemas import ConfiguracionSistema
from backend.app.repositories.drive_json_repo import DriveJsonRepository

router = APIRouter(prefix="/api/configuracion", tags=["Configuración"])


def get_repo() -> DriveJsonRepository:
    return DriveJsonRepository()


@router.get("", response_model=ConfiguracionSistema)
def obtener_configuracion():
    return get_repo().obtener_config()


@router.put("", response_model=ConfiguracionSistema)
def actualizar_configuracion(cfg: ConfiguracionSistema):
    return get_repo().guardar_config(cfg)


@router.get("/sincronizacion")
def estado_sincronizacion():
    return get_repo().estado_sincronizacion()


@router.post("/abrir-carpeta")
def abrir_carpeta_drive():
    """Abre en el Explorador de Windows la carpeta compartida de Google Drive."""
    repo = get_repo()
    carpeta = repo.documentos_dir
    if not carpeta.exists():
        raise HTTPException(status_code=404, detail="La carpeta de documentos no existe.")
    if os.name == "nt":
        os.startfile(str(carpeta))
        return {"ok": True, "ruta": str(carpeta)}
    return {"ok": False, "ruta": str(carpeta), "mensaje": "Apertura directa solo disponible en Windows."}
