"""MCP tools for the semantic reading: elements, regions, ideas, coexistence, material and sound.

They read the same analyzers as the interface, so the mentor and the user see the same figures. Element, region and
idea ids (el-n, region-n, idea-n) can be used in a presentation's `view` to show the reading on the map.
"""

from __future__ import annotations

from pydantic import Field

from ..tools import ProjectInput, Seconds, Tool, ToolContext
from .tools_query import OptionalRange, _analyze, wrap

MAX_APPEARANCES = 12


class MaterialInput(OptionalRange):
    element: str | None = Field(None, max_length=12, description="Element id (el-n) from get_composition_map")


class SoundInput(ProjectInput):
    a: tuple[Seconds, Seconds]
    b: tuple[Seconds, Seconds]
    element: str | None = Field(None, max_length=12, description="Element id; omit to measure the mix")


def _element_summary(element: dict) -> dict:
    return {
        "id": element["id"], "name": element["name"], "nameSource": element["nameSource"],
        "certainty": element["certainty"], "provisional": element["provisional"], "visibility": element["visibility"],
        "representations": [{"key": r["key"], "origin": r["origin"], "role": r["role"]} for r in element["representations"]],
        "groupReasons": element["groupReasons"], "functions": [f["id"] for f in element["functions"]],
        "register": element["register"], "audio": element["audioKind"],
        "appearances": [[a["start"], a["end"]] for a in element["appearances"][:MAX_APPEARANCES]],
        "appearanceCount": len(element["appearances"]),
    }


def get_composition_map(ctx: ToolContext, args: ProjectInput) -> dict:
    data = _analyze(ctx, args.projectId, "composition", {})["data"]
    return wrap(ctx, args.projectId, {
        "meter": data["meter"], "key": data["key"],
        "elements": [_element_summary(e) for e in data["elements"] if e["visibility"] != "hidden"],
        "relations": data["relations"], "suggestions": data["suggestions"], "conflicts": data["conflicts"],
        "absentSources": data["absentSources"],
        "regions": [{k: r[k] for k in ("id", "letter", "variant", "name", "nameKind", "start", "end", "long",
                                        "elements", "changes")} for r in data["regions"]],
        "ideas": [{"id": i["id"], "label": i["label"], "intervals": i["intervals"], "elements": i["elements"],
                   "appearances": [[a["start"], a["end"], a["element"], a["kind"]] for a in i["appearances"]]}
                  for i in data["ideas"]],
        "events": [e for e in data["events"] if e["significance"] == "major"],
        "limitations": data["limitations"],
    })


def analyze_coexistence(ctx: ToolContext, args: OptionalRange) -> dict:
    params = {"start": args.start, "end": args.end}
    return wrap(ctx, args.projectId, _analyze(ctx, args.projectId, "composition-vertical", params)["data"])


def analyze_material(ctx: ToolContext, args: MaterialInput) -> dict:
    data = _analyze(ctx, args.projectId, "composition-language",
                    {"start": args.start, "end": args.end, "element": args.element})["data"]
    # Real notes stay in the interface; the mentor gets their shape and whether each appearance keeps it.
    ideas = [{**i, "appearances": [{k: a[k] for k in ("start", "end", "element", "kind", "intervals", "keepsShape",
                                                      "notesFrom")} for a in i["appearances"]]} for i in data["ideas"]]
    return wrap(ctx, args.projectId, {**data, "ideas": ideas})


def compare_sound(ctx: ToolContext, args: SoundInput) -> dict:
    params = {"aStart": args.a[0], "aEnd": args.a[1], "bStart": args.b[0], "bEnd": args.b[1], "element": args.element}
    return wrap(ctx, args.projectId, _analyze(ctx, args.projectId, "composition-sound", params)["data"])


COMPOSITION_TOOLS = [
    Tool("get_composition_map",
         "Musical elements (not tracks), regions, ideas and significant events, with certainty and reasons. "
         "Ids can be used in present_analysis view.", ProjectInput, get_composition_map),
    Tool("analyze_coexistence",
         "How elements coexist in a span: register, activity, turns, motion and figure/ground (interpretation).",
         OptionalRange, analyze_coexistence),
    Tool("analyze_material",
         "Pitch classes by count, duration, accent and phrase end; key per region; harmony blocks that never cross "
         "undetected stretches; idea appearances with their real intervals.", MaterialInput, analyze_material),
    Tool("compare_sound",
         "Sound character of the mix or of one element's own audio in two spans. Says which source was measured.",
         SoundInput, compare_sound),
]
