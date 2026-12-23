"""Router de Actas de Certificación, Contratos vinculados, Índice del Libro y apertura de archivos."""

from __future__ import annotations

import os
import subprocess
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from backend.app.models.schemas import Acta, ActaCreate, ActaUpdate, Inmueble, Persona, TipoActa
from backend.app.repositories.drive_json_repo import DriveJsonRepository
from backend.app.services.argentine_utils import calcular_cuil, formatear_cuil, formatear_dni
from backend.app.services.docx_generator import (
    generar_documentos_acta,
    generar_indice_libro_docx,
    ruta_relativa_indice_libro,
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


_ROLES_PROPIETARIO = (
    "LOCADOR",
    "COMODANT",
    "ARRENDADOR",
    "PROPIETARI",
)


def _obtener_propietario_acta(data: ActaCreate) -> tuple[Optional[str], Optional[str]]:
    """Devuelve (persona_id, apellido) del propietario/locador/comodante/arrendador del acta."""
    for comp in data.comparecientes:
        rol_u = (comp.rol or "").strip().upper()
        if any(rol_u.startswith(pref) for pref in _ROLES_PROPIETARIO):
            return comp.persona_id, (comp.persona.apellido or "").strip() or None
    if data.comparecientes:
        primero = data.comparecientes[0]
        return primero.persona_id, (primero.persona.apellido or "").strip() or None
    return None, None


def _limpiar_opt(valor: Optional[str]) -> Optional[str]:
    if valor is None:
        return None
    limpio = valor.strip()
    return limpio or None


def _inferir_tipo_inmueble_urbano(tipo_acta: TipoActa, direccion: str, destino: Optional[str]) -> str:
    dest_l = (destino or "").lower()
    dir_l = direccion.lower()
    if tipo_acta == TipoActa.LOCACION_COMERCIAL or any(
        w in dest_l for w in ("local", "comercial", "comercio", "oficina", "galpon", "galpón")
    ):
        return "local comercial"
    if any(w in f"{dir_l} {dest_l}" for w in ("departamento", "depto", "dpto")):
        return "departamento"
    return "vivienda"


def _guardar_inmueble_en_agenda(repo: DriveJsonRepository, data: ActaCreate) -> None:
    """Guarda o actualiza automáticamente en la Agenda el inmueble cargado en contratos o arrendamientos."""
    ahora = datetime.now()
    propietario_id, propietario_apellido = _obtener_propietario_acta(data)

    if data.datos_contrato is not None:
        dc = data.datos_contrato
        direccion = (dc.direccion_inmueble or "").strip()
        if len(direccion) < 2:
            return

        localidad = (dc.localidad_inmueble or "").strip() or "Santa Lucía"
        adrema = _limpiar_opt(dc.adrema)
        manzana_lote = _limpiar_opt(dc.manzana_lote)
        descripcion_ambientes = _limpiar_opt(dc.descripcion_ambientes)
        inventario_muebles = _limpiar_opt(dc.inventario_muebles)
        tipo_inmueble = _inferir_tipo_inmueble_urbano(data.tipo, direccion, dc.destino)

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
                propietario_id=propietario_id or existente.propietario_id,
                direccion=direccion,
                localidad=localidad,
                departamento=existente.departamento,
                provincia=existente.provincia,
                tipo_inmueble=tipo_inmueble or existente.tipo_inmueble,
                adrema=adrema or existente.adrema,
                manzana_lote=manzana_lote or existente.manzana_lote,
                descripcion_ambientes=descripcion_ambientes or existente.descripcion_ambientes,
                inventario_muebles=inventario_muebles or existente.inventario_muebles,
                capacidad_maxima=(
                    dc.capacidad_maxima_personas
                    if dc.capacidad_maxima_personas is not None
                    else existente.capacidad_maxima
                ),
                mensura_parcela=existente.mensura_parcela,
                hectareas=existente.hectareas,
                superficie_texto=existente.superficie_texto,
                linderos=existente.linderos,
                es_frecuente=existente.es_frecuente,
                creado_en=existente.creado_en,
                actualizado_en=ahora,
            )
            repo.guardar_inmueble(actualizado)
            dc.inmueble_id = existente.id
        else:
            base_alias = direccion if len(direccion) <= 55 else direccion[:52].rstrip() + "..."
            alias = f"{base_alias} — {propietario_apellido.title()}" if propietario_apellido else base_alias
            nuevo = Inmueble(
                id=f"inm_{uuid.uuid4().hex[:10]}",
                alias=alias,
                propietario_id=propietario_id,
                direccion=direccion,
                localidad=localidad,
                departamento="Lavalle",
                provincia="Corrientes",
                tipo_inmueble=tipo_inmueble,
                adrema=adrema,
                manzana_lote=manzana_lote,
                descripcion_ambientes=descripcion_ambientes,
                inventario_muebles=inventario_muebles,
                capacidad_maxima=dc.capacidad_maxima_personas,
                es_frecuente=False,
                creado_en=ahora,
                actualizado_en=ahora,
            )
            repo.guardar_inmueble(nuevo)
            dc.inmueble_id = nuevo.id
        return

    if data.datos_arrendamiento is not None:
        ar = data.datos_arrendamiento
        ubicacion = (ar.ubicacion_campo or "").strip()
        if len(ubicacion) < 2:
            return

        adrema = _limpiar_opt(ar.adrema)
        mensura_parcela = _limpiar_opt(ar.mensura_parcela)
        superficie_texto = _limpiar_opt(ar.superficie_texto)
        linderos = _limpiar_opt(ar.linderos)

        existente = repo.buscar_inmueble_existente(
            direccion=ubicacion,
            adrema=adrema,
            mensura_parcela=mensura_parcela,
            es_rural=True,
            propietario_id=propietario_id,
            hectareas=ar.hectareas,
        )

        if existente:
            actualizado = Inmueble(
                id=existente.id,
                alias=existente.alias,
                propietario_id=propietario_id or existente.propietario_id,
                direccion=ubicacion,
                localidad=existente.localidad,
                departamento=existente.departamento,
                provincia=existente.provincia,
                tipo_inmueble="campo rural",
                adrema=adrema or existente.adrema,
                manzana_lote=existente.manzana_lote,
                descripcion_ambientes=existente.descripcion_ambientes,
                inventario_muebles=existente.inventario_muebles,
                capacidad_maxima=existente.capacidad_maxima,
                mensura_parcela=mensura_parcela or existente.mensura_parcela,
                hectareas=ar.hectareas if ar.hectareas is not None else existente.hectareas,
                superficie_texto=superficie_texto or existente.superficie_texto,
                linderos=linderos or existente.linderos,
                es_frecuente=existente.es_frecuente,
                creado_en=existente.creado_en,
                actualizado_en=ahora,
            )
            repo.guardar_inmueble(actualizado)
            ar.inmueble_id = existente.id
        else:
            ha_val = ar.hectareas
            ha_txt = str(int(ha_val)) if ha_val == int(ha_val) else str(ha_val).replace(".", ",")
            ubic_corta = ubicacion.split(",")[0].strip()
            if len(ubic_corta) > 38:
                ubic_corta = ubic_corta[:35].rstrip() + "..."
            alias = f"Campo {ha_txt} ha · {ubic_corta}"
            if propietario_apellido:
                alias = f"{alias} — {propietario_apellido.title()}"
            nuevo = Inmueble(
                id=f"inm_{uuid.uuid4().hex[:10]}",
                alias=alias,
                propietario_id=propietario_id,
                direccion=ubicacion,
                localidad="Santa Lucía",
                departamento="Lavalle",
                provincia="Corrientes",
                tipo_inmueble="campo rural",
                adrema=adrema,
                mensura_parcela=mensura_parcela,
                hectareas=ar.hectareas,
                superficie_texto=superficie_texto,
                linderos=linderos,
                es_frecuente=False,
                creado_en=ahora,
                actualizado_en=ahora,
            )
            repo.guardar_inmueble(nuevo)
            ar.inmueble_id = nuevo.id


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


