"""Router de Agenda de Personas (clientes, propietarios recurrentes, comparecientes)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query

from backend.app.models.schemas import (
    DniBarcodeRequest,
    Persona,
    PersonaCreate,
    Sexo,
)
from backend.app.repositories.drive_json_repo import DriveJsonRepository
from backend.app.services.argentine_utils import (
    calcular_cuil,
    formatear_cuil,
    formatear_dni,
    parsear_codigo_dni_argentino,
    validar_cuil,
)

router = APIRouter(prefix="/api/personas", tags=["Personas"])


def get_repo() -> DriveJsonRepository:
    return DriveJsonRepository()


@router.get("", response_model=List[Persona])
def listar_personas(buscar: Optional[str] = Query(default=None)):
    return get_repo().listar_personas(buscar=buscar)


@router.get("/{persona_id}", response_model=Persona)
def obtener_persona(persona_id: str):
    p = get_repo().obtener_persona(persona_id)
    if not p:
        raise HTTPException(status_code=404, detail="Persona no encontrada.")
    return p


@router.post("", response_model=Persona)
def crear_persona(data: PersonaCreate):
    repo = get_repo()
    ahora = datetime.now()
    dni_fmt = formatear_dni(data.dni)

    # Evitar duplicados por DNI: si ya existe, actualizamos
    existente = repo.buscar_persona_por_dni(dni_fmt)
    cuil_final = (data.cuil or "").strip()
    if cuil_final:
        cuil_final = formatear_cuil(cuil_final)
    else:
        try:
            cuil_final = calcular_cuil(dni_fmt, data.sexo)
        except ValueError:
            cuil_final = None

    datos = data.model_dump()
    datos["apellido"] = datos["apellido"].strip().upper()
    datos["nombre"] = datos["nombre"].strip().upper()
    datos["dni"] = dni_fmt
    datos["cuil"] = cuil_final

    if existente:
        actualizada = Persona(
            id=existente.id,
            creado_en=existente.creado_en,
            actualizado_en=ahora,
            **datos,
        )
        return repo.guardar_persona(actualizada)

    nueva = Persona(
        id=f"per_{uuid.uuid4().hex[:10]}",
        creado_en=ahora,
        actualizado_en=ahora,
        **datos,
    )
    return repo.guardar_persona(nueva)


@router.put("/{persona_id}", response_model=Persona)
def actualizar_persona(persona_id: str, data: PersonaCreate):
    repo = get_repo()
    existente = repo.obtener_persona(persona_id)
    if not existente:
        raise HTTPException(status_code=404, detail="Persona no encontrada.")

    dni_fmt = formatear_dni(data.dni)
    cuil_final = (data.cuil or "").strip()
    if cuil_final:
        cuil_final = formatear_cuil(cuil_final)
    else:
        try:
            cuil_final = calcular_cuil(dni_fmt, data.sexo)
        except ValueError:
            cuil_final = None

    datos = data.model_dump()
    datos["apellido"] = datos["apellido"].strip().upper()
    datos["nombre"] = datos["nombre"].strip().upper()
    datos["dni"] = dni_fmt
    datos["cuil"] = cuil_final

    actualizada = Persona(
        id=persona_id,
        creado_en=existente.creado_en,
        actualizado_en=datetime.now(),
        **datos,
    )
    return repo.guardar_persona(actualizada)


@router.delete("/{persona_id}")
def eliminar_persona(persona_id: str):
    if not get_repo().eliminar_persona(persona_id):
        raise HTTPException(status_code=404, detail="Persona no encontrada.")
    return {"ok": True}


@router.post("/parsear-dni")
def parsear_dni(req: DniBarcodeRequest):
    """Decodifica el código de barras PDF417 del DNI argentino y busca si ya existe en la agenda."""
    try:
        datos = parsear_codigo_dni_argentino(req.codigo)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    existente = get_repo().buscar_persona_por_dni(datos["dni"] or "")
    return {
        "datos_leidos": datos,
        "persona_existente": existente.model_dump(mode="json") if existente else None,
    }


@router.get("/util/calcular-cuil")
def util_calcular_cuil(dni: str, sexo: Sexo = Sexo.MASCULINO):
    try:
        cuil = calcular_cuil(dni, sexo)
        return {"dni": formatear_dni(dni), "cuil": cuil, "valido": validar_cuil(cuil)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
