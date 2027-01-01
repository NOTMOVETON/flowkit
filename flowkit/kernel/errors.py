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
    "unresolved_merge": "A file holds the marks of a git merge that nobody has finished.",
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
    "version_conflict": "The version is already taken or has conflicting content.",
    "version_required": "Several versions are installed and none was chosen.",
    "reserved_id": "The id belongs to the bundled Core.",
    "core_incompatible": "The extension needs another version of Core.",
    "unsupported_source": "No source kind understands this extension source.",
    "source_failed": "An extension source could not be fetched.",
    "source_mismatch": "A source provides another extension or version than expected.",
    "sync_failed": "Some extensions of the project could not be restored.",
    # Approvals
    "human_required": "The command must be run by a person in an interactive terminal.",
    "not_confirmed": "The person did not confirm the action, so nothing was changed.",
    "invalid_approvals": "The approval storage is unsafe or damaged.",
    "project_not_approved": "The project has not been approved on this machine.",
    "path_not_approved": "A configured path outside the project has not been approved.",
    # Secrets
    "unknown_secret": "An extension declares no need for a secret with this name.",
    "secret_missing": "No store has a secret with this name.",
    "secret_not_granted": "A person has not allowed the instance to use a secret.",
    "invalid_secret": "A secret cannot be handed over as it is, or its store is not a plain folder.",
    # Projects and instances
    "project_not_found": "No flowkit.yaml at the selected location.",
    "setup_failed": "Some steps of setting up the project failed.",
    "already_initialized": "The folder is already a FlowKit project.",
    "invalid_project": "flowkit.yaml breaks the format rules.",
    "invalid_instance": "instance.yaml breaks the format rules or does not fit its extension.",
    "invalid_replacement": "A rule replaces an assembly its skill does not use.",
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
    "skill_disabled": "A user or instance rule has switched the skill off.",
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
    "ignored_path": "A file is never a note of the instance, or its map ignores it.",
    "id_taken": "Another note already has the id.",
    "id_in_use": "An id cannot change while links or other records use it.",
    "note_in_use": "Other notes or works refer to a note that would leave the map.",
    "no_shadow": "There is no local copy of the registered text.",
    "edition_unavailable": "The text of an edition is not kept.",
    "unknown_type": "No available note type has this name.",
    "unknown_relation": "No available relation has this name.",
    "relation_mismatch": "A relation does not join notes of these types.",
    "unknown_link": "The note has no such link.",
    # Assignments and repeated requests
    "assignment_not_found": "No assignment has this id.",
    "assignment_forbidden": "The session may not see the assignment or change it this way.",
    "assignment_unclaimed": "Nobody has opened the assignment yet, so it has no executor.",
    "assignment_claimed": "Another session has opened the assignment and executes it.",
    "assignment_changed": "The skill, route or instance of an assignment changed after its creation.",
    "invalid_transition": "The status of an assignment does not permit the operation.",
    "invalid_attachment": "A file input cannot be attached or read.",
    "attachment_not_found": "An assignment has no attachment at this pointer.",
    "invalid_request_id": "A request id is blank, too long or not printable.",
    "request_id_conflict": "A request id was already used for a different request.",
    # Remarks
    "feedback_not_found": "No remark has this number.",
    "invalid_feedback": "A stored remark is damaged.",
    "feedback_closed": "The remark is already closed.",
    # Search
    "index_error": "The search index cannot be used.",
    "semantic_off": "Semantic search is switched off in the settings.",
    "semantic_not_installed": "The optional packages for semantic search are not installed.",
    "model_not_fetched": "The local search model has not been downloaded.",
    "model_download_failed": "A search model could not be downloaded intact.",
    "unknown_model": "No local search model has this name.",
    "external_not_allowed": "Note texts may not be sent to an external service.",
    "embedding_not_configured": "The settings of the embedding service are incomplete.",
    "embedding_failed": "Texts could not be turned into vectors.",
    "reranking_failed": "The found texts could not be compared with the question.",
    # State
    "unknown_part": "The extension declares no such state part.",
    "part_disabled": "The instance has switched the state part off.",
    "invalid_state": "A state or archive file breaks the format rules.",
    "unknown_record": "A state part has no record with this name.",
    "unknown_work": "No work has this name.",
    "work_closed": "The work with this name is closed.",
    "work_cycle": "Works would wait for each other.",
    "field_changed": "A field has another value than the session last saw.",
    "blocked": "A work depends on works that are not done.",
    "outcome_required": "A work cannot be done without an outcome.",
    "open_children": "A work with living children cannot be closed.",
    "state_changed": "Others changed the same state while an operation ran.",
    "merge_conflict": "Both sides of a merge changed the same field.",
    "not_a_repository": "The project does not lie in a git repository.",
    "git_failed": "A git command failed.",
    # Operations and programs
    "unknown_operation": "An extension has no operation with this name.",
    "changed_outside": "A note was edited outside the session, and the owner has not decided about it.",
    "code_not_approved": "The code of an extension has not been approved on this machine.",
    "unknown_program": "An extension has no program with this name.",
    "program_running": "The program runs already and may run only once.",
    "program_failed": "A program could not be started.",
    "handler_failed": "The code of an operation ended with a failure.",
    "handler_timeout": "The code of an operation did not finish in time.",
    "invalid_proposal": "The answer of an operation breaks the protocol.",
    "upgrade_failed": "Instances of an extension cannot move to another version.",
    # Events
    "nothing_followed": "The session is bound to nothing whose events it could wait for.",
    # Commands
    "update_failed": "The installed FlowKit program or its plugins could not be checked or updated.",
    "unknown_command": "No command has this name.",
    "invalid_request": "Command arguments contradict each other.",
    "cancelled": "The caller gave the call up before it was finished.",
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
