"""Download model weights from the terminal, asking first. The app offers the same in Ajustes."""

import sys

from musiclens_api.config import get_settings
from musiclens_engine.adapters.registry import create_adapters

DEFAULT = ("beat-this", "demucs", "yourmt3")


def main() -> int:
    settings = get_settings()
    settings.create_folders()
    adapters = create_adapters(settings.runners_dir, settings.models_dir)
    chosen = [name for name in sys.argv[1:] if name != "--yes"] or DEFAULT
    missing = [adapters[name] for name in chosen if not adapters[name].probe()["weightsReady"]]
    if not missing:
        print("Todos los pesos están descargados.")
        return 0
    for adapter in missing:
        weights = adapter.info.weights
        print(
            f"- {adapter.info.name}: {weights.size_bytes / 1e6:.0f} MB · {adapter.info.weights_license}\n  {weights.url}"
        )
    if "--yes" not in sys.argv and input("\n¿Descargar estos pesos? [s/N] ").strip().lower() not in (
        "s",
        "si",
        "sí",
        "y",
    ):
        return 1
    for adapter in missing:
        adapter.prepare(lambda value, name=adapter.info.name: print(f"\r{name}: {value:.0%}", end="", flush=True))
        print(f"\r{adapter.info.name}: verificado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
