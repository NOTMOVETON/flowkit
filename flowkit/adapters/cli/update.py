"""Plan a pinned uv tool replacement without checking out files in the owner's clone."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Any, Callable, Iterator
from urllib.parse import unquote, urlsplit

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from flowkit.kernel import api

from . import update_plugins

_OFFICIAL = "https://github.com/NOTMOVETON/flowkit.git"


def setup(kernel: api.Kernel) -> None:
    """Supply the terminal's installer to the kernel for this call only."""
    kernel.prepare_update = _prepare


def _run(*command: str, hint: str) -> str:
    # Ignore the invoking project's Python and Git paths, including those of a Git hook.
    env = {k: v for k, v in os.environ.items() if k not in (
        "PYTHONPATH", "PYTHONHOME", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY")}
    try:
        return subprocess.run(command, env=env, stdin=subprocess.DEVNULL, capture_output=True, check=True,
                              encoding="utf-8").stdout.strip()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise api.KernelError("update_failed", hint) from exc


@dataclass(frozen=True)
class _Installation:
    program: Path
    tool: Path
    version: str
    source: str
    commit: str | None
    semantic: bool

    @property
    def clone(self) -> Path | None:
        """Return the recorded local source, including git+file installations."""
        url = urlsplit(self.source)
        return Path(unquote(url.path)) if url.scheme == "file" and not url.netloc else None


def _installed() -> _Installation:
    hint = "Use the flowkit installed by scripts/install.sh. Check command -v flowkit and uv tool dir --bin."
    tool = Path(_run("uv", "tool", "dir", hint=hint)) / "flowkit"
    program = Path(_run("uv", "tool", "dir", "--bin", hint=hint)) / "flowkit"
    try:
        if (Path(sys.prefix).resolve() != tool.resolve() or shutil.which("flowkit") != str(program)
                or program.resolve(strict=True) != tool.resolve() / "bin/flowkit"):
            raise ValueError
        receipt = tomllib.loads((tool / "uv-receipt.toml").read_text("utf-8"))["tool"]
        requirement, = receipt["requirements"]
        entry, = receipt["entrypoints"]
        extras = requirement.get("extras", [])
        if (entry["name"] != "flowkit" or entry["install-path"] != str(program)
                or requirement["name"] != "flowkit" or extras not in ([], ["semantic"])
                or entry.get("from", "flowkit") != "flowkit" or not ({"directory", "git"} & requirement.keys())
                or requirement.keys() - {"name", "extras", "directory", "git"}
                or receipt.keys() - {"requirements", "entrypoints", "python"}):
            raise ValueError
        metadata, = tool.glob("lib/python*/site-packages/flowkit-*.dist-info/direct_url.json")
        origin = json.loads(metadata.read_text("utf-8"))
        commit = origin.get("vcs_info", {}).get("commit_id")
        version = _run(str(program), "--version", hint=hint)
        if not version.startswith("FlowKit "):
            raise ValueError
        current = _Installation(program, tool.resolve(), version.removeprefix("FlowKit "),
                                origin["url"], commit, bool(extras))
        if current.clone is None and current.source != _OFFICIAL:
            raise ValueError
        if "directory" in requirement:
            if current.clone != Path(requirement["directory"]) or commit is not None:
                raise ValueError
        elif (requirement["git"].partition("?")[0] != origin["url"] or not isinstance(commit, str)
              or not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", commit)):
            raise ValueError
        return current
    except (OSError, RuntimeError, TypeError, KeyError, ValueError, AttributeError) as exc:
        raise api.KernelError("update_failed", hint) from exc


@contextmanager
def _update_lock(tool: Path) -> Iterator[None]:
    # Keep the lock beside the tool, since uv can replace the tool directory.
    hint = "Could not lock the FlowKit installation. Check permissions in uv tool dir and try again."
    try:
        lock = os.open(tool.parent / ".flowkit-update.lock", os.O_CREAT | os.O_RDWR, 0o600)
    except OSError as exc:
        raise api.KernelError("update_failed", hint) from exc
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX)
        except OSError as exc:
            raise api.KernelError("update_failed", hint) from exc
        yield
    finally:
        os.close(lock)


def _target(source: Path, ref: str, semantic: bool) -> tuple[str, str]:
    hint = "Choose a local FlowKit clone with --source and a Git commit or tag it contains with --to."
    git = ("git", "-C", str(source))
    if not ref.isprintable() or ref.startswith("-") or _run(*git, "rev-parse", "--show-prefix", hint=hint):
        raise api.KernelError("update_failed", hint)
    commit = _run(*git, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}", hint=hint)
    manifest = _run(*git, "show", f"{commit}:pyproject.toml", hint=hint)
    try:
        project = tomllib.loads(manifest)["project"]
        version = project["version"]
        if (project["name"] != "flowkit" or project["scripts"] != {"flowkit": "flowkit.adapters.cli:main"}
                or project.get("gui-scripts") or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version)):
            raise ValueError
        if semantic and not project.get("optional-dependencies", {}).get("semantic"):
            raise api.KernelError("update_failed", "Choose a FlowKit revision that still provides semantic search.")
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise api.KernelError("update_failed", "Choose a revision with a valid FlowKit pyproject.toml.") from exc
    return commit, version


def _prepare(args: dict[str, Any]) -> tuple[dict[str, Any], Callable[[], None]]:
    old = _installed()
    plugins = args.get("plugins", "none")
    try:
        clone = Path(args["source"]).expanduser() if "source" in args else old.clone
        if clone is not None:
            clone = clone.resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise api.KernelError("update_failed", "Give --source PATH to a local FlowKit clone.") from exc
    if clone is None and (not args.get("latest") or plugins != "none"):
        raise api.KernelError("update_failed", "Give --source PATH to a trusted local clone, or use --latest alone.")
    if args.get("latest"):
        url = _OFFICIAL
        with TemporaryDirectory() as folder:
            _run("git", "clone", "--bare", "--depth=1", "--no-tags", url, folder,
                 hint="Check network access to the official FlowKit repository or use a local clone.")
            commit, version = _target(Path(folder), "HEAD", old.semantic)
    else:
        assert clone is not None
        url = clone.as_uri()
        commit, version = _target(clone, args.get("to", "HEAD"), old.semantic)

    versions = update_plugins.prepare(clone, commit, plugins) if clone else {}
    plan = {"program": str(old.program), "from": old.version, "previous_commit": old.commit,
            "to": version, "source": url, "commit": commit, "semantic": old.semantic, "plugins": versions}

    if versions:
        plan["plugin_source"] = str(clone)

    def replace() -> None:
        if _installed() != old or (clone and versions and update_plugins.prepare(clone, commit, plugins) != versions):
            raise api.KernelError("update_failed", "The installation changed. Run flowkit update --check again.")
        package = "flowkit[semantic]" if old.semantic else "flowkit"
        _run("uv", "tool", "install", "--no-config", "--python", ">=3.10", "--force", "--reinstall-package",
             "flowkit", f"{package} @ git+{url}@{commit}",
             hint="uv could not replace FlowKit. Check flowkit --version and restore with scripts/install.sh "
                  "if needed.")
        try:
            if _installed() != _Installation(old.program, old.tool, version, url, commit, old.semantic):
                raise ValueError
            if old.semantic:
                _run(sys.executable, "-I", "-c", "import numpy, onnxruntime, tokenizers",
                     hint="Check the packages for semantic search.")
        except (api.KernelError, ValueError) as exc:
            raise api.KernelError("update_failed", "uv finished but verification failed. Check flowkit --version "
                                  "and reinstall from the desired revision. No plugins were updated.", **plan) from exc
        if clone and versions:
            try:
                update_plugins.apply(clone, commit, versions)
            except api.KernelError as exc:
                raise api.KernelError("update_failed", f"FlowKit {version} is installed. {exc.message}",
                                      commit=commit, **exc.details) from exc

    def apply() -> None:
        with _update_lock(old.tool):
            replace()

    return plan, apply
