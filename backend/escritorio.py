"""Lanzador de aplicación de escritorio nativa para Windows (sin navegador ni consola negra).

Inicia el servidor local FastAPI en un hilo en segundo plano y abre una ventana
de programa nativa (usando Edge WebView2 mediante pywebview). Al cerrar la ventana,
el servidor se detiene automáticamente sin dejar procesos abiertos.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

# Asegurar que la raíz del proyecto esté en sys.path (necesario al ejecutar con pythonw.exe)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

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


def main() -> None:
    puerto = _buscar_puerto_libre(8745)
    url = f"http://127.0.0.1:{puerto}"

    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=puerto,
        log_level="warning",
        access_log=False,
    )
    server = uvicorn.Server(config)
    hilo_srv = threading.Thread(target=server.run, daemon=True)
    hilo_srv.start()

    _esperar_servidor(f"{url}/api/salud")

    try:
        import webview

        icono_path = PROJECT_ROOT / "assets" / "escribania.ico"
        ventana = webview.create_window(
            title="Escribanía López — Sistema de Gestión Notarial",
            url=url,
            width=1320,
            height=860,
            min_size=(1024, 680),
            resizable=True,
            text_select=True,
        )
        # Habilitar descargas de archivos .docx dentro de WebView2
        webview.settings["ALLOW_DOWNLOADS"] = True
        kwargs = {"gui": "edgechromium"}
        if icono_path.exists():
            kwargs["icon"] = str(icono_path)
        webview.start(**kwargs)
    except Exception:
        _abrir_fallback_app_edge(url)
    finally:
        server.should_exit = True
        hilo_srv.join(timeout=2.0)


if __name__ == "__main__":
    main()
