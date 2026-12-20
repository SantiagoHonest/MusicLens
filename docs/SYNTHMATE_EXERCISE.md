# Contrato `SynthMateExercise v1`

Formato JSON de los ejercicios que genera MusicLens. **No se ha verificado contra el esquema real de SynthMate**: no
se inspeccionó ni se modificó su repositorio. Es una propuesta autocontenida que un importador de SynthMate podría
adoptar.

## Principios

- **Material original.** La progresión sale de patrones de grados genéricos. Además, se elige una tónica distinta
  de la de la canción y se evitan acordes de igual nombre siempre que sea posible.
- **Qué toma de la canción.** Solo el tempo (limitado a 60–140) y el modo (mayor o menor). Así lo declara
  `sourceRefs[].uses`.
- **Generación.** Es determinista con semilla y solo usa reglas, sin modelos.

## Campos

| Campo | Tipo | Descripción |
|---|---|---|
| `schema` | `"SynthMateExercise"` | Identificador |
| `version` | `1` | Versión del contrato |
| `technique` | `layering` \| `motif` \| `pulse` \| `voice_leading` | Técnica practicada |
| `title`, `objective` | string | En español |
| `instructions` | string[] | Pasos en orden |
| `tempo` | number | PPM |
| `beatsPerBar` | number | Siempre 4 en v1 |
| `key` | string | Tónica y modo, p. ej. `"F menor"` |
| `progression` | string[] | Un acorde por compás, en notación de cifrado (`Fm`, `Db`, `Bbmaj7`, `Am/G`) |
| `structure` | `{label, bars}[]` | En v1: A (4) y A′ (4) |
| `layers` | `{role, pattern}[]` | La última capa entra en A′ cuando hay más de dos |
| `layers[].role` | base \| colchon \| pulso \| melodia \| teclas | Función musical |
| `pattern.steps` | number[] | Corcheas del compás (0–7) en las que empieza una nota |
| `pattern.lengthSteps` | number | Duración en corcheas |
| `pattern.register` | number | Nota MIDI de referencia del registro |
| `pattern.cell` | `"chord"` \| number[] | Acorde completo, o índices de notas del acorde desde la más grave |
| `sourceRefs` | `{projectId, runId, start, end, uses}[]` | Procedencia |
| `originality` | string | Declaración de originalidad |

## Ejemplo real

Generado a partir de *Estudio A B A′* (D menor, 111 ppm):

```json
{
  "schema": "SynthMateExercise", "version": 1, "technique": "layering",
  "title": "Construir por capas", "tempo": 111, "beatsPerBar": 4, "key": "F menor",
  "progression": ["Fm", "Db", "Ab", "Eb"],
  "structure": [{ "label": "A", "bars": 4 }, { "label": "A'", "bars": 4 }],
  "layers": [
    { "role": "colchon", "pattern": { "steps": [0], "lengthSteps": 8, "register": 57, "cell": "chord" } },
    { "role": "base", "pattern": { "steps": [0, 5], "lengthSteps": 3, "register": 36, "cell": [0] } },
    { "role": "pulso", "pattern": { "steps": [0, 1, 2, 3, 4, 5, 6, 7], "lengthSteps": 1, "register": 69, "cell": [0, 2, 3, 2] } }
  ],
  "sourceRefs": [{ "projectId": "…", "runId": "…", "start": 0, "end": 35, "uses": ["tempo", "mode"] }],
  "originality": "Material generado por reglas. No contiene notas de la canción analizada."
}
```

`GET /api/v1/exercises/{id}/midi` devuelve el mismo ejercicio como MIDI, una pista por capa, con los programas GM:

| Capa | Programa GM |
|---|---|
| colchón | 89 |
| teclas | 4 |
| base | 33 |
| pulso | 11 |
| melodía | 81 |
