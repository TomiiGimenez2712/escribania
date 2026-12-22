"""Router de Expedientes Protocolares e IN.VI.CO. (Fase 2)."""

from __future__ import annotations

import os
import subprocess
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query

from backend.app.models.schemas import (
    EstadoExpedientePatch,
    ExpedienteEscritura,
    ExpedienteEscrituraCreate,
    ExpedienteEscrituraUpdate,
    Inmueble,
    MedidasLetrasRequest,
    Persona,
    PersonaBase,
)
from backend.app.repositories.drive_json_repo import DriveJsonRepository
from backend.app.services.argentine_utils import (
    armar_medidas_texto,
    calcular_cuil,
    formatear_cuil,
    formatear_dni,
    superficie_m2_en_letras,
)
from backend.app.services.protocolo_generator import (
    calcular_advertencias_expediente,
    construir_resumenes_expediente,
    generar_documentos_escritura,
    generar_indice_protocolo_docx,
    ruta_relativa_indice_protocolo,
    tipos_documentos_disponibles,
)

router = APIRouter(prefix="/api/escrituras", tags=["Escrituras"])


def get_repo() -> DriveJsonRepository:
    return DriveJsonRepository()


def _guardar_persona_agenda(repo: DriveJsonRepository, p: PersonaBase, ahora: datetime) -> Optional[str]:
    dni_fmt = formatear_dni(p.dni)
    if not dni_fmt:
        return None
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
        datos["es_frecuente"] = existente.es_frecuente or datos.get("es_frecuente", False)
        actualizada = Persona(
            id=existente.id,
            creado_en=existente.creado_en,
            actualizado_en=ahora,
            **datos,
        )
        repo.guardar_persona(actualizada)
        return existente.id

    nueva = Persona(
        id=f"per_{uuid.uuid4().hex[:10]}",
        creado_en=ahora,
        actualizado_en=ahora,
        **datos,
    )
    repo.guardar_persona(nueva)
    return nueva.id


def _guardar_personas_expediente(repo: DriveJsonRepository, data: ExpedienteEscrituraCreate) -> None:
    ahora = datetime.now()
    for comp in list(data.otorgantes) + list(data.beneficiarios):
        pid = _guardar_persona_agenda(repo, comp.persona, ahora)
        if pid:
            comp.persona_id = pid
    if (
        data.datos_donacion_cesion
        and data.datos_donacion_cesion.con_asentimiento_conyugal
        and data.datos_donacion_cesion.conyuge_asentimiento
    ):
        _guardar_persona_agenda(repo, data.datos_donacion_cesion.conyuge_asentimiento, ahora)


