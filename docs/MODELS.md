# Modelos

Todos los modelos se instalaron, se descargaron y se ejecutaron en el Mac M5 (macOS 27.2, 16 GB). Las versiones están
fijadas en `packages/model-runners/pyproject.toml` y en su `uv.lock`, con el entorno limitado a darwin arm64.

- Pesos: los URL y los SHA-256 están en `musiclens_engine/adapters/registry.py`. Se descargan a
  `<datos>/models/` solo tras confirmar y se verifican antes de usarlos.
- Dispositivo: se usa MPS si supera una prueba numérica (convolución MPS frente a CPU, diferencia ≤ 1e-2; medido
  7,6e-7). Si no, CPU.

| Modelo | Versión | Uso | Pesos | Licencia código / pesos | Dispositivo |
|---|---|---|---|---|---|
| Demucs htdemucs | 4.1.0 | 4 stems | 84,1 MB, `8726e21a…` | MIT / MIT (entrenado con MUSDB18-HQ y datos internos de Meta) | MPS |
| Demucs htdemucs_6s | 4.1.0 | 6 stems (perfil profundo) | 55,0 MB, `34c22ccb…` | MIT / MIT | MPS |
| Beat This! final0 | 1.1.0 | Pulsos y downbeats | 81,1 MB, `8c328b45…` | MIT / MIT | MPS |
| Basic Pitch | 0.4.0 (ONNX) | Notas por stem | incluidos en el paquete | Apache-2.0 | CPU (ONNX Runtime) |
| YourMT3+ YPTF.MoE+Multi | mt3-infer 0.2.0 | Notas multiinstrumento de la mezcla | 561,5 MB, `ae38e415…` | Apache-2.0 + MIT / Apache-2.0; parte de los datos de entrenamiento es de uso no comercial | MPS |

Total de descarga: unos 782 MB.

## Decisiones y problemas encontrados

- **torch en ARM.** Sin limitar `environments`, uv resolvía torch 2.2.2 por las marcas x86. Al limitarlo a arm64
  instala torch 2.16.0 con MPS.
- **YourMT3+.** `mt3-infer` falla con transformers 4.46 o posterior (`model_parallel_utils`), así que se fijó
  transformers 4.45.1. Los pesos vienen del Space de Hugging Face de los autores. Si no hay notas, el mensaje es
  «YourMT3+ no detectó notas en la mezcla» y no se inventa nada.
- **Basic Pitch.** Se usa el modelo ONNX. Se excluyeron coremltools y tensorflow, que no hacen falta.
  - Telemetría de ONNX Runtime desactivada con `ORT_DISABLE_TELEMETRY=1` y `disable_telemetry_events()`.
  - Umbrales onset 0,6 y frame 0,4, nota mínima de 100 ms, y un filtro de armónicos propio
    (`transcription.clean_transcription`).
  - Con los umbrales por defecto el F1 medio era 0,627; con este ajuste, 0,802 (sobre los fixtures; ver aviso en
    TEST_REPORT).
- **All-In-One → Beat This!.** All-In-One depende de madmom y natten. No compilan de forma fiable en arm64 y los
  modelos de madmom son de uso no comercial. Beat This! cubre pulso y compás; la segmentación es propia.
- **Demucs** está archivado por Meta, pero la versión 4.1.0 funciona en MPS. El residuo de reconstrucción
  (original frente a suma de stems) se guarda en el manifest de cada análisis.
- **Percusión.** No se transcribe con Basic Pitch. Las notas de batería de YourMT3+ (canal 10) se adjuntan al stem de
  batería como fuente alternativa.

## Alternativas si falta un modelo

| Falta | Comportamiento |
|---|---|
| Beat This! | Pulsos de librosa. La regla de «pulso claro» decide si se muestran compases o segundos. |
| Demucs | Sin stems. La etapa queda `skipped` con su motivo y la transcripción usa la mezcla. |
| YourMT3+ | Basic Pitch sobre la mezcla, o sobre los stems si existen. |
| Todo | Análisis de features, armonía, estructura y actividad con algoritmos propios. Estado «Parcial». |

## Cómo se prueban

`make test-models` ejecuta `scripts/evaluate_models.py` sobre los fixtures sintéticos con ground truth y escribe
[model-evaluation.json](model-evaluation.json). Los resultados están en [TEST_REPORT.md](TEST_REPORT.md).

Fuentes:

- [Demucs](https://github.com/facebookresearch/demucs)
- [Beat This!](https://github.com/CPJKU/beat_this)
- [Basic Pitch](https://github.com/spotify/basic-pitch)
- [YourMT3](https://github.com/mimbres/YourMT3)
- [mt3-infer](https://pypi.org/project/mt3-infer/)
