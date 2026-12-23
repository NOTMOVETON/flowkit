"""Build a relocatable marketplace for this machine from the installed environment."""

from hashlib import sha256
from importlib.metadata import PackageNotFoundError, distribution
import os
from pathlib import Path
import shlex
import shutil
import sys
import tempfile


# The runtime closure from uv.lock. Exclude developer tools and user-installed extras.
_DEPENDENCIES = (
    "pyyaml", "jsonschema", "jsonschema-specifications", "referencing",
    "attrs", "rpds-py",
)
_PLUGIN_FILES = (
    "plugin.json", "mcp.json", "hooks/hooks.json", "skills/flowkit/SKILL.md",
)
_SOURCE = Path(__file__).resolve().parents[1]
_MARKETPLACE = Path(".agents/plugins/marketplace.json")
_STAMP = ".flowkit-stage"


def _assets() -> tuple[Path, Path]:
    resources = _SOURCE / "codex" / "resources"
    if resources.is_dir():
        return resources / "plugin", resources / "marketplace.json"
    return _SOURCE.parent / "plugins" / "flowkit", _SOURCE.parent / _MARKETPLACE


def _copy(source: Path, target: Path) -> None:
    if source.is_symlink() or not source.is_file():
        raise ValueError(f"Expected a regular package file: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def _runtime(target: Path) -> None:
    """Copy package code and the bundled Core without copying project data."""
    _copy(_SOURCE / "__init__.py", target / "flowkit" / "__init__.py")
    # Engine file handling shares these primitives with the original CLI.
    for module in ("__init__", "contracts", "errors", "paths", "yamlio"):
        rel = Path("runtime") / f"{module}.py"
        _copy(_SOURCE / rel, target / "flowkit" / rel)
    for package in ("engine", "codex"):
        for path in (_SOURCE / package).rglob("*"):
            rel = path.relative_to(_SOURCE)
            if path.is_dir() or "__pycache__" in rel.parts or rel.parts[:2] == ("codex", "resources"):
                continue
            if path.suffix == ".py" or rel.parts[:2] == ("engine", "bundled"):
                _copy(path, target / "flowkit" / rel)

    names = _DEPENDENCIES
    if sys.version_info < (3, 13):
        names += ("typing-extensions",)
    for name in names:
        try:
            files = distribution(name).files
        except PackageNotFoundError as exc:
            raise ValueError(f"Missing dependency {name}. Run stage in the FlowKit environment.") from exc
        if not files:
            raise ValueError(f"Missing installation record for {name}.")
        for record in files:
            # Console entry points can be recorded as ../../../bin/<command>.
            if record.is_absolute() or ".." in record.parts or "__pycache__" in record.parts:
                continue
            if record.name == "direct_url.json" or record.suffix in {".pyc", ".pth"}:
                continue
            _copy(Path(record.locate()), target / record)


def _fingerprint(directory: Path) -> str:
    """Detect local edits before replacing a generated marketplace."""
    digest = sha256()
    for path in sorted(directory.rglob("*")):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError(f"Unexpected file in marketplace: {path}")
        if path == directory / _STAMP:
            continue
        digest.update(os.fsencode(path.relative_to(directory)) + b"\0")
        if path.is_file():
            digest.update(sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def _publish(staging: Path, destination: Path, refresh: bool) -> None:
    stamp = staging / _STAMP
    stamp.write_text(_fingerprint(staging), encoding="ascii")
    if destination.exists() or destination.is_symlink():
        old_stamp = destination / _STAMP
        if (
            not refresh or destination.is_symlink() or old_stamp.is_symlink()
            or not old_stamp.is_file() or old_stamp.read_bytes() != _fingerprint(destination).encode()
        ):
            raise ValueError(f"Refusing to replace an unknown or modified marketplace: {destination}")
        previous = staging.parent / "previous"
        destination.rename(previous)
        try:
            staging.rename(destination)
        except OSError:
            previous.rename(destination)
            raise
    else:
        staging.rename(destination)


def build(directory: Path, *, refresh: bool = False) -> dict:
    """Publish a complete new local marketplace and leave existing files intact."""
    if directory.is_symlink() or (directory.exists() and not refresh):
        raise ValueError(f"Choose a new directory for the marketplace: {directory}")
    destination = directory.resolve()
    if destination.is_relative_to(_SOURCE):
        raise ValueError("Choose a destination outside the FlowKit Python package.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    template, catalog = _assets()
    python = Path(getattr(sys, "_base_executable", None) or sys.executable).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix=".flowkit-build-", dir=destination.parent) as work:
        staging = Path(work) / "marketplace"
        _copy(catalog, staging / _MARKETPLACE)
        plugin = staging / "plugins" / "flowkit"
        for name in _PLUGIN_FILES:
            _copy(template / name, plugin / name)
        _runtime(plugin / "runtime")

        # Use the same Python ABI as the copied binary dependencies. Isolation keeps
        # files in the agent's working directory and site customizations off sys.path.
        launcher = plugin / "scripts" / "launch.sh"
        launcher.parent.mkdir()
        # Codex passes XDG_CONFIG_HOME to command hooks but its MCP stdio
        # launcher can drop it. Restore the staging user's override only when
        # the same user launches a staged copy without that variable.
        config = Path(os.environ.get("XDG_CONFIG_HOME", ""))
        restore_config = ""
        if config.is_absolute():
            restore_config = (
                f'if [ "${{HOME:-}}" = {shlex.quote(str(Path.home()))} ]'
                ' && [ -z "${XDG_CONFIG_HOME:-}" ]; then\n'
                f"    export XDG_CONFIG_HOME={shlex.quote(str(config))}\nfi\n"
            )
        runner = (
            "import sys; sys.path.insert(0,sys.argv.pop(1)); "
            "from flowkit.codex.cli import main; raise SystemExit(main())"
        )
        launcher.write_text(
            "#!/bin/sh\nset -eu\n"
            f"{restore_config}"
            f"exec {shlex.quote(str(python))} -I -S -B -X utf8 -c {shlex.quote(runner)} "
            '"${0%/*}/../runtime" "$@"\n',
            encoding="utf-8",
        )
        launcher.chmod(0o755)
        _publish(staging, destination, refresh)
    return {
        "ok": True,
        "marketplace": str(destination),
        "plugin": "flowkit@flowkit-local",
        "python": str(python),
    }
