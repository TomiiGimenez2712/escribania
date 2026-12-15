"""Router de Actas de Certificación, Contratos vinculados, Índice del Libro y apertura de archivos."""

from __future__ import annotations

import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from backend.app.models.schemas import Acta, ActaCreate, Persona
from backend.app.repositories.drive_json_repo import DriveJsonRepository
from backend.app.services.argentine_utils import calcular_cuil, formatear_cuil, formatear_dni
from backend.app.services.docx_generator import (
    generar_documentos_acta,
    generar_indice_libro_docx,
)

router = APIRouter(prefix="/api/actas", tags=["Actas"])


def get_repo() -> DriveJsonRepository:
    return DriveJsonRepository()


def _guardar_comparecientes_en_agenda(repo: DriveJsonRepository, data: ActaCreate) -> None:
    """Guarda o actualiza automáticamente en la Agenda a cada compareciente cargado en el acta."""
    ahora = datetime.now()
    for comp in data.comparecientes:
        p = comp.persona
        dni_fmt = formatear_dni(p.dni)
        if not dni_fmt:
            continue
        existente = repo.buscar_persona_por_dni(dni_fmt)
        cuil_final = (p.cuil or "").strip()
        if cuil_final:
            cuil_final = formatear_cuil(cuil_final)
        else:
            try:
                cuil_final = calcular_cuil(dni_fmt, p.sexo)
            except ValueError:
                cuil_final = None

        datos = p.model_dump()
        datos["apellido"] = datos["apellido"].strip().upper()
        datos["nombre"] = datos["nombre"].strip().upper()
        datos["dni"] = dni_fmt
        datos["cuil"] = cuil_final

        if existente:
            # Conservar marca de frecuente y notas previas si no se mandaron
            datos["es_frecuente"] = existente.es_frecuente or datos.get("es_frecuente", False)
            actualizada = Persona(
                id=existente.id,
                creado_en=existente.creado_en,
                actualizado_en=ahora,
                **datos,
            )
            repo.guardar_persona(actualizada)
            comp.persona_id = existente.id
        else:
            nueva = Persona(
                id=f"per_{uuid.uuid4().hex[:10]}",
                creado_en=ahora,
                actualizado_en=ahora,
                **datos,
            )
            repo.guardar_persona(nueva)
            comp.persona_id = nueva.id


@router.get("/sugerir-correlativo")
def sugerir_correlativo(libro: Optional[str] = Query(default=None)):
    return get_repo().sugerir_proximo_correlativo(libro=libro)


@router.get("", response_model=List[Acta])
def listar_actas(
    libro: Optional[str] = Query(default=None),
    anio: Optional[int] = Query(default=None),
    tipo: Optional[str] = Query(default=None),
    buscar: Optional[str] = Query(default=None),
):
    return get_repo().listar_actas(libro=libro, anio=anio, tipo=tipo, buscar=buscar)


@router.get("/{acta_id}", response_model=Acta)
def obtener_acta(acta_id: str):
    a = get_repo().obtener_acta(acta_id)
    if not a:
        raise HTTPException(status_code=404, detail="Acta no encontrada.")
    return a


@router.post("", response_model=Acta)
def crear_acta(data: ActaCreate):
    repo = get_repo()
    cfg = repo.obtener_config()
    _guardar_comparecientes_en_agenda(repo, data)

    archivos, otorgantes, resumen_doc, advertencias = generar_documentos_acta(
        data, cfg, repo.documentos_dir
    )

    ahora = datetime.now()
    acta = Acta(
        id=f"acta_{data.fecha.year}_{data.numero_acta:04d}_{uuid.uuid4().hex[:6]}",
        resumen_otorgantes=otorgantes,
        resumen_documento=resumen_doc,
        archivos_generados=archivos,
        advertencias=advertencias,
        creado_en=ahora,
        actualizado_en=ahora,
        **data.model_dump(),
    )
    repo.guardar_acta(acta)

    # Regenerar automáticamente el Índice del Libro en segundo plano rápido
    actas_libro = repo.listar_actas(libro=acta.libro)
    generar_indice_libro_docx(acta.libro, actas_libro, cfg, repo.documentos_dir)

    return acta


