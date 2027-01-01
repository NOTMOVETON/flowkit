"""Update an installed native plugin from a verified local checkout."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import stat
import subprocess
from typing import Any

from flowkit.kernel import api


_MARKETPLACES = {
    "codex": (".agents/plugins/marketplace.json", "flowkit-v2", "flowkit-local", "add"),
    "claude": (".claude-plugin/marketplace.json", "flowkit", "flowkit", "update"),
}
_GIT = ("git", "--no-optional-locks", "-c", "core.fsmonitor=false")


@dataclass(frozen=True)
class _LocalPlugin:
    version: str
    files: dict[Path, str]


@dataclass(frozen=True)
class _InstalledPlugin:
    version: str
    copy: Path | None


def prepare(source: Path, commit: str, plugins: str) -> dict[str, str]:
    """Check selected plugin sources and installations without updating them."""
    if plugins == "none":
        return {}
    hosts = tuple(_MARKETPLACES) if plugins == "both" else (plugins,)
    versions = {}
    for host in hosts:
        versions[host] = _local_plugin(source, commit, host).version
        _installed_plugin(source, host)
    return versions


def apply(source: Path, commit: str, versions: dict[str, str]) -> None:
    """Recheck, update and verify each selected plugin, reporting partial success."""
    updated: dict[str, str] = {}
    failed: dict[str, str] = {}
    for host, version in versions.items():
        try:
            previous = _installed_plugin(source, host)
            if _local_plugin(source, commit, host).version != version:
                raise api.KernelError("update_failed", "The planned plugin version changed. Run the update again.")
            _, name, marketplace, action = _MARKETPLACES[host]
            command = [host, "plugin", action, f"{name}@{marketplace}"]
            if host == "claude":
                command.extend(("--scope", "user"))
            _run(command, cwd=Path.home())
            try:
                actual = _installed_plugin(source, host)
                if actual.version != version:
                    raise api.KernelError(
                        "update_failed", f"The installed {host} plugin reports {actual.version!r}. "
                        f"Check the plugin installation for the expected version {version!r}."
                    )
                expected = _local_plugin(source, commit, host)
                _verify_copy(source, expected, actual, previous.version, host)
            except api.KernelError as exc:
                raise api.KernelError(
                    "update_failed", f"The plugin command finished. Its result could not be verified. "
                    f"{exc.message}"
                ) from exc
            updated[host] = actual.version
        except api.KernelError as exc:
            failed[host] = exc.message
    if failed:
        raise api.KernelError("update_failed", "Check the plugin update failures and retry the affected hosts.",
                              updated=updated, failed=failed)


def _run(command: list[str], *, cwd: Path) -> str:
    label = f"git {command[4]}" if command[0] == "git" else " ".join(command[:3])
    try:
        result = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
                                encoding="utf-8", errors="surrogateescape", timeout=60, check=False)
    except subprocess.TimeoutExpired as exc:
        raise api.KernelError("update_failed", f"{label} timed out. Check its status before trying again.") from exc
    except (OSError, ValueError) as exc:
        raise api.KernelError("update_failed", f"Could not run {label}. Check the executable and try again.") from exc
    if result.returncode:
        raise api.KernelError("update_failed", f"{label} exited with code {result.returncode}. "
                              f"Check that the command works in your user environment.")
    return result.stdout


def _local_plugin(source: Path, commit: str, host: str) -> _LocalPlugin:
    marketplace, name, marketplace_name, _ = _MARKETPLACES[host]
    directory = Path("plugins", host)
    manifest = directory / f".{host}-plugin/plugin.json"
    selected = [marketplace, str(directory)]
    revision = _run([*_GIT, "rev-parse", "--show-prefix", "HEAD"], cwd=source).splitlines()
    if revision != ["", commit]:
        raise api.KernelError("update_failed", f"Check out {commit} in the local plugin source and retry.")
    if _run([*_GIT, "status", "--porcelain", "--untracked-files=all", "--ignored", "--", *selected], cwd=source):
        raise api.KernelError("update_failed", f"Clean {host} plugin files and its marketplace in the checkout.")
    tree = _run([*_GIT, "ls-tree", "-rz", commit, "--", *selected], cwd=source)
    try:
        root = source.resolve(strict=True)
        tracked: dict[Path, str] = {}
        for entry in tree.rstrip("\0").split("\0"):
            metadata, filename = entry.split("\t", 1)
            mode, kind, oid = metadata.split()
            path = root / filename
            file_mode = path.lstat().st_mode
            if (kind != "blob" or mode not in ("100644", "100755") or not stat.S_ISREG(file_mode)
                    or path.resolve(strict=True) != path or bool(file_mode & stat.S_IXUSR) != (mode == "100755")):
                raise ValueError
            tracked[path] = oid
        files = _files(root / directory)
        if tracked.keys() != files | {root / marketplace} or root / manifest not in tracked:
            raise ValueError
        hashes = _run([*_GIT, "hash-object", "--no-filters", "--", *map(str, tracked)], cwd=root).splitlines()
        if hashes != list(tracked.values()):
            raise ValueError
        market = json.loads((root / marketplace).read_text(encoding="utf-8"))
        plugin = json.loads((root / manifest).read_text(encoding="utf-8"))
        entry, = [item for item in market["plugins"] if item["name"] == name]
        location = entry["source"]
        if host == "codex":
            if location["source"] != "local":
                raise ValueError
            location = location["path"]
        if (market["name"] != marketplace_name or plugin["name"] != name or Path(location) != directory
                or not isinstance(plugin["version"], str) or not plugin["version"].strip()):
            raise ValueError
    except (OSError, RuntimeError, TypeError, KeyError, ValueError) as exc:
        raise api.KernelError("update_failed", f"Restore {host} plugin files and their local marketplace from "
                              "the selected Git revision and retry.") from exc
    return _LocalPlugin(plugin["version"], {path.relative_to(root / directory): tracked[path] for path in files})


def _files(folder: Path) -> set[Path]:
    return {path for path in folder.rglob("*") if path.is_symlink() or not path.is_dir()}


def _verify_copy(source: Path, plugin: _LocalPlugin, actual: _InstalledPlugin, previous: str, host: str) -> None:
    try:
        if actual.copy is None or not actual.copy.is_dir():
            if actual.version != previous:
                return
            raise api.KernelError(
                "update_failed", f"{host} still reports {actual.version!r} and its installed copy is unavailable. "
                "Check the plugin files or choose a revision with a new plugin version."
            )

        files = {path: actual.copy / path for path in plugin.files}
        if set(files.values()) != _files(actual.copy):
            raise ValueError
        for relative, path in files.items():
            copy_mode = path.lstat().st_mode
            source_mode = (source / "plugins" / host / relative).stat().st_mode
            if not stat.S_ISREG(copy_mode) or (copy_mode ^ source_mode) & stat.S_IXUSR:
                raise ValueError
        hashes = _run([*_GIT, "hash-object", "--no-filters", "--", *map(str, files.values())],
                      cwd=source).splitlines()
        if hashes != list(plugin.files.values()):
            raise ValueError
    except (OSError, ValueError) as exc:
        raise api.KernelError(
            "update_failed", f"The installed {host} plugin files differ from the selected Git revision. "
            "Check the plugin copy and retry."
        ) from exc


def _same_path(value: Any, expected: Path) -> bool:
    try:
        return isinstance(value, str) and Path(value).is_absolute() and Path(value).resolve(strict=True) == expected
    except (OSError, RuntimeError, ValueError):
        return False


def _record(command: list[str], collection: str | None, key: str, value: str, guidance: str) -> dict[str, Any]:
    output = _run(command, cwd=Path.home())
    try:
        records = json.loads(output)
        if collection is not None:
            records = records[collection]
        record, = (record for record in records if record[key] == value)
    except (TypeError, KeyError, ValueError) as exc:
        raise api.KernelError("update_failed", guidance) from exc
    return record


def _installed_plugin(source: Path, host: str) -> _InstalledPlugin:
    _, name, marketplace, _ = _MARKETPLACES[host]
    plugin_id = f"{name}@{marketplace}"
    market_help = f"Point {host} marketplace {marketplace} at this local checkout and retry."
    try:
        source = source.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise api.KernelError("update_failed", market_help) from exc
    directory = source / "plugins" / host
    plugin_help = f"Check that {plugin_id} is installed and enabled for your user in {host} and retry."
    market_list = [host, "plugin", "marketplace", "list", "--json"]
    plugin_list = [host, "plugin", "list", "--json"]
    if host == "codex":
        market = _record(market_list, "marketplaces", "name", marketplace, market_help)
        origin = market.get("marketplaceSource")
        if (not isinstance(origin, dict) or origin.get("sourceType") != "local"
                or not _same_path(origin.get("source"), source) or not _same_path(market.get("root"), source)):
            raise api.KernelError("update_failed", market_help)
        plugin = _record([*plugin_list, "--marketplace", marketplace], "installed", "pluginId",
                         plugin_id, plugin_help)
        location = plugin.get("source")
        if (plugin.get("installed") is not True or plugin.get("marketplaceSource") != origin
                or not isinstance(location, dict) or location.get("source") != "local"
                or not _same_path(location.get("path"), directory)):
            raise api.KernelError("update_failed", plugin_help)
    else:
        market = _record(market_list, None, "name", marketplace, market_help)
        if (market.get("source") != "directory" or not _same_path(market.get("path"), source)
                or not _same_path(market.get("installLocation"), source)):
            raise api.KernelError("update_failed", market_help)
        plugin = _record(plugin_list, None, "id", plugin_id, plugin_help)
        if plugin.get("scope") != "user" or not _same_path(plugin.get("readFromFolder"), directory):
            raise api.KernelError("update_failed", plugin_help)
    if plugin.get("enabled") is not True:
        raise api.KernelError("update_failed", plugin_help)
    version = plugin.get("version")
    if not isinstance(version, str) or not version.strip():
        raise api.KernelError("update_failed", f"Could not read the installed {host} plugin version. {plugin_help}")
    if host == "codex":
        configured = os.environ.get("CODEX_HOME")
        home = Path.home() / configured if configured else Path.home() / ".codex"
        copy = home / "plugins" / "cache" / marketplace / name / version
        return _InstalledPlugin(version, copy if Path(version).name == version and version != ".." else None)
    location = plugin.get("installPath")
    copy = Path(location) if isinstance(location, str) else None
    return _InstalledPlugin(version, copy if copy is not None and copy.is_absolute() else None)
