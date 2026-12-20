"""Adapter contract: probe, prepare, run, cancel and manifest, over an isolated subprocess."""

from __future__ import annotations

import hashlib
import json
import os
import signal
import subprocess
import tempfile
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

Progress = Callable[[float], None]


class AdapterError(Exception):
    """The model could not produce a result. The message is safe to show to the user."""


class AdapterUnavailable(AdapterError):
    """The model environment or its weights are missing."""


@dataclass(frozen=True)
class Weights:
    filename: str
    url: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True)
class ModelInfo:
    id: str
    name: str
    version: str
    purpose: str
    code_license: str
    weights_license: str
    runner: str
    weights: Weights | None
    limitations: tuple[str, ...] = ()


class ModelAdapter:
    info: ModelInfo

    def __init__(self, runners_dir: Path, models_dir: Path, device: str = "auto", threads: int = 4):
        self.runners_dir = runners_dir
        self.models_dir = models_dir
        self.device = device
        self.threads = threads
        self._process: subprocess.Popen | None = None
        self._last_run: dict = {}

    # --- Availability -----------------------------------------------------------------

    @property
    def python(self) -> Path:
        return self.runners_dir / ".venv" / "bin" / "python"

    @property
    def weights_path(self) -> Path | None:
        return self.models_dir / self.info.weights.filename if self.info.weights else None

    def probe(self) -> dict:
        """Cheap check with no model loading: is the environment there, are the weights there?"""
        environment_ready = self.python.exists()
        weights_ready = self.weights_path is None or (
            self.weights_path.exists() and self.weights_path.stat().st_size == self.info.weights.size_bytes
        )
        reason = None
        if not environment_ready:
            reason = "Falta el entorno de modelos. Ejecuta «make setup-models»."
        elif not weights_ready:
            reason = "Faltan los pesos del modelo. Descárgalos en Ajustes."
        return {
            "id": self.info.id,
            "name": self.info.name,
            "version": self.info.version,
            "purpose": self.info.purpose,
            "available": environment_ready and weights_ready,
            "environmentReady": environment_ready,
            "weightsReady": weights_ready,
            "reason": reason,
            "downloadBytes": self.info.weights.size_bytes if self.info.weights else 0,
            "weightsUrl": self.info.weights.url if self.info.weights else None,
            "sha256": self.info.weights.sha256 if self.info.weights else None,
            "codeLicense": self.info.code_license,
            "weightsLicense": self.info.weights_license,
            "limitations": list(self.info.limitations),
        }

    # --- Weights ----------------------------------------------------------------------

    def prepare(self, on_progress: Progress = lambda _: None) -> None:
        """Download the weights and verify their checksum. Only call after explicit user consent."""
        weights = self.info.weights
        if weights is None or self.probe()["weightsReady"]:
            return
        self.models_dir.mkdir(parents=True, exist_ok=True)
        partial = self.weights_path.with_suffix(".download")
        digest, received = hashlib.sha256(), 0
        request = urllib.request.Request(weights.url, headers={"User-Agent": "python-urllib"})
        try:
            with urllib.request.urlopen(request, timeout=60) as response, open(partial, "wb") as output:
                while block := response.read(1 << 20):
                    output.write(block)
                    digest.update(block)
                    received += len(block)
                    on_progress(min(0.99, received / weights.size_bytes))
            if digest.hexdigest() != weights.sha256:
                raise AdapterError("El archivo descargado no coincide con su checksum y se ha descartado.")
            partial.replace(self.weights_path)
        except OSError as error:
            raise AdapterError("La descarga falló. Comprueba la conexión y vuelve a intentarlo.") from error
        finally:
            partial.unlink(missing_ok=True)

    # --- Execution --------------------------------------------------------------------

    def run(self, request: dict, on_progress: Progress = lambda _: None) -> dict:
        status = self.probe()
        if not status["available"]:
            raise AdapterUnavailable(status["reason"])
        with tempfile.TemporaryDirectory(prefix="musiclens-") as folder:
            result_path = Path(folder) / "result.json"
            request_path = Path(folder) / "request.json"
            request_path.write_text(
                json.dumps(
                    {
                        **request,
                        "weights": str(self.weights_path) if self.weights_path else None,
                        "device": self.device,
                        "threads": self.threads,
                        "resultPath": str(result_path),
                    }
                )
            )
            errors = self._execute(request_path, Path(folder) / "stderr.log", on_progress)
            if not result_path.exists():
                raise AdapterError(f"{self.info.name} terminó sin resultado. {errors}".strip())
            result = json.loads(result_path.read_text())
        self._last_run = {key: result[key] for key in ("device", "seconds", "peakRssMb", "torch") if key in result}
        return result

    def _execute(self, request_path: Path, log_path: Path, on_progress: Progress) -> str:
        environment = {
            **os.environ,
            "OMP_NUM_THREADS": str(self.threads),
            "PYTORCH_ENABLE_MPS_FALLBACK": "1",
            "ORT_DISABLE_TELEMETRY": "1",
        }
        with open(log_path, "w+") as log:
            self._process = subprocess.Popen(
                [str(self.python), str(self.runners_dir / self.info.runner), str(request_path)],
                stdout=subprocess.PIPE,
                stderr=log,
                text=True,
                env=environment,
                cwd=str(self.runners_dir),
            )
            for line in self._process.stdout:
                progress = _parse_progress(line)
                if progress is not None:
                    on_progress(progress)
            self._process.wait()
            self._process = None
            log.seek(0)
            lines = [line for line in log.read().splitlines() if line.strip()]
        return lines[-1][:300] if lines else ""

    def cancel(self) -> None:
        if self._process and self._process.poll() is None:
            self._process.send_signal(signal.SIGTERM)

    def manifest(self, parameters: dict) -> dict:
        """Provenance stored next to every result."""
        return {
            "model": self.info.id,
            "name": self.info.name,
            "version": self.info.version,
            "weightsSha256": self.info.weights.sha256 if self.info.weights else None,
            "parameters": parameters,
            "limitations": list(self.info.limitations),
            **self._last_run,
        }


def _parse_progress(line: str) -> float | None:
    """Third-party code may print other text to stdout; only progress objects count."""
    if not line.startswith("{"):
        return None
    try:
        return float(json.loads(line)["progress"])
    except (ValueError, KeyError, TypeError):
        return None
