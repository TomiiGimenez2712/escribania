"""Router de Agenda de Inmuebles recurrentes (alquileres y comodatos habituales)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query

from backend.app.models.schemas import Inmueble, InmuebleCreate
from backend.app.repositories.drive_json_repo import DriveJsonRepository

router = APIRouter(prefix="/api/inmuebles", tags=["Inmuebles"])


def get_repo() -> DriveJsonRepository:
    return DriveJsonRepository()


@router.get("", response_model=List[Inmueble])
def listar_inmuebles(buscar: Optional[str] = Query(default=None)):
    return get_repo().listar_inmuebles(buscar=buscar)


@router.get("/{inmueble_id}", response_model=Inmueble)
def obtener_inmueble(inmueble_id: str):
    item = get_repo().obtener_inmueble(inmueble_id)
    if not item:
        raise HTTPException(status_code=404, detail="Inmueble no encontrado.")
    return item


@router.post("", response_model=Inmueble)
def crear_inmueble(data: InmuebleCreate):
    ahora = datetime.now()
    nuevo = Inmueble(
        id=f"inm_{uuid.uuid4().hex[:10]}",
        creado_en=ahora,
        actualizado_en=ahora,
        **data.model_dump(),
    )
    return get_repo().guardar_inmueble(nuevo)


@router.put("/{inmueble_id}", response_model=Inmueble)
def actualizar_inmueble(inmueble_id: str, data: InmuebleCreate):
    repo = get_repo()
    existente = repo.obtener_inmueble(inmueble_id)
    if not existente:
        raise HTTPException(status_code=404, detail="Inmueble no encontrado.")
    actualizado = Inmueble(
        id=inmueble_id,
        creado_en=existente.creado_en,
        actualizado_en=datetime.now(),
        **data.model_dump(),
    )
    return repo.guardar_inmueble(actualizado)


@router.delete("/{inmueble_id}")
def eliminar_inmueble(inmueble_id: str):
    if not get_repo().eliminar_inmueble(inmueble_id):
        raise HTTPException(status_code=404, detail="Inmueble no encontrado.")
    return {"ok": True}
