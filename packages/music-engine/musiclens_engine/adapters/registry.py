"""Pinned models. Versions, hashes and sizes were checked by downloading and running each one."""

from __future__ import annotations

from pathlib import Path

from .base import ModelAdapter, ModelInfo, Weights

DEMUCS_URL = "https://dl.fbaipublicfiles.com/demucs/hybrid_transformer"


class Demucs(ModelAdapter):
    info = ModelInfo(
        id="demucs",
        name="Demucs v4 (htdemucs)",
        version="4.1.0",
        purpose="separation",
        code_license="MIT",
        weights_license="MIT (repositorio); entrenado con MUSDB18-HQ y datos internos",
        runner="run_demucs.py",
        weights=Weights(
            "htdemucs.th",
            f"{DEMUCS_URL}/955717e8-8726e21a.th",
            "8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4",
            84141911,
        ),
        limitations=(
            "Solo separa batería, bajo, voz y «otros».",
            "«Otros» agrupa todo lo demás; no es un sintetizador individual.",
            "Puede dejar restos de una fuente en otra.",
        ),
    )


class DemucsSixStems(ModelAdapter):
    info = ModelInfo(
        id="demucs-6s",
        name="Demucs v4 6 stems (experimental)",
        version="4.1.0",
        purpose="separation",
        code_license="MIT",
        weights_license="MIT (repositorio)",
        runner="run_demucs.py",
        weights=Weights(
            "htdemucs_6s.th",
            f"{DEMUCS_URL}/5c90dfd2-34c22ccb.th",
            "34c22ccb381c6f9fdbf324f04e1e2fe21aaaf293f5ded163a162697ff9a02ddd",
            54996327,
        ),
        limitations=(
            "Añade guitarra y piano, marcados como experimentales por sus autores.",
            "El stem de piano contiene artefactos frecuentes.",
        ),
    )


class BeatThis(ModelAdapter):
    info = ModelInfo(
        id="beat-this",
        name="Beat This! (final0)",
        version="1.1.0",
        purpose="beats",
        code_license="MIT",
        weights_license="MIT (repositorio)",
        runner="run_beat_this.py",
        weights=Weights(
            "beat_this_final0.ckpt",
            "https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/final0.ckpt",
            "8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331",
            81058141,
        ),
        limitations=("Resolución temporal de 20 ms.", "En música sin pulso puede proponer pulsos espurios."),
    )


class BasicPitch(ModelAdapter):
    info = ModelInfo(
        id="basic-pitch",
        name="Basic Pitch (ONNX)",
        version="0.4.0",
        purpose="transcription",
        code_license="Apache-2.0",
        weights_license="Apache-2.0",
        runner="run_basic_pitch.py",
        weights=None,  # the ONNX weights ship inside the package
        limitations=(
            "Pensado para un instrumento cada vez.",
            "Los armónicos pueden aparecer como notas.",
            "No transcribe percusión.",
        ),
    )


class YourMT3(ModelAdapter):
    info = ModelInfo(
        id="yourmt3",
        name="YourMT3+ (YPTF.MoE+Multi)",
        version="mt3-infer 0.2.0",
        purpose="transcription",
        code_license="Apache-2.0 (YourMT3) / MIT (mt3-infer)",
        weights_license="Apache-2.0; algunos datos de entrenamiento son de uso no comercial",
        runner="run_yourmt3.py",
        weights=Weights(
            "yourmt3.ckpt",
            "https://huggingface.co/spaces/mimbres/YourMT3/resolve/main/amt/logs/2024/"
            "mc13_256_g4_all_v7_mt3f_sqr_rms_moe_wf4_n8k2_silu_rope_rp_b36_nops/checkpoints/last.ckpt",
            "ae38e415c79efd5592dcb9b658cdb99ddb11d4c4e1eaa364cab04a052473fc25",
            561544628,
        ),
        limitations=(
            "Las etiquetas de instrumento son candidatas, no identificación fiable.",
            "No informa de confianza por nota.",
            "No produce audio aislado.",
        ),
    )


ADAPTERS: dict[str, type[ModelAdapter]] = {
    adapter.info.id: adapter for adapter in (BeatThis, Demucs, DemucsSixStems, BasicPitch, YourMT3)
}


def create_adapters(runners_dir: Path, models_dir: Path, device: str = "auto") -> dict[str, ModelAdapter]:
    return {name: adapter(runners_dir, models_dir, device) for name, adapter in ADAPTERS.items()}