def _guardar_inmueble_protocolar_en_agenda(repo: DriveJsonRepository, data: ExpedienteEscrituraCreate) -> None:
    inm = data.datos_inmueble
    if not inm:
        return
    partes_dir = [
        p
        for p in [
            inm.barrio,
            f"Manzana {inm.manzana}" if inm.manzana else None,
            f"Casa {inm.casa_numero}" if inm.casa_numero else None,
            inm.lote_parcela,
        ]
        if p and p.strip()
    ]
    direccion = ", ".join(partes_dir).strip() or (inm.descripcion_ubicacion_custom or "").strip()
    if len(direccion) < 2:
        return

    ahora = datetime.now()
    localidad = (inm.localidad or "Santa Lucía").strip()
    adrema = (inm.adrema or "").strip() or None
    existente = repo.buscar_inmueble_existente(
        direccion=direccion,
        localidad=localidad,
        adrema=adrema,
        es_rural=False,
    )
    if existente:
        actualizado = Inmueble(
            id=existente.id,
            alias=existente.alias,
            propietario_id=existente.propietario_id,
            direccion=direccion,
            localidad=localidad,
            departamento=inm.departamento or existente.departamento,
            provincia=inm.provincia or existente.provincia,
            tipo_inmueble=existente.tipo_inmueble,
            adrema=adrema or existente.adrema,
            manzana_lote=(
                f"Manzana {inm.manzana}, {inm.lote_parcela or f'Casa {inm.casa_numero}'}"
                if inm.manzana
                else existente.manzana_lote
            ),
            descripcion_ambientes=existente.descripcion_ambientes,
            inventario_muebles=existente.inventario_muebles,
            capacidad_maxima=existente.capacidad_maxima,
            mensura_parcela=inm.plano_mensura or existente.mensura_parcela,
            hectareas=existente.hectareas,
            superficie_texto=inm.superficie_texto or existente.superficie_texto,
            linderos=inm.linderos_texto or existente.linderos,
            es_frecuente=existente.es_frecuente,
            creado_en=existente.creado_en,
            actualizado_en=ahora,
        )
        repo.guardar_inmueble(actualizado)
        inm.inmueble_id = existente.id
        return

    benef_ap = data.beneficiarios[0].persona.apellido.strip().title() if data.beneficiarios else ""
    alias_base = direccion[:48] + ("..." if len(direccion) > 48 else "")
    alias = f"{alias_base} — {benef_ap}" if benef_ap else alias_base
    nuevo = Inmueble(
        id=f"inm_{uuid.uuid4().hex[:10]}",
        alias=alias,
        direccion=direccion,
        localidad=localidad,
        departamento=inm.departamento or "Lavalle",
        provincia=inm.provincia or "Corrientes",
        tipo_inmueble="vivienda",
        adrema=adrema,
        manzana_lote=(
            f"Manzana {inm.manzana}, {inm.lote_parcela or f'Casa {inm.casa_numero or ''}'}"
            if inm.manzana
            else inm.lote_parcela
        ),
        mensura_parcela=inm.plano_mensura,
        superficie_texto=inm.superficie_texto,
        linderos=inm.linderos_texto,
        es_frecuente=False,
        creado_en=ahora,
        actualizado_en=ahora,
    )
    repo.guardar_inmueble(nuevo)
    inm.inmueble_id = nuevo.id


def _actualizar_indice_silencioso(repo: DriveJsonRepository, anio: int) -> None:
    try:
        todas = repo.listar_escrituras(anio=anio)
        generar_indice_protocolo_docx(todas, anio, repo.documentos_dir)
    except Exception:
        pass


@router.get("/sugerir-correlativo")
def sugerir_correlativo(anio: Optional[int] = Query(default=None)):
    repo = get_repo()
    return repo.sugerir_proximo_correlativo_protocolo(anio=anio)


@router.get("/tipos-documentos/{tipo}")
def listar_tipos_documentos(tipo: str):
    from backend.app.models.schemas import TipoEscritura

    try:
        t = TipoEscritura(tipo)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Tipo de escritura desconocido: {tipo}") from exc
    return [{"tipo_archivo": k, "etiqueta": v} for k, v in tipos_documentos_disponibles(t)]


@router.post("/util/medidas-letras")
def util_medidas_a_letras(req: MedidasLetrasRequest):
    medidas = armar_medidas_texto(
        frente_m=req.frente_m,
        fondo_m=req.fondo_m,
        contrafrente_m=req.contrafrente_m,
        contrafondo_m=req.contrafondo_m,
        calle_frente=req.calle_frente,
    )
    superficie = superficie_m2_en_letras(req.superficie_m2) if (req.superficie_m2 and req.superficie_m2 > 0) else ""
    if not superficie and req.frente_m and req.fondo_m:
        cf = req.contrafrente_m or req.frente_m
        cfon = req.contrafondo_m or req.fondo_m
        est = round(((req.frente_m + cf) / 2.0) * ((req.fondo_m + cfon) / 2.0), 2)
        superficie = superficie_m2_en_letras(est)
        return {"medidas_texto": medidas, "superficie_texto": superficie, "superficie_estimada_m2": est}
    return {"medidas_texto": medidas, "superficie_texto": superficie, "superficie_estimada_m2": req.superficie_m2}


