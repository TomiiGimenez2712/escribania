"""Router exprés de Certificaciones de Fotocopias."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import List

from fastapi import APIRouter

from backend.app.models.schemas import FotocopiaRegistro, FotocopiaRequest
from backend.app.repositories.drive_json_repo import DriveJsonRepository
from backend.app.services.docx_generator import generar_fotocopia_docx

router = APIRouter(prefix="/api/fotocopias", tags=["Fotocopias"])


def get_repo() -> DriveJsonRepository:
    return DriveJsonRepository()


@router.get("", response_model=List[FotocopiaRegistro])
def listar_fotocopias():
    return get_repo().listar_fotocopias()


@router.post("", response_model=FotocopiaRegistro)
def crear_fotocopia(req: FotocopiaRequest):
    repo = get_repo()
    cfg = repo.obtener_config()
    archivo = generar_fotocopia_docx(req, cfg, repo.documentos_dir)
    reg = FotocopiaRegistro(
        id=f"fot_{req.fecha.year}_{uuid.uuid4().hex[:8]}",
        archivo_generado=archivo,
        creado_en=datetime.now(),
        **req.model_dump(),
    )
    return repo.guardar_fotocopia(reg)
