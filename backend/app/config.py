"""Configuración de rutas locales y carpeta sincronizada con Google Drive.

Cada computadora tiene un archivo local (`local_settings.json`, no sincronizado en Git)
que únicamente indica en qué ruta local está montada la carpeta de Google Drive
de la escribanía. Todos los datos (personas, inmuebles, actas, configuración compartida)
y todos los documentos .docx generados se guardan dentro de esa carpeta de Drive.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
TEMPLATES_DIR = BACKEND_DIR / "templates"
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"
LOCAL_SETTINGS_FILE = BACKEND_DIR / "local_settings.json"


def _default_drive_dir() -> Path:
    """Por defecto usa una subcarpeta limpia dentro de la carpeta padre (Google Drive sincronizado)."""
    env_override = os.environ.get("ESCRIBANIA_DRIVE_DIR")
    if env_override:
        return Path(env_override)
    # Por defecto: <carpeta_padre_google_drive>/SISTEMA_ESCRIBANIA_DATOS
    return PROJECT_ROOT.parent / "SISTEMA_ESCRIBANIA_DATOS"


def get_drive_data_dir() -> Path:
    """Devuelve la carpeta raíz compartida en Google Drive para esta PC."""
    env_override = os.environ.get("ESCRIBANIA_DRIVE_DIR")
    if env_override:
        p = Path(env_override)
        p.mkdir(parents=True, exist_ok=True)
        return p

    if LOCAL_SETTINGS_FILE.exists():
        try:
            data = json.loads(LOCAL_SETTINGS_FILE.read_text(encoding="utf-8"))
            custom = (data.get("carpeta_datos_drive") or "").strip()
            if custom:
                p = Path(custom)
                p.mkdir(parents=True, exist_ok=True)
                return p
        except Exception:
            pass

    p = _default_drive_dir()
    p.mkdir(parents=True, exist_ok=True)
    return p


def set_drive_data_dir(nueva_ruta: str) -> Path:
    """Guarda la ruta local de Google Drive para esta PC."""
    p = Path(nueva_ruta.strip())
    p.mkdir(parents=True, exist_ok=True)
    LOCAL_SETTINGS_FILE.write_text(
        json.dumps({"carpeta_datos_drive": str(p)}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return p