@router.get("", response_model=List[ExpedienteEscritura])
def listar_escrituras(
    anio: Optional[int] = Query(default=None),
    tipo: Optional[str] = Query(default=None),
    estado: Optional[str] = Query(default=None),
    buscar: Optional[str] = Query(default=None),
):
    repo = get_repo()
    items = repo.listar_escrituras(anio=anio, tipo=tipo, estado=estado, buscar=buscar)
    # Recalcular advertencias en vivo para reflejar alertas de vencimiento de certificados RPI
    for item in items:
        item.advertencias = calcular_advertencias_expediente(item)
    return items


@router.get("/{escritura_id}", response_model=ExpedienteEscritura)
def obtener_escritura(escritura_id: str):
    repo = get_repo()
    exp = repo.obtener_escritura(escritura_id)
    if not exp:
        raise HTTPException(status_code=404, detail="Expediente de escritura no encontrado")
    exp.advertencias = calcular_advertencias_expediente(exp)
    return exp


@router.post("", response_model=ExpedienteEscritura)
def crear_escritura(data: ExpedienteEscrituraCreate):
    repo = get_repo()
    cfg = repo.obtener_config()
    _guardar_personas_expediente(repo, data)
    _guardar_inmueble_protocolar_en_agenda(repo, data)

    try:
        archivos, advertencias = generar_documentos_escritura(data, cfg, repo.documentos_dir)
    except PermissionError as exc:
        raise HTTPException(
            status_code=409,
            detail=(
                "Uno de los archivos Word del expediente está abierto en Microsoft Word. "
                "Cerralo en Word y volvé a guardar."
            ),
        ) from exc

    otorg, a_favor, objeto, folios = construir_resumenes_expediente(data)
    ahora = datetime.now()
    num_tag = f"{data.numero_escritura:04d}" if data.numero_escritura else "pend"
    exp = ExpedienteEscritura(
        id=f"esc_{data.anio_protocolo}_{num_tag}_{uuid.uuid4().hex[:6]}",
        resumen_otorgante=otorg,
        resumen_a_favor_de=a_favor,
        resumen_objeto=objeto,
        folios_resumen=folios,
        archivos_generados=archivos,
        advertencias=advertencias,
        creado_en=ahora,
        actualizado_en=ahora,
        **data.model_dump(),
    )
    repo.guardar_escritura(exp)
    _actualizar_indice_silencioso(repo, data.anio_protocolo)
    return exp


@router.put("/{escritura_id}", response_model=ExpedienteEscritura)
def actualizar_escritura(escritura_id: str, data: ExpedienteEscrituraUpdate):
    repo = get_repo()
    existente = repo.obtener_escritura(escritura_id)
    if not existente:
        raise HTTPException(status_code=404, detail="Expediente de escritura no encontrado")

    cfg = repo.obtener_config()
    _guardar_personas_expediente(repo, data)
    _guardar_inmueble_protocolar_en_agenda(repo, data)

    solo_tipos = set(data.tipos_a_regenerar) if data.tipos_a_regenerar is not None else None

    try:
        nuevos_archivos, advertencias = generar_documentos_escritura(
            data, cfg, repo.documentos_dir, solo_tipos=solo_tipos
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=409,
            detail=(
                "El documento Word que intentás regenerar está abierto en Microsoft Word. "
                "Cerralo en Word y volvé a guardar (o desmarcalo para no sobrescribirlo)."
            ),
        ) from exc

    if solo_tipos is not None:
        regenerados_por_tipo = {a.tipo_archivo: a for a in nuevos_archivos}
        archivos_finales = []
        vistos = set()
        for prev in existente.archivos_generados:
            if prev.tipo_archivo in regenerados_por_tipo:
                archivos_finales.append(regenerados_por_tipo[prev.tipo_archivo])
                vistos.add(prev.tipo_archivo)
            else:
                archivos_finales.append(prev)
                vistos.add(prev.tipo_archivo)
        for nuevo in nuevos_archivos:
            if nuevo.tipo_archivo not in vistos:
                archivos_finales.append(nuevo)
    else:
        archivos_finales = nuevos_archivos

    otorg, a_favor, objeto, folios = construir_resumenes_expediente(data)
    payload = data.model_dump(exclude={"tipos_a_regenerar"})
    actualizado = ExpedienteEscritura(
        id=existente.id,
        resumen_otorgante=otorg,
        resumen_a_favor_de=a_favor,
        resumen_objeto=objeto,
        folios_resumen=folios,
        archivos_generados=archivos_finales,
        advertencias=advertencias,
        creado_en=existente.creado_en,
        actualizado_en=datetime.now(),
        **payload,
    )
    repo.guardar_escritura(actualizado)
    _actualizar_indice_silencioso(repo, actualizado.anio_protocolo)
    if existente.anio_protocolo != actualizado.anio_protocolo:
        _actualizar_indice_silencioso(repo, existente.anio_protocolo)
    return actualizado


