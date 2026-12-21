"""Lanzador de aplicación de escritorio nativa para Windows (sin navegador ni consola negra).

Inicia el servidor local FastAPI en un hilo en segundo plano y abre una ventana
de programa nativa (usando Edge WebView2 mediante pywebview). Al cerrar la ventana,
el servidor se detiene automáticamente sin dejar procesos abiertos.
"""

from __future__ import annotations

import ctypes
import os
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
from pathlib import Path

# Asegurar que la raíz del proyecto esté en sys.path (necesario al ejecutar con pythonw.exe)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Bajo pythonw.exe (sin consola), sys.stdout y sys.stderr son None y hacen fallar a uvicorn/logging.
# Los redirigimos a un archivo de log local para evitar el crash y facilitar diagnóstico.
LOG_FILE = PROJECT_ROOT / "backend" / "escritorio.log"
if sys.stdout is None or sys.stderr is None:
    try:
        _log_stream = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = _log_stream
        if sys.stderr is None:
            sys.stderr = _log_stream
    except Exception:
        _devnull = open(os.devnull, "w", encoding="utf-8")
        if sys.stdout is None:
            sys.stdout = _devnull
        if sys.stderr is None:
            sys.stderr = _devnull

import uvicorn

from backend.app.main import app


def _buscar_puerto_libre(puerto_preferido: int = 8745) -> int:
    for puerto in [puerto_preferido] + list(range(8746, 8790)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", puerto))
                return puerto
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _esperar_servidor(url_salud: str, timeout_seg: float = 12.0) -> bool:
    inicio = time.time()
    while time.time() - inicio < timeout_seg:
        try:
            with urllib.request.urlopen(url_salud, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.15)
    return False


def _abrir_fallback_app_edge(url: str) -> None:
    """Si pywebview no pudiera abrirse en alguna PC antigua, abre Edge/Chrome en modo app (sin pestañas)."""
    candidatos = [
        Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe",
    ]
    for exe in candidatos:
        if exe.is_file():
            proc = subprocess.Popen([str(exe), f"--app={url}", "--window-size=1320,860"])
            proc.wait()
            return
    os.startfile(url)


def _mostrar_error_windows(mensaje: str) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(
            0,
            mensaje,
            "Escribanía López — Error al iniciar",
            0x10,  # MB_ICONERROR
        )
    except Exception:
        pass


def main() -> None:
    # Identificador propio de la app en Windows para que la barra de tareas use nuestro ícono
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("EscribaniaLopez.GestionNotarial.1")
    except Exception:
        pass

    puerto = _buscar_puerto_libre(8745)
    base_url = f"http://127.0.0.1:{puerto}"
    index_dist = PROJECT_ROOT / "frontend" / "dist" / "index.html"
    version_ui = int(index_dist.stat().st_mtime) if index_dist.is_file() else int(time.time())
    url = f"{base_url}/?v={version_ui}"

    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=puerto,
        log_config=None,
        access_log=False,
    )
    server = uvicorn.Server(config)
    hilo_srv = threading.Thread(target=server.run, daemon=True)
    hilo_srv.start()

    if not _esperar_servidor(f"{base_url}/api/salud"):
        _mostrar_error_windows(
            f"El servidor local no respondió a tiempo.\nRevise el archivo de registro: {LOG_FILE}"
        )
        return

    try:
        import webview

        icono_path = PROJECT_ROOT / "assets" / "icono_escribania_v2.ico"
        cache_dir = PROJECT_ROOT / "backend" / ".webview_cache"
        cache_dir.mkdir(parents=True, exist_ok=True)

        webview.create_window(
            title="Escribanía López — Sistema de Gestión Notarial",
            url=url,
            width=1320,
            height=860,
            min_size=(1024, 680),
            resizable=True,
            text_select=True,
        )
        webview.settings["ALLOW_DOWNLOADS"] = True

        kwargs = {
            "gui": "edgechromium",
            "private_mode": False,
            "storage_path": str(cache_dir),
        }
        if icono_path.exists():
            kwargs["icon"] = str(icono_path)

        webview.start(**kwargs)
    except Exception as exc:
        print(f"[AVISO] pywebview no pudo abrirse ({exc}), usando modo app de Edge...")
        traceback.print_exc()
        _abrir_fallback_app_edge(url)
    finally:
        server.should_exit = True
        hilo_srv.join(timeout=2.0)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        detalle = traceback.format_exc()
        try:
            LOG_FILE.write_text(detalle, encoding="utf-8")
        except Exception:
            pass
        _mostrar_error_windows(
            f"Ocurrió un error inesperado al iniciar el programa.\n\nDetalle guardado en:\n{LOG_FILE}"
        )
