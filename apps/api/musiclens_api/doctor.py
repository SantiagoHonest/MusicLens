"""Environment diagnosis: `make doctor`."""

from __future__ import annotations

import platform
import subprocess

import httpx
import psutil
from musiclens_engine import audio
from musiclens_engine.adapters.registry import create_adapters

from .config import get_settings
from .services import storage

MPS_CHECK = """
import sys
sys.path.insert(0, ".")
import torch
from common import conv_smoke_test
if torch.backends.mps.is_available():
    print(f"MPS operativo, diferencia con CPU {conv_smoke_test(torch):.1e} (torch {torch.__version__})")
else:
    print(f"MPS no disponible; se usará CPU (torch {torch.__version__})")
"""


def show(ok: bool | None, label: str, detail: str) -> None:
    mark = {True: "✓", False: "✗", None: "–"}[ok]
    print(f" {mark} {label:<36} {detail}")


def main() -> None:
    settings = get_settings()
    settings.create_folders()
    print("MusicLens · diagnóstico\n")
    show(platform.machine() == "arm64", "Procesador", f"{platform.machine()} · macOS {platform.mac_ver()[0]}")
    memory = psutil.virtual_memory()
    show(memory.total >= 15e9, "Memoria", f"{memory.total / 1e9:.0f} GB, {memory.available / 1e9:.1f} GB disponibles")
    free = storage.free_megabytes()
    show(free > 5000, "Disco", f"{free / 1000:.0f} GB libres")
    show(True, "Datos", str(settings.data_dir))
    check_ffmpeg()
    check_models(settings)
    check_mps(settings)
    check_ollama(settings)


def check_ffmpeg() -> None:
    path = audio.ffmpeg_path()
    version = subprocess.run([path, "-version"], capture_output=True, text=True).stdout.split("\n")[0]
    show(bool(version), "FFmpeg", f"{version[:40]} · {path}")


def check_models(settings) -> None:
    for adapter in create_adapters(settings.runners_dir, settings.models_dir).values():
        status = adapter.probe()
        show(status["available"], status["name"], "listo" if status["available"] else status["reason"])


def check_mps(settings) -> None:
    python = settings.runners_dir / ".venv" / "bin" / "python"
    if not python.exists():
        show(None, "Aceleración (MPS)", "sin entorno de modelos")
        return
    result = subprocess.run([str(python), "-c", MPS_CHECK], capture_output=True, text=True, cwd=settings.runners_dir)
    show(result.returncode == 0, "Aceleración (MPS)", result.stdout.strip() or "PyTorch no arranca en este entorno")


def check_ollama(settings) -> None:
    try:
        tags = httpx.get(f"{settings.ollama_url}/api/tags", timeout=2, trust_env=False).json()["models"]
        show(True, "Ollama (opcional)", ", ".join(tag["name"] for tag in tags) or "en marcha, sin modelos")
    except (httpx.HTTPError, KeyError, ValueError):
        show(None, "Ollama (opcional)", "no está en marcha; el mentor local queda desactivado")


if __name__ == "__main__":
    main()