@router.patch("/{escritura_id}/estado", response_model=ExpedienteEscritura)
def cambiar_estado_escritura(escritura_id: str, patch: EstadoExpedientePatch):
    repo = get_repo()
    existente = repo.obtener_escritura(escritura_id)
    if not existente:
        raise HTTPException(status_code=404, detail="Expediente de escritura no encontrado")

    existente.estado = patch.estado
    if patch.notas_internas is not None:
        existente.notas_internas = patch.notas_internas
    existente.actualizado_en = datetime.now()
    existente.advertencias = calcular_advertencias_expediente(existente)
    repo.guardar_escritura(existente)
    _actualizar_indice_silencioso(repo, existente.anio_protocolo)
    return existente


@router.delete("/{escritura_id}")
def eliminar_escritura(escritura_id: str):
    repo = get_repo()
    existente = repo.obtener_escritura(escritura_id)
    if not existente:
        raise HTTPException(status_code=404, detail="Expediente de escritura no encontrado")
    anio = existente.anio_protocolo
    repo.eliminar_escritura(escritura_id)
    _actualizar_indice_silencioso(repo, anio)
    return {"ok": True}


@router.post("/generar-indice")
def generar_indice_protocolo(anio: Optional[int] = Query(default=None)):
    repo = get_repo()
    cfg = repo.obtener_config()
    anio_obj = int(anio or cfg.anio_protocolo_actual)
    exps = repo.listar_escrituras(anio=anio_obj)
    try:
        archivo = generar_indice_protocolo_docx(exps, anio_obj, repo.documentos_dir)
    except PermissionError as exc:
        raise HTTPException(
            status_code=409,
            detail="El Índice de Protocolo está abierto en Word. Cerralo y volvé a intentarlo.",
        ) from exc
    return {"ok": True, "anio": anio_obj, "cantidad_escrituras": len(exps), "archivo": archivo}


@router.post("/indice/ubicar")
def ubicar_indice_protocolo(anio: Optional[int] = Query(default=None)):
    repo = get_repo()
    cfg = repo.obtener_config()
    anio_obj = int(anio or cfg.anio_protocolo_actual)
    ruta_rel = ruta_relativa_indice_protocolo(anio_obj)
    ruta_abs = (repo.documentos_dir / ruta_rel).resolve()
    if not ruta_abs.exists():
        exps = repo.listar_escrituras(anio=anio_obj)
        generar_indice_protocolo_docx(exps, anio_obj, repo.documentos_dir)
    if os.name == "nt":
        subprocess.Popen(["explorer", f"/select,{str(ruta_abs)}"])
    else:
        subprocess.Popen(["xdg-open", str(ruta_abs.parent)])
    return {"ok": True, "archivo": ruta_abs.name, "ruta": str(ruta_abs)}
