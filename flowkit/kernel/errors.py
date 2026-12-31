"""The error every kernel failure is reported with, and the stable list of its codes."""

from __future__ import annotations

from types import MappingProxyType
from typing import Mapping

CODES: Mapping[str, str] = MappingProxyType({
    # Input and output
    "file_error": "A file or folder could not be accessed.",
    "file_too_large": "A file exceeds the size limit.",
    "invalid_path": "A path is malformed, leaves its owner, or crosses a symbolic link.",
    "invalid_utf8": "A text file is not UTF-8.",
    "invalid_yaml": "YAML is malformed or outside the supported dialect.",
    "missing_file": "A file or folder does not exist.",
    "already_exists": "A file that must be new already exists.",
    "edit_failed": "A YAML file cannot be edited without changing unrelated content.",
    # Values and contracts
    "invalid_value": "A value has the wrong form.",
    "invalid_fields": "A mapping has unknown or missing fields.",
    "invalid_name": "A name does not match the allowed pattern.",
    "invalid_version": "A version or version requirement is malformed.",
    "invalid_reference": "An extension reference is malformed.",
    "invalid_schema": "A JSON Schema is invalid or refers outside itself.",
    "invalid_contract": "A contract file breaks the rules of its form.",
    "schema_validation": "A value does not match its contract.",
    # Extensions
    "invalid_manifest": "extension.yaml breaks the format rules.",
    "invalid_assembly": "An assembly declaration is malformed.",
    "unknown_assembly": "An assembly reference names nothing.",
    "assembly_cycle": "Assemblies refer to each other in a cycle.",
    "assembly_limit": "Assembly references exceed the expansion limits.",
    "invalid_use": "A skill route is malformed.",
    "invalid_handler": "An operation handler is not a Python file of the extension.",
    "invalid_extension": "An extension folder cannot be read as an extension.",
    "extension_integrity": "The per-user extension store holds unexpected content.",
    "extension_not_installed": "The requested extension version is not installed.",
    "version_conflict": "The same version is installed with different content.",
    "version_required": "Several versions are installed and none was chosen.",
    "reserved_id": "The id belongs to the bundled Core.",
    "core_incompatible": "The extension needs another version of Core.",
    "unsupported_source": "No source kind understands this extension source.",
    "source_failed": "An extension source could not be fetched.",
    "source_mismatch": "A source provides another extension or version than expected.",
    "sync_failed": "Some extensions of the project could not be restored.",
    # Approvals
    "human_required": "The command must be run by a person in an interactive terminal.",
    "invalid_approvals": "The approval storage is unsafe or damaged.",
    "project_not_approved": "The project has not been approved on this machine.",
    "path_not_approved": "A configured path outside the project has not been approved.",
    # Projects and instances
    "project_not_found": "No flowkit.yaml at the selected location.",
    "already_initialized": "The folder is already a FlowKit project.",
    "invalid_project": "flowkit.yaml breaks the format rules.",
    "invalid_instance": "instance.yaml breaks the format rules or does not fit its extension.",
    "invalid_replacement": "An instance replaces an assembly its skill does not use.",
    "invalid_location": "An instance folder conflicts with another instance.",
    "invalid_address": "An address is malformed.",
    "unknown_instance": "No connected instance has this address.",
    "broken_instance": "The instance is disabled because it cannot be loaded.",
    "extension_not_declared": "flowkit.yaml does not say where the extension comes from.",
    "extension_mismatch": "The folder or project already uses another extension or version.",
    "already_connected": "The folder is already connected.",
    "unknown_setting": "No skill declares this setting.",
    # Context and sessions
    "invalid_session": "The session key is missing or malformed.",
    "invalid_delivery": "A delivery token is malformed.",
    "unknown_skill": "An address names no skill or route.",
    "skill_disabled": "The instance has switched the skill off.",
    "not_visible": "An instance may not use this extension or its notes.",
    "route_cycle": "Skill routes lead back to where they started.",
    "route_limit": "A skill route is too long.",
    "invalid_template": "A placeholder names a field that does not exist.",
    "system_input": "A caller passed a field that FlowKit fills.",
    "missing_system_value": "The project does not have a value that a skill requires.",
    "context_overflow": "An answer exceeds the requested size.",
    "store_busy": "The project database is locked by other processes.",
    "store_error": "The project database cannot be used.",
    "unsafe_store": "The project database is not a private regular file.",
    "incompatible_store": "The project database has another format.",
    "invalid_note_reference": "A note reference is malformed.",
    "unknown_note": "No registered note has this reference.",
    # Notes and maps
    "invalid_map": "map.yaml breaks the format rules.",
    "not_registered": "The map has no such note.",
    "id_taken": "Another note already has the id.",
    "id_in_use": "An id cannot change while links or other records use it.",
    "no_shadow": "There is no local copy of the registered text.",
    "edition_unavailable": "The text of an edition is not kept.",
    "unknown_type": "No available note type has this name.",
    "unknown_relation": "No available relation has this name.",
    "relation_mismatch": "A relation does not join notes of these types.",
    "unknown_link": "The note has no such link.",
    # Commands
    "unknown_command": "No command has this name.",
    "invalid_request": "Command arguments contradict each other.",
    "not_implemented": "The command is declared but not available yet.",
})


class KernelError(Exception):
    """A recoverable failure that is safe to show to an agent or a person."""

    def __init__(self, code: str, message: str, **details: object) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details

    def as_dict(self) -> dict:
        """Return the error in the shape shared by all commands."""
        return {"code": self.code, "message": self.message, "details": self.details}
