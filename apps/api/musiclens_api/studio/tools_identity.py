"""MCP tool to suggest descriptive metadata for a project. Suggestions are never applied without the user."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from ..services import identity
from ..services.library import Song
from ..tools import UNTRUSTED, ProjectInput, Tool, ToolContext, ToolError, respond

Field_ = Literal["work_title", "artist", "composer", "album", "year", "version", "authorship", "notes",
                 "external_refs"]


class ProposeMetadataInput(ProjectInput):
    field: Field_ = Field(description="work_title, artist, composer, album, year, version, authorship (own | "
                                      "external | unknown), notes or external_refs ([{label, url}])")
    value: Any = Field(description="The proposed value, with the type the field expects")
    source: Literal["mentor-knowledge", "external-source", "inferred"] = Field(
        description="Where it comes from. It is shown to the user and never counts as confirmed.")
    reason: str = Field(min_length=3, max_length=300, description="Why you think so, in one sentence")
    confirm: bool = Field(False, description="True only after the user asked to leave the suggestion")


def propose_project_metadata(ctx: ToolContext, args: ProposeMetadataInput) -> dict:
    song = Song(ctx.session, args.projectId)
    try:
        value = identity.clean_value(args.field, args.value)
    except identity.IdentityError as error:
        raise ToolError(str(error)) from error
    if not args.confirm:
        return respond(song, {"saved": False, "preview": {"field": args.field, "value": value, "source": args.source}},
                       ["Sin guardar. Pide permiso y repite con confirm=true. Solo queda como propuesta."])
    try:
        proposal = identity.propose(ctx.session, song.project, args.field, value, args.source, args.reason)
    except identity.IdentityError as error:
        raise ToolError(str(error)) from error
    return respond(song, {"saved": True, "proposalId": proposal["id"], "status": "proposed"},
                   [UNTRUSTED, "Es una propuesta: el usuario debe aceptarla. Hasta entonces no es un dato confirmado "
                               "y no cambia ningún análisis."])


IDENTITY_TOOLS = [
    Tool("propose_project_metadata", "Suggest one descriptive field (work title, composer, album, year…) for the "
         "user to accept. Needs confirm=true; never changes confirmed data or any analysis.",
         ProposeMetadataInput, propose_project_metadata, "write"),
]
