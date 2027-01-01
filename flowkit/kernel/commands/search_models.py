"""What several commands tell about the models of search."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..search.api import FORMER_DEFAULT, choose_model

if TYPE_CHECKING:
    from ..api import Kernel

# Lies next to the models once a person or an agent was told that the default model is another one now.
_TOLD = ".told-default-{model}"


def project_model_warning(kernel: Kernel, name: str | None) -> dict[str, str] | None:
    """Check a model named in flowkit.yaml against the registry, without preparing search."""
    if name is None:
        return None
    try:
        choose_model(kernel.search_parts.models, name, by_project=True)
    except KernelError as exc:
        return {"code": exc.code, "message": exc.message}
    return None


def model_hint(kernel: Kernel) -> dict[str, str]:
    """Tell once per machine that the default model has changed, if only the former one was downloaded."""
    try:
        context = kernel.search_context()
    except KernelError:  # Unusable settings are reported by the commands that need them.
        return {}
    models, former = context.parts.models, context.parts.models.get(FORMER_DEFAULT)
    if context.config.semantic != "local" or context.config.model is not None or former is None:
        return {}
    model = choose_model(models, None)
    if model.is_fetched(context.models_folder) or not former.is_fetched(context.models_folder):
        return {}
    try:
        (context.models_folder / _TOLD.format(model=model.revision[:12])).touch(exist_ok=False)
    except OSError:  # Told before, or there is no way to remember it.
        return {}
    return {"search_hint": f"The default model for search by meaning is now {model.name}, which finds clearly more. "
            f"Until it is there, search goes by words only. A person can switch with two commands: flowkit fetch-model, "
            f"then flowkit index sync. To stay with the former one: flowkit config search.model {FORMER_DEFAULT}"}


def pending(kernel: Kernel) -> dict[str, Any]:
    """Tell what search by meaning still needs after its settings or models changed: a model, or time to index.

    The change itself is done, so a project that cannot be read does not make the command fail.
    """
    try:
        if not kernel.has_project or not kernel.approvals.project_allowed(kernel.root):
            return {}
        status = kernel.search.status(kernel.open_storage())
    except KernelError as exc:
        return {"unavailable": [{"method": "index", "code": exc.code, "message": exc.message}]}
    # Who has just switched it off knows that, but not that the project has.
    by_project = "semantic" in kernel.search_context().config.decided_by_project
    missing = [{"method": name, **item} for name, item in status.get("methods", {}).items()
               if not item["available"] and (by_project or item["code"] != "semantic_off")]
    return {**({"unavailable": missing} if missing else {}),
            **({"waiting": status["waiting"]} if "waiting" in status else {})}
