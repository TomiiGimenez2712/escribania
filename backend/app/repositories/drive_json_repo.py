"""Repositorio basado en archivos JSON atómicos por registro dentro de Google Drive.

Ventajas clave para múltiples PCs sincronizadas con Google Drive (oficina, casa, ayuda):
- Cero riesgo de corrupción de base de datos (a diferencia de SQLite directo en Drive).
- Cada persona, inmueble y acta es un archivo pequeño independiente -> sin colisiones
  cuando dos personas cargan trámites distintos al mismo tiempo.
- Escrituras atómicas (archivo temporal + os.replace) para que Drive nunca suba archivos a medias.
- Lectura fresca directa desde disco: los cambios sincronizados desde otra PC aparecen al instante.
- Detección automática de copias de conflicto de Google Drive (ej: `*(1).json`).
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from backend.app.config import get_drive_data_dir, set_drive_data_dir
from backend.app.models.schemas import (
    Acta,
    ConfiguracionSistema,
    ExpedienteEscritura,
    FotocopiaRegistro,
    Inmueble,
    Persona,
)
from backend.app.repositories.base import RepositorioNotarial
from backend.app.services.argentine_utils import limpiar_dni


def _escritura_atomica_json(ruta: Path, payload: dict) -> None:
    """Escribe un JSON de forma atómica (temp + replace) para compatibilidad total con Google Drive."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(f".{uuid.uuid4().hex[:8]}.tmp")
    contenido = json.dumps(payload, ensure_ascii=False, indent=2, default=str)
    tmp.write_text(contenido, encoding="utf-8")
    os.replace(tmp, ruta)


def _leer_json_seguro(ruta: Path) -> Optional[dict]:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return None


