"""Interfaces abstractas del repositorio para mantener el sistema escalable.

Hoy se implementa con `DriveJsonRepository` (archivos JSON atómicos por registro
sincronizables 100% seguros por Google Drive). En el futuro puede reemplazarse por
PostgreSQL o Supabase sin modificar ni routers ni lógica de negocio.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List, Optional

from backend.app.models.schemas import (
    Acta,
    ConfiguracionSistema,
    ExpedienteEscritura,
    FotocopiaRegistro,
    Inmueble,
    Persona,
)


class RepositorioNotarial(ABC):
    # Configuración
    @abstractmethod
    def obtener_config(self) -> ConfiguracionSistema: ...

    @abstractmethod
    def guardar_config(self, cfg: ConfiguracionSistema) -> ConfiguracionSistema: ...

    # Personas
    @abstractmethod
    def listar_personas(self, buscar: Optional[str] = None) -> List[Persona]: ...

    @abstractmethod
    def obtener_persona(self, persona_id: str) -> Optional[Persona]: ...

    @abstractmethod
    def buscar_persona_por_dni(self, dni: str) -> Optional[Persona]: ...

    @abstractmethod
    def guardar_persona(self, persona: Persona) -> Persona: ...

    @abstractmethod
    def eliminar_persona(self, persona_id: str) -> bool: ...

    # Inmuebles
    @abstractmethod
    def listar_inmuebles(self, buscar: Optional[str] = None) -> List[Inmueble]: ...

    @abstractmethod
    def obtener_inmueble(self, inmueble_id: str) -> Optional[Inmueble]: ...

    @abstractmethod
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
    ) -> Optional[Inmueble]: ...

    @abstractmethod
    def guardar_inmueble(self, inmueble: Inmueble) -> Inmueble: ...

    @abstractmethod
    def eliminar_inmueble(self, inmueble_id: str) -> bool: ...

    # Actas
    @abstractmethod
    def listar_actas(
        self,
        libro: Optional[str] = None,
        anio: Optional[int] = None,
        tipo: Optional[str] = None,
        buscar: Optional[str] = None,
    ) -> List[Acta]: ...

    @abstractmethod
    def obtener_acta(self, acta_id: str) -> Optional[Acta]: ...

    @abstractmethod
    def guardar_acta(self, acta: Acta) -> Acta: ...

    @abstractmethod
    def eliminar_acta(self, acta_id: str) -> bool: ...

    @abstractmethod
    def sugerir_proximo_correlativo(self, libro: Optional[str] = None) -> Dict[str, object]: ...

    # Fotocopias
    @abstractmethod
    def listar_fotocopias(self) -> List[FotocopiaRegistro]: ...

    @abstractmethod
    def guardar_fotocopia(self, reg: FotocopiaRegistro) -> FotocopiaRegistro: ...

    # Escrituras / Protocolo (Fase 2)
    @abstractmethod
    def listar_escrituras(
        self,
        anio: Optional[int] = None,
        tipo: Optional[str] = None,
        estado: Optional[str] = None,
        buscar: Optional[str] = None,
    ) -> List[ExpedienteEscritura]: ...

    @abstractmethod
    def obtener_escritura(self, escritura_id: str) -> Optional[ExpedienteEscritura]: ...

    @abstractmethod
    def guardar_escritura(self, exp: ExpedienteEscritura) -> ExpedienteEscritura: ...

    @abstractmethod
    def eliminar_escritura(self, escritura_id: str) -> bool: ...

    @abstractmethod
    def sugerir_proximo_correlativo_protocolo(self, anio: Optional[int] = None) -> Dict[str, object]: ...

    # Estado sincronización Drive
    @abstractmethod
    def estado_sincronizacion(self) -> Dict[str, object]: ...