def _rutas_ocupadas_otras_actas(
    repo: DriveJsonRepository,
    excluir_acta_id: Optional[str] = None,
) -> set[str]:
    """Recopila todas las rutas relativas de .docx usadas por otras actas para no pisarlas jamás."""
    ocupadas: set[str] = set()
    for a in repo.listar_actas():
        if excluir_acta_id and a.id == excluir_acta_id:
            continue
        for arch in a.archivos_generados:
            if arch.ruta_relativa:
                ocupadas.add(arch.ruta_relativa.replace("\\", "/"))
    return ocupadas


@router.post("", response_model=Acta)
def crear_acta(data: ActaCreate):
    repo = get_repo()
    cfg = repo.obtener_config()
    _guardar_comparecientes_en_agenda(repo, data)
    _guardar_inmueble_en_agenda(repo, data)
    rutas_ocupadas = _rutas_ocupadas_otras_actas(repo)

    try:
        archivos, otorgantes, resumen_doc, advertencias = generar_documentos_acta(
            data, cfg, repo.documentos_dir, rutas_ocupadas=rutas_ocupadas
        )
    except PermissionError as exc:
        nombre = Path(str(exc.filename)).name if exc.filename else "el documento Word"
        raise HTTPException(
            status_code=409,
            detail=f"No se pudo guardar «{nombre}» porque está abierto en Microsoft Word. Cerralo en Word y volvé a intentar.",
        ) from exc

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


_ORDEN_TIPOS_ARCHIVO = {
    "certificacion": 0,
    "libro_completo": 1,
    "certificacion_cuerpo": 2,
    "libro_cabecera": 3,
    "contrato": 4,
    "constancia": 5,
    "autorizacion": 6,
}


