"""Studio acceptance using the generated ABA project, without models or external clients."""

import base64

import pytest
from musiclens_api.database import session_scope
from musiclens_api.services import layers
from musiclens_api.services.library import Song
from musiclens_api.tools import ToolContext, ToolError, call_tool


def tool(name, **args):
    with session_scope() as session:
        return call_tool(ToolContext(session, None, None), name, args)


def test_partial_accept_revisions_and_reanalysis(song, api):
    pid = song["id"]
    root = f"projects/{pid}"
    track = next(t["key"] for t in api.get(root + "/tracks").json() if t["label"] == "bass")
    path = root + "/notes?track=" + track
    original = api.get(path).json()
    a, b, c = original[:3]

    def operation(op, n, **kw):
        return dict(op=op, domain="notes", trackKey=track, targets=[n["id"]], **kw)

    ops = [
        operation("transpose", a, semitones=12),
        operation("remove", b),
        operation("retime", c, start=c["start"], end=c["end"] + 0.2),
    ]
    draft = dict(title="Octava", author="mentor", operations=ops)
    args = dict(projectId=pid, draft=draft)
    assert tool("save_analysis_layer", **args, validateOnly=True)["changes"] == 3
    key = tool("save_analysis_layer", **args)["id"]
    headers = {"x-musiclens-layers": key + "@1"}
    assert api.get(path, headers=headers).json()[0]["pitch"] == a["pitch"] + 12
    assert len(api.get(path, headers=headers).json()) == len(original) - 1
    assert api.get(path).json() == original
    assert api.get(root + "/motifs", headers=headers).json() == []
    assert api.post(root + "/analyses/composition", headers=headers, json={"params": {}}).status_code == 200
    diff = root + "/studio/layers/" + key + "/1"
    assert len(api.get(diff).json()["changes"]) == 3
    accepted = api.post(diff, json={"indices": [1]}).json()
    assert accepted["origin"] == "user"
    inbox = api.get(root + "/studio").json()
    assert any(layer["id"] == accepted["id"] for layer in inbox["layers"])
    assert tool("compare_analysis_layers", projectId=pid, layerId=key, compareToLayerId=accepted["id"])["total"] == 2
    assert api.get(path, headers={"x-musiclens-layers": accepted["id"]}).json() == [a, *original[2:]]
    assert api.get(path).json() == original
    assert tool("save_analysis_layer", **args, layerId=key, expectedRevision=1)["revision"] == 2
    with pytest.raises(ToolError, match="Conflicto"):
        tool("save_analysis_layer", **args, layerId=key, expectedRevision=1)
    assert api.post(diff, json={"indices": [0]}).status_code == 409
    with session_scope() as session:
        s = Song(session, pid)
        assert layers.stale(s, dict(layers.revision(s, key), sourceRunId="prior"))
        with pytest.raises(ValueError):
            layers.resolve(s, "missing@1")


def test_audio_requires_private_receipt_and_ui_consent(song, api):
    pid = song["id"]
    params = dict(projectId=pid, clientId="test")
    assert tool("get_analysis_capabilities", **params)["client"]["audio"] is None
    clip = dict(**params, trackKey="original", start=0.1, end=0.35)
    with pytest.raises(ToolError):
        tool("get_musical_excerpt", **clip, format="audio")
    tool("get_analysis_capabilities", **params, capabilities={"audio": True})
    req = tool("get_musical_excerpt", **clip, format="audio")

    def collect():
        return tool("collect_audio_excerpt", projectId=pid, receipt=req["receipt"])

    assert not collect()["delivered"]
    path = f"projects/{pid}/studio"
    entry = api.get(path).json()["audio"][0]
    assert req["receipt"] not in str(entry)
    assert api.post(path + "/state/" + entry["id"], json={"status": "approved"}).is_success
    result = collect()
    assert not result["heard"] and base64.b64decode(result["base64"]).startswith(b"RIFF")
    with pytest.raises(ToolError):
        collect()
    assert base64.b64decode(tool("get_musical_excerpt", **clip, format="midi")["base64"]).startswith(b"MThd")


def test_scenes_without_audio_and_external_context(song, api):
    pid = song["id"]
    root = f"projects/{pid}"
    tracks = api.get(root + "/tracks").json()
    keys = [t["key"] for t in tracks if t["activeSource"]][:2]
    base = dict(projectId=pid, title="¿Qué aparece?", region=dict(start=1, end=3))
    for blocks in [
        [dict(type="CompositionTimeline"), dict(type="TextExplanation", text="Compara las entradas")],
        [dict(type="PianoRoll", trackKey=k) for k in keys] + [dict(type="AudioPlayer", trackKey=k) for k in keys],
    ]:
        result = tool("prepare_presentation", presentation=dict(base, interactive=dict(blocks=blocks)))
        assert result["status"] == "prepared" and not result["presented"]
        key = result["presentationId"]
        inbox = api.get(root + "/studio").json()
        assert any(s["id"] == key and s["canListen"] for s in inbox["scenes"])
        assert api.post(root + "/studio/state/" + key, json={"status": "opened"}).is_success
        assert tool("get_presentation_status", projectId=pid, presentationId=key)["status"] == "opened"
        assert api.post(f"presentations/{key}/save").is_success
        assert api.get(f"presentations/{key}").json()["saved"]
    for block in [dict(type="Script"), dict(type="PianoRoll", html="<x>"), dict(type="PianoRoll", trackKey="missing")]:
        assert not tool("validate_presentation", presentation=dict(base, interactive=dict(blocks=[block])))["valid"]
    before = api.get(root).json()
    data = tool(
        "save_analysis_layer",
        projectId=pid,
        draft=dict(
            title="Error",
            author="mentor",
            origin="external",
            operations=[
                dict(domain="externalContext", op="add", items=[dict(id="work", attributes={"artist": "incorrecto"})])
            ],
        ),
    )
    assert tool("compare_analysis_layers", projectId=pid, layerId=data["id"])["total"] == 1
    assert api.get(root).json() == before


