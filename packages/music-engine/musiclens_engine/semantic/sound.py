"""Compare the sound of two spans with signal descriptors, and say exactly what was measured.

The source matters: the mix mixes every element, a separated stem may carry leakage, a native track is the element.
"No measured change" only covers these descriptors (brightness, level, width, noisiness, bands).
"""

from __future__ import annotations

CENTROID_RATIO = 1.15
LEVEL_DB = 3.0
WIDTH_DB = 3.0
FLATNESS_RATIO = 1.5
BAND_DB = 4.0
SILENT_DB = -60.0  # below this the source barely sounds: its timbre cannot be compared

SOURCE_NOTES = {
    "mix": "Se mide la mezcla completa: un cambio puede venir de cualquier elemento.",
    "stem": "Se mide el stem separado: puede contener restos de otros instrumentos.",
    "native": "Se mide la pista original del elemento.",
}


def _ratio_change(name: str, a: float, b: float, threshold: float, up: str, down: str) -> dict | None:
    if not a or not b:
        return None
    ratio = b / a
    if ratio >= threshold:
        return {"descriptor": name, "from": a, "to": b, "text": up}
    if ratio <= 1 / threshold:
        return {"descriptor": name, "from": a, "to": b, "text": down}
    return None


def _delta_change(name: str, a: float | None, b: float | None, threshold: float, up: str, down: str) -> dict | None:
    if a is None or b is None or abs(b - a) < threshold:
        return None
    return {"descriptor": name, "from": a, "to": b, "text": up if b > a else down}


def compare_sound(a: dict, b: dict) -> list[dict]:
    """`a` and `b` are describe_sonority() results. Returns the descriptors that changed beyond their threshold."""
    ma, mb = a["measurements"], b["measurements"]
    changes = [
        _ratio_change("centroid", ma["centroidHz"], mb["centroidHz"], CENTROID_RATIO,
                      f"Más brillante: centroide {ma['centroidHz']} → {mb['centroidHz']} Hz",
                      f"Más oscuro: centroide {ma['centroidHz']} → {mb['centroidHz']} Hz"),
        _delta_change("level", ma["rmsDb"], mb["rmsDb"], LEVEL_DB,
                      f"Más fuerte: {ma['rmsDb']} → {mb['rmsDb']} dB", f"Más suave: {ma['rmsDb']} → {mb['rmsDb']} dB"),
        _delta_change("width", ma["sideToMidDb"], mb["sideToMidDb"], WIDTH_DB,
                      "Imagen estéreo más abierta", "Imagen estéreo más estrecha"),
        _ratio_change("flatness", ma["flatness"], mb["flatness"], FLATNESS_RATIO,
                      "Sonido más ruidoso o difuso", "Sonido más tonal o definido"),
    ]
    for band_a, band_b in zip(a.get("bands", []), b.get("bands", []), strict=False):
        change = _delta_change(f"band:{band_a['hz']}", band_a["db"], band_b["db"], BAND_DB,
                               f"Más energía hacia {band_a['hz']} Hz ({band_a['db']} → {band_b['db']} dB)",
                               f"Menos energía hacia {band_a['hz']} Hz ({band_a['db']} → {band_b['db']} dB)")
        changes.append(change)
    return [c for c in changes if c]


def silent_side(a: dict, b: dict) -> str | None:
    """Which span is too quiet to describe a timbre, if any."""
    for name, measured in (("A", a), ("B", b)):
        level = measured["measurements"].get("rmsDb")
        if level is not None and level < SILENT_DB:
            return f"En {name} la fuente casi no suena ({level} dB): su timbre no se puede comparar."
    return None


def verdict(changes: list[dict], silent: str | None = None) -> str:
    if silent:
        return f"Indeterminado. {silent}"
    if changes:
        return "Cambia de forma medible en: " + "; ".join(c["text"] for c in changes[:4]) + "."
    return ("Sin cambios medibles en brillo, nivel, anchura estéreo, ruido ni bandas. Eso no descarta cambios que "
            "estos descriptores no ven: timbre fino, articulación o efectos.")