@router.put("/{acta_id}", response_model=Acta)
def actualizar_acta(acta_id: str, data: ActaUpdate):
    repo = get_repo()
    existente = repo.obtener_acta(acta_id)
    if not existente:
        raise HTTPException(status_code=404, detail="Acta no encontrada.")

    cfg = repo.obtener_config()
    _guardar_comparecientes_en_agenda(repo, data)
    _guardar_inmueble_en_agenda(repo, data)

    tipos_set = set(data.tipos_a_regenerar) if data.tipos_a_regenerar is not None else None
    rutas_ocupadas = _rutas_ocupadas_otras_actas(repo, excluir_acta_id=acta_id)
    try:
        archivos_nuevos, otorgantes, resumen_doc, advertencias = generar_documentos_acta(
            data, cfg, repo.documentos_dir, solo_tipos=tipos_set, rutas_ocupadas=rutas_ocupadas
        )
    except PermissionError as exc:
        nombre = Path(str(exc.filename)).name if exc.filename else "el documento Word"
        raise HTTPException(
            status_code=409,
            detail=f"No se pudo guardar «{nombre}» porque está abierto en Microsoft Word. Cerralo en Word y volvé a intentar.",
        ) from exc

    if tipos_set is None:
        archivos_finales = archivos_nuevos
    else:
        conservados = [a for a in existente.archivos_generados if a.tipo_archivo not in tipos_set]
        archivos_finales = sorted(
            conservados + archivos_nuevos,
            key=lambda a: _ORDEN_TIPOS_ARCHIVO.get(a.tipo_archivo, 99),
        )

    actualizada = Acta(
        id=acta_id,
        resumen_otorgantes=otorgantes,
        resumen_documento=resumen_doc,
        archivos_generados=archivos_finales,
        advertencias=advertencias,
        creado_en=existente.creado_en,
        actualizado_en=datetime.now(),
        **data.model_dump(exclude={"tipos_a_regenerar"}),
    )

    # Limpiar solo archivos .docx viejos cuyo tipo SÍ fue regenerado, cambió de nombre y no pertenece a otra acta
    nuevas_rutas = {a.ruta_relativa for a in archivos_finales}
    for arch_viejo in existente.archivos_generados:
        fue_regenerado = tipos_set is None or arch_viejo.tipo_archivo in tipos_set
        ruta_norm = arch_viejo.ruta_relativa.replace("\\", "/")
        if (
            fue_regenerado
            and arch_viejo.ruta_relativa not in nuevas_rutas
            and ruta_norm not in rutas_ocupadas
        ):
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


def _abrir_ubicacion_en_explorador(objetivo: Path) -> dict:
    """Abre el Explorador de Windows mostrando y seleccionando exactamente el archivo."""
    if os.name == "nt":
        ruta_win = os.path.normpath(str(objetivo))
        subprocess.Popen(f'explorer.exe /select,"{ruta_win}"')
        return {"ok": True, "archivo": objetivo.name, "ruta": ruta_win}
    return {
        "ok": False,
        "archivo": objetivo.name,
        "ruta": str(objetivo),
        "mensaje": "La apertura de ubicación en el explorador solo funciona en Windows.",
    }


@router.post("/archivos/abrir")
def abrir_en_word(ruta: str = Query(..., description="Ruta relativa dentro de documentos/")):
    """Abre el archivo .docx directamente en Microsoft Word en Windows."""
    objetivo = _resolver_ruta_segura(get_repo(), ruta)
    if os.name == "nt":
        os.startfile(str(objetivo))
        return {"ok": True, "archivo": objetivo.name}
    return {"ok": False, "mensaje": "La apertura directa en Word solo funciona en Windows."}


@router.post("/archivos/ubicar")
def ubicar_archivo(ruta: str = Query(..., description="Ruta relativa dentro de documentos/")):
    """Abre el Explorador de Windows apuntando directamente a la ubicación del archivo."""
    objetivo = _resolver_ruta_segura(get_repo(), ruta)
    return _abrir_ubicacion_en_explorador(objetivo)


@router.post("/indice/ubicar")
def ubicar_indice(libro: Optional[str] = Query(default=None)):
    """Abre el Explorador de Windows en la ubicación del Índice del Libro (sin sobrescribirlo si ya existe)."""
    repo = get_repo()
    cfg = repo.obtener_config()
    libro_obj = (libro or cfg.libro_actual).strip().upper()
    rel = ruta_relativa_indice_libro(libro_obj)
    objetivo = (repo.documentos_dir / rel).resolve()
    if not objetivo.exists():
        actas_libro = repo.listar_actas(libro=libro_obj)
        generar_indice_libro_docx(libro_obj, actas_libro, cfg, repo.documentos_dir)
    return _abrir_ubicacion_en_explorador(objetivo)