def test_delay_and_bass(song):
    example = dict(notes=[dict(beat=i, duration=0.5, pitches=[p]) for i, p in enumerate([36, 48, 40, 52])])
    changed = tool("transform_musical_example", example=example, every=2, delay=0.35)
    assert len(changed["example"]["notes"]) == 2 and changed["variables"]["delay"] == 0.35
    assert tool(
        "validate_presentation",
        presentation=dict(
            projectId=song["id"],
            title="Hipótesis de eco",
            interactive=dict(
                example=changed["example"],
                variables=changed["variables"],
                blocks=[dict(type="PianoKeyboard", bind="bass", audition=True), dict(type="ABComparison")],
            ),
        ),
    )["valid"]


def test_semantic_projection_and_conflicting_references(song, api):
    pid = song["id"]
    root = f"projects/{pid}"
    tracks = api.get(root + "/tracks").json()
    key = next(t["key"] for t in tracks if t["activeSource"])
    harmony = api.get(root + "/chords").json()
    base = api.post(root + "/analyses/composition", json={"params": {}}).json()["data"]
    ops = [
        dict(op="relabel", domain="elements", targets=[base["elements"][0]["id"]], label="Pulso alternativo"),
        dict(op="relabel", domain="regions", targets=[base["regions"][0]["id"]], label="Preparación"),
        dict(
            op="add",
            domain="motifs",
            items=[
                dict(
                    id="new-idea",
                    trackKey=key,
                    pitches=[60, 64, 67],
                    rhythm=[1, 1],
                    occurrences=[dict(start=0, end=2), dict(start=3, end=5)],
                )
            ],
        ),
    ]
    if harmony["key"]:
        ops.append(dict(op="relabel", domain="key", targets=["global"], label="D minor"))
    data = tool("save_analysis_layer", projectId=pid, draft=dict(title="Alternativa", author="mentor", operations=ops))
    spec = data["id"] + "@1"
    headers = {"x-musiclens-layers": spec}
    after = api.post(root + "/analyses/composition", json={"params": {}}, headers=headers).json()["data"]
    assert after["elements"][0]["name"] == "Pulso alternativo"
    assert after["regions"][0]["name"] == "Preparación"
    if harmony["key"]:
        assert api.get(root + "/chords", headers=headers).json()["key"]["label"] == "D minor"
    assert api.get(root + "/motifs", headers=headers).json()[-1]["id"] == "new-idea"
    assert api.get(root + "/chords").json() == harmony
    assert api.get(root + "/tracks", headers={"x-musiclens-layers": spec + "," + spec}).status_code >= 400
    with pytest.raises(ToolError):
        tool(
            "save_analysis_layer",
            projectId=pid,
            draft=dict(title="Error", author="mentor", operations=ops, evidenceRefs=["bad-ref"]),
        )


def test_split_merge_and_malformed_operators():
    rows = [dict(id="n", start=0, end=2, pitch=65)]
    a = dict(id="a", start=0, end=1, pitch=65)
    b = dict(id="b", start=1, end=2, pitch=65)
    split = layers.Operation(domain="notes", trackKey="k", op="split", targets=["n"], items=[a, b])
    merge = layers.Operation(domain="notes", trackKey="k", op="merge", targets=["a", "b"], items=rows)
    assert len(layers.apply(rows, [split], 3, "notes", "k")) == 2
    assert layers.apply(rows, [split, merge], 3, "notes", "k")[0]["end"] == 2
    with pytest.raises(ValueError):
        layers.Operation(domain="notes", trackKey="k", op="transpose", targets=["a"])


def test_documented_scenes_and_component_catalog(song):
    import json
    import re
    from pathlib import Path

    manual = (Path(__file__).resolve().parents[3] / "docs" / "STUDIO.md").read_text()
    examples = re.findall(r"```json\n(.*?)\n```", manual, re.DOTALL)
    assert len(examples) >= 3
    for raw in examples:
        payload = json.loads(raw.replace("PROJECT", song["id"]))
        if "presentation" in payload:
            assert tool("validate_presentation", **payload)["valid"]
    catalog = tool("get_presentation_catalog")
    for component in catalog["components"].values():
        scene = dict(
            projectId=song["id"],
            title="Componente",
            interactive=dict(
                example=dict(notes=[dict(beat=0, duration=1, pitches=[60])]),
                blocks=[component["example"]],
            ),
        )
        assert tool("validate_presentation", presentation=scene)["valid"]