def _normalizar_texto_clave(texto: Optional[str]) -> str:
    if not texto:
        return ""
    s = unicodedata.normalize("NFKD", texto.strip().lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _normalizar_direccion_clave(direccion: Optional[str]) -> str:
    s = _normalizar_texto_clave(direccion)
    return re.sub(r"^(?:calle|av|avda|avenida)\s+", "", s).strip()


def _normalizar_adrema_clave(adrema: Optional[str]) -> str:
    if not adrema:
        return ""
    return re.sub(r"[^a-z0-9]", "", adrema.strip().upper())


class DriveJsonRepository(RepositorioNotarial):
    def __init__(self, base_dir: Optional[Path] = None) -> None:
        self._base_override = base_dir

    @property
    def root(self) -> Path:
        p = self._base_override if self._base_override is not None else get_drive_data_dir()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def datos_dir(self) -> Path:
        p = self.root / "datos"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def documentos_dir(self) -> Path:
        p = self.root / "documentos"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def personas_dir(self) -> Path:
        p = self.datos_dir / "personas"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def inmuebles_dir(self) -> Path:
        p = self.datos_dir / "inmuebles"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def actas_dir(self) -> Path:
        p = self.datos_dir / "actas"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def fotocopias_dir(self) -> Path:
        p = self.datos_dir / "fotocopias"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def escrituras_dir(self) -> Path:
        p = self.datos_dir / "escrituras"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def config_file(self) -> Path:
        return self.datos_dir / "config.json"

    # --- CONFIGURACIÓN ---

    def obtener_config(self) -> ConfiguracionSistema:
        if self.config_file.exists():
            raw = _leer_json_seguro(self.config_file)
            if raw:
                cfg = ConfiguracionSistema.model_validate(raw)
                cfg.carpeta_datos_drive = str(self.root)
                return cfg
        cfg = ConfiguracionSistema(carpeta_datos_drive=str(self.root))
        self.guardar_config(cfg)
        return cfg

    def guardar_config(self, cfg: ConfiguracionSistema) -> ConfiguracionSistema:
        if cfg.carpeta_datos_drive and self._base_override is None:
            nueva = Path(cfg.carpeta_datos_drive.strip())
            if str(nueva) != str(self.root):
                set_drive_data_dir(str(nueva))
        cfg.carpeta_datos_drive = str(self.root)
        _escritura_atomica_json(self.config_file, cfg.model_dump(mode="json"))
        return cfg

    # --- PERSONAS ---

    def listar_personas(self, buscar: Optional[str] = None) -> List[Persona]:
        items: List[Persona] = []
        for f in self.personas_dir.glob("*.json"):
            if self._es_conflicto_drive(f.name):
                continue
            raw = _leer_json_seguro(f)
            if raw:
                try:
                    items.append(Persona.model_validate(raw))
                except Exception:
                    continue

        if buscar:
            q = buscar.strip().lower()
            q_dni = limpiar_dni(q)
            filtrados = []
            for p in items:
                blob = f"{p.apellido} {p.nombre} {p.dni} {p.cuil or ''} {p.domicilio}".lower()
                if q in blob or (q_dni and q_dni in limpiar_dni(p.dni)):
                    filtrados.append(p)
            items = filtrados

        items.sort(key=lambda p: (not p.es_frecuente, p.apellido.lower(), p.nombre.lower()))
        return items

    def obtener_persona(self, persona_id: str) -> Optional[Persona]:
        f = self.personas_dir / f"{persona_id}.json"
        if not f.exists():
            return None
        raw = _leer_json_seguro(f)
        return Persona.model_validate(raw) if raw else None

    def buscar_persona_por_dni(self, dni: str) -> Optional[Persona]:
        objetivo = limpiar_dni(dni)
        if not objetivo:
            return None
        for p in self.listar_personas():
            if limpiar_dni(p.dni) == objetivo:
                return p
        return None

    def guardar_persona(self, persona: Persona) -> Persona:
        f = self.personas_dir / f"{persona.id}.json"
        _escritura_atomica_json(f, persona.model_dump(mode="json"))
        return persona

    def eliminar_persona(self, persona_id: str) -> bool:
        f = self.personas_dir / f"{persona_id}.json"
        if f.exists():
            f.unlink()
            return True
        return False

    # --- INMUEBLES ---

    def listar_inmuebles(self, buscar: Optional[str] = None) -> List[Inmueble]:
        items: List[Inmueble] = []
        for f in self.inmuebles_dir.glob("*.json"):
            if self._es_conflicto_drive(f.name):
                continue
            raw = _leer_json_seguro(f)
            if raw:
                try:
                    items.append(Inmueble.model_validate(raw))
                except Exception:
                    continue

        if buscar:
            q = buscar.strip().lower()
            items = [
                i
                for i in items
                if q
                in f"{i.alias} {i.direccion} {i.localidad} {i.adrema or ''} {i.tipo_inmueble} {i.mensura_parcela or ''} {i.descripcion_ambientes or ''}".lower()
            ]

        items.sort(key=lambda i: (not i.es_frecuente, i.alias.lower()))
        return items

    def obtener_inmueble(self, inmueble_id: str) -> Optional[Inmueble]:
        f = self.inmuebles_dir / f"{inmueble_id}.json"
        if not f.exists():
            return None
        raw = _leer_json_seguro(f)
        return Inmueble.model_validate(raw) if raw else None

    def buscar_inmueble_existente(
        self,
        *,
        direccion: Optional[str] = None,
        localidad: Optional[str] = None,
        adrema: Optional[str] = None,
        mensura_parcela: Optional[str] = None,
        es_rural: bool = False,
        propietario_id: Optional[str] = None,
        hectareas: Optional[float] = None,
    ) -> Optional[Inmueble]:
        todos = self.listar_inmuebles()

        if es_rural:
            adr_obj = _normalizar_adrema_clave(adrema)
            if adr_obj:
                for i in todos:
                    if _normalizar_adrema_clave(i.adrema) == adr_obj:
                        return i

            mens_obj = _normalizar_texto_clave(mensura_parcela)
            if mens_obj:
                for i in todos:
                    if _normalizar_texto_clave(i.mensura_parcela) == mens_obj:
                        return i

            dir_obj = _normalizar_direccion_clave(direccion)
            if dir_obj:
                for i in todos:
                    if (
                        i.tipo_inmueble == "campo rural"
                        and _normalizar_direccion_clave(i.direccion) == dir_obj
                        and i.propietario_id == propietario_id
                        and i.hectareas == hectareas
                    ):
                        return i
            return None

        dir_obj = _normalizar_direccion_clave(direccion)
        if not dir_obj:
            return None
        loc_obj = _normalizar_texto_clave(localidad or "Santa Lucía")
        for i in todos:
            if i.tipo_inmueble == "campo rural":
                continue
            if (
                _normalizar_direccion_clave(i.direccion) == dir_obj
                and _normalizar_texto_clave(i.localidad or "Santa Lucía") == loc_obj
            ):
                return i
        return None

    def guardar_inmueble(self, inmueble: Inmueble) -> Inmueble:
        f = self.inmuebles_dir / f"{inmueble.id}.json"
        _escritura_atomica_json(f, inmueble.model_dump(mode="json"))
        return inmueble

    def eliminar_inmueble(self, inmueble_id: str) -> bool:
        f = self.inmuebles_dir / f"{inmueble_id}.json"
        if f.exists():
            f.unlink()
            return True
        return False

    # --- ACTAS ---

    def _ruta_acta(self, acta_id: str, anio: int) -> Path:
        return self.actas_dir / str(anio) / f"{acta_id}.json"

    def listar_actas(
        self,
        libro: Optional[str] = None,
        anio: Optional[int] = None,
        tipo: Optional[str] = None,
        buscar: Optional[str] = None,
    ) -> List[Acta]:
        items: List[Acta] = []
        patron = f"{anio}/*.json" if anio else "*/*.json"
        for f in self.actas_dir.glob(patron):
            if self._es_conflicto_drive(f.name):
                continue
            raw = _leer_json_seguro(f)
            if raw:
                try:
                    items.append(Acta.model_validate(raw))
                except Exception:
                    continue

        if libro:
            items = [a for a in items if a.libro.strip().upper() == libro.strip().upper()]
        if tipo:
            items = [a for a in items if a.tipo.value == tipo]
        if buscar:
            q = buscar.strip().lower()
            items = [
                a
                for a in items
                if q
                in f"{a.numero_acta} {a.resumen_otorgantes} {a.resumen_documento} {a.folio_actuacion}".lower()
            ]

        items.sort(key=lambda a: (a.fecha, a.numero_acta), reverse=True)
        return items

    def obtener_acta(self, acta_id: str) -> Optional[Acta]:
        for f in self.actas_dir.glob(f"*/{acta_id}.json"):
            raw = _leer_json_seguro(f)
            if raw:
                return Acta.model_validate(raw)
        return None

    def guardar_acta(self, acta: Acta) -> Acta:
        # Si cambió el año al editar, limpiamos la ubicación anterior
        for old in self.actas_dir.glob(f"*/{acta.id}.json"):
            if old.parent.name != str(acta.fecha.year):
                old.unlink()
        ruta = self._ruta_acta(acta.id, acta.fecha.year)
        _escritura_atomica_json(ruta, acta.model_dump(mode="json"))
        return acta

    def eliminar_acta(self, acta_id: str) -> bool:
        eliminado = False
        for f in self.actas_dir.glob(f"*/{acta_id}.json"):
            f.unlink()
            eliminado = True
        return eliminado

    def sugerir_proximo_correlativo(self, libro: Optional[str] = None) -> Dict[str, object]:
        """Calcula el próximo N° de Acta y Folio de Actuación desde los archivos sincronizados."""
        cfg = self.obtener_config()
        libro_obj = (libro or cfg.libro_actual).strip().upper()
        actas_libro = self.listar_actas(libro=libro_obj)

        max_acta_en_disco = max((a.numero_acta for a in actas_libro), default=0)
        proximo_acta = max(cfg.proximo_numero_acta, max_acta_en_disco + 1)

        # Sugerir próximo folio de actuación
        max_folio_num = cfg.ultimo_folio_actuacion_num
        for a in actas_libro:
            m = re.search(r"(\d+)$", a.folio_actuacion or "")
            if m:
                ult_3 = int(m.group(1)[-3:]) if len(m.group(1)) >= 3 else int(m.group(1))
                if ult_3 > max_folio_num:
                    max_folio_num = ult_3

        siguiente_folio_num = max_folio_num + 1
        folio_sugerido = f"{cfg.prefijo_folio_actuacion}{siguiente_folio_num:03d}"

        return {
            "libro": libro_obj,
            "proximo_numero_acta": proximo_acta,
            "folio_actuacion_sugerido": folio_sugerido,
            "total_actas_en_libro": len(actas_libro),
        }

    # --- FOTOCOPIAS ---

    def listar_fotocopias(self) -> List[FotocopiaRegistro]:
        items: List[FotocopiaRegistro] = []
        for f in self.fotocopias_dir.glob("*/*.json"):
            if self._es_conflicto_drive(f.name):
                continue
            raw = _leer_json_seguro(f)
            if raw:
                try:
                    items.append(FotocopiaRegistro.model_validate(raw))
                except Exception:
                    continue
        items.sort(key=lambda r: (r.fecha, r.creado_en), reverse=True)
        return items

    def guardar_fotocopia(self, reg: FotocopiaRegistro) -> FotocopiaRegistro:
        ruta = self.fotocopias_dir / str(reg.fecha.year) / f"{reg.id}.json"
        _escritura_atomica_json(ruta, reg.model_dump(mode="json"))
        return reg

    # --- ESCRITURAS / PROTOCOLO (FASE 2) ---

    def _ruta_escritura(self, escritura_id: str, anio: int) -> Path:
        return self.escrituras_dir / str(anio) / f"{escritura_id}.json"

    def listar_escrituras(
        self,
        anio: Optional[int] = None,
        tipo: Optional[str] = None,
        estado: Optional[str] = None,
        buscar: Optional[str] = None,
    ) -> List[ExpedienteEscritura]:
        items: List[ExpedienteEscritura] = []
        patron = f"{anio}/*.json" if anio else "*/*.json"
        for f in self.escrituras_dir.glob(patron):
            if self._es_conflicto_drive(f.name):
                continue
            raw = _leer_json_seguro(f)
            if raw:
                try:
                    items.append(ExpedienteEscritura.model_validate(raw))
                except Exception:
                    continue

        if tipo:
            items = [e for e in items if e.tipo.value == tipo]
        if estado:
            items = [e for e in items if e.estado.value == estado]
        if buscar:
            q = buscar.strip().lower()
            filtrados = []
            for e in items:
                exp_inv = e.datos_invico.numero_expediente if e.datos_invico else ""
                adrema = e.datos_inmueble.adrema if e.datos_inmueble else ""
                loc = e.datos_inmueble.localidad if e.datos_inmueble else ""
                blob = (
                    f"{e.numero_escritura or ''} {e.resumen_otorgante} {e.resumen_a_favor_de} "
                    f"{e.resumen_objeto} {exp_inv} {adrema or ''} {loc or ''} {e.notas_internas or ''}"
                ).lower()
                if q in blob:
                    filtrados.append(e)
            items = filtrados

        items.sort(
            key=lambda e: (
                e.anio_protocolo,
                e.numero_escritura or 0,
                e.actualizado_en,
            ),
            reverse=True,
        )
        return items

    def obtener_escritura(self, escritura_id: str) -> Optional[ExpedienteEscritura]:
        for f in self.escrituras_dir.glob(f"*/{escritura_id}.json"):
            raw = _leer_json_seguro(f)
            if raw:
                return ExpedienteEscritura.model_validate(raw)
        return None

    def guardar_escritura(self, exp: ExpedienteEscritura) -> ExpedienteEscritura:
        for old in self.escrituras_dir.glob(f"*/{exp.id}.json"):
            if old.parent.name != str(exp.anio_protocolo):
                old.unlink()
        ruta = self._ruta_escritura(exp.id, exp.anio_protocolo)
        _escritura_atomica_json(ruta, exp.model_dump(mode="json"))
        return exp

    def eliminar_escritura(self, escritura_id: str) -> bool:
        eliminado = False
        for f in self.escrituras_dir.glob(f"*/{escritura_id}.json"):
            f.unlink()
            eliminado = True
        return eliminado

    def sugerir_proximo_correlativo_protocolo(self, anio: Optional[int] = None) -> Dict[str, object]:
        cfg = self.obtener_config()
        anio_obj = int(anio or cfg.anio_protocolo_actual)
        exps = self.listar_escrituras(anio=anio_obj)
        max_num = max((e.numero_escritura or 0 for e in exps), default=0)
        base_cfg = cfg.proximo_numero_escritura if anio_obj == cfg.anio_protocolo_actual else 1
        proximo = max(base_cfg, max_num + 1)
        return {
            "anio_protocolo": anio_obj,
            "proximo_numero_escritura": proximo,
            "total_escrituras_anio": len(exps),
        }

    # --- ESTADO SINCRONIZACIÓN GOOGLE DRIVE ---

    @staticmethod
    def _es_conflicto_drive(nombre: str) -> bool:
        return bool(re.search(r"\(\d+\)\.json$|conflict.*\.json$", nombre, re.IGNORECASE))

    def estado_sincronizacion(self) -> Dict[str, object]:
        conflictos: List[str] = []
        ultimo_cambio: Optional[float] = None
        for f in self.datos_dir.rglob("*.json"):
            if self._es_conflicto_drive(f.name):
                conflictos.append(str(f.relative_to(self.datos_dir)))
            mtime = f.stat().st_mtime
            if ultimo_cambio is None or mtime > ultimo_cambio:
                ultimo_cambio = mtime

        return {
            "carpeta_activa": str(self.root),
            "carpeta_existe": self.root.exists(),
            "ultima_actualizacion": datetime.fromtimestamp(ultimo_cambio).isoformat()
            if ultimo_cambio
            else None,
            "conflictos_drive": conflictos,
            "cantidad_personas": len(list(self.personas_dir.glob("*.json"))),
            "cantidad_inmuebles": len(list(self.inmuebles_dir.glob("*.json"))),
            "cantidad_actas": len(list(self.actas_dir.glob("*/*.json"))),
            "cantidad_escrituras": len(list(self.escrituras_dir.glob("*/*.json"))),
        }