@router.put("/{acta_id}", response_model=Acta)
def actualizar_acta(acta_id: str, data: ActaCreate):
    repo = get_repo()
    existente = repo.obtener_acta(acta_id)
    if not existente:
        raise HTTPException(status_code=404, detail="Acta no encontrada.")

    cfg = repo.obtener_config()
    _guardar_comparecientes_en_agenda(repo, data)

    archivos, otorgantes, resumen_doc, advertencias = generar_documentos_acta(
        data, cfg, repo.documentos_dir
    )

    actualizada = Acta(
        id=acta_id,
        resumen_otorgantes=otorgantes,
        resumen_documento=resumen_doc,
        archivos_generados=archivos,
        advertencias=advertencias,
        creado_en=existente.creado_en,
        actualizado_en=datetime.now(),
        **data.model_dump(),
    )

    # Limpiar archivos .docx viejos cuyo nombre haya cambiado al editar el acta
    nuevas_rutas = {a.ruta_relativa for a in archivos}
    for arch_viejo in existente.archivos_generados:
        if arch_viejo.ruta_relativa not in nuevas_rutas:
            p_viejo = repo.documentos_dir / arch_viejo.ruta_relativa
            if p_viejo.exists():
                try:
                    p_viejo.unlink()
                except OSError:
                    pass

    repo.guardar_acta(actualizada)

    actas_libro = repo.listar_actas(libro=actualizada.libro)
    generar_indice_libro_docx(actualizada.libro, actas_libro, cfg, repo.documentos_dir)

    return actualizada


@router.delete("/{acta_id}")
def eliminar_acta(acta_id: str):
    if not get_repo().eliminar_acta(acta_id):
        raise HTTPException(status_code=404, detail="Acta no encontrada.")
    return {"ok": True}


@router.post("/generar-indice")
def generar_indice(libro: Optional[str] = Query(default=None)):
    repo = get_repo()
    cfg = repo.obtener_config()
    libro_obj = (libro or cfg.libro_actual).strip().upper()
    actas_libro = repo.listar_actas(libro=libro_obj)
    archivo = generar_indice_libro_docx(libro_obj, actas_libro, cfg, repo.documentos_dir)
    return {"ok": True, "cantidad_actas": len(actas_libro), "archivo": archivo}


# --- DESCARGA Y APERTURA DIRECTA EN MICROSOFT WORD ---

def _resolver_ruta_segura(repo: DriveJsonRepository, ruta_relativa: str) -> Path:
    base = repo.documentos_dir.resolve()
    objetivo = (base / ruta_relativa).resolve()
    if not str(objetivo).startswith(str(base)):
        raise HTTPException(status_code=400, detail="Ruta de archivo inválida.")
    if not objetivo.exists():
        raise HTTPException(status_code=404, detail="El archivo no se encontró en la carpeta de documentos.")
    return objetivo


@router.get("/archivos/descargar")
def descargar_archivo(ruta: str = Query(..., description="Ruta relativa dentro de documentos/")):
    objetivo = _resolver_ruta_segura(get_repo(), ruta)
    return FileResponse(
        path=str(objetivo),
        filename=objetivo.name,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


@router.post("/archivos/abrir")
def abrir_en_word(ruta: str = Query(..., description="Ruta relativa dentro de documentos/")):
    """Abre el archivo .docx directamente en Microsoft Word en Windows."""
    objetivo = _resolver_ruta_segura(get_repo(), ruta)
    if os.name == "nt":
        os.startfile(str(objetivo))
        return {"ok": True, "archivo": objetivo.name}
    return {"ok": False, "mensaje": "La apertura directa en Word solo funciona en Windows."}
