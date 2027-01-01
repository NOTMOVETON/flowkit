"""Check and update the versions stored in a FlowKit source checkout."""

from __future__ import annotations

import argparse
from contextlib import ExitStack
from dataclasses import dataclass
import fcntl
import os
from pathlib import Path
import re
import stat
import sys
from tempfile import TemporaryDirectory


_VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")
_TOML_HEADER = re.compile(r"(?m)^[ \t]*(\[\[?[\w.-]+\]\]?)[ \t]*(?:#[^\n]*)?\r?$")
_LOCK_NAME = re.compile(r'(?m)^[ \t]*name[ \t]*=[ \t]*"flowkit"[ \t]*(?:#[^\n]*)?\r?$')
_LOCK_SOURCE = re.compile(
    r'(?m)^[ \t]*source[ \t]*=[ \t]*\{[ \t]*editable[ \t]*=[ \t]*"\."[ \t]*\}[ \t]*(?:#[^\n]*)?\r?$'
)
_TOML_VERSION = r"""(?m)^[ \t]*version[ \t]*=[ \t]*(?P<quote>["'])(?P<version>[^"'\r\n]*)(?P=quote)"""
_PYTHON_VERSION = r"""(?m)^__version__[ \t]*=[ \t]*(?P<quote>["'])(?P<version>[^"'\r\n]*)(?P=quote)"""
_MANIFEST_VERSION = r'"version"[ \t\r\n]*:[ \t\r\n]*"(?P<version>[^"\r\n]*)"'
_MCP_VERSION = r'"FLOWKIT_PLUGIN_VERSION"[ \t\r\n]*:[ \t\r\n]*"(?P<version>[^"\r\n]*)"'
_CODEX_VERSION = r'"command"[ \t\r\n]*:[ \t\r\n]*"FLOWKIT_PLUGIN_VERSION=(?P<version>[^ \t"\r\n]*)[ \t]+exec '
_CLAUDE_VERSION = r'(?m)^[ \t]*export[ \t]+FLOWKIT_PLUGIN_VERSION=(?P<version>[^ \t#\r\n]*)(?=[ \t]|\r?$)'
_VERSION_EXAMPLE = r"(?m)^FlowKit (?P<version>[^ \t\r\n]*)\r?$"


class ReleaseError(Exception):
    """The versions or checkout need the reader's attention."""


@dataclass(frozen=True)
class Site:
    """A version field and its location in the checkout."""

    path: str
    pattern: str
    table: str | None = None
    count: int = 1


_FLOWKIT = (
    Site("pyproject.toml", _TOML_VERSION, table="[project]"),
    Site("uv.lock", _TOML_VERSION, table="[[package]]"),
    Site("flowkit/__init__.py", _PYTHON_VERSION),
    Site("docs/scenarios/install-program.md", _VERSION_EXAMPLE),
    Site("docs/scenarios/upgrade-flowkit.md", _VERSION_EXAMPLE),
)
_PLUGINS = (
    Site("plugins/claude/.claude-plugin/plugin.json", _MANIFEST_VERSION),
    Site("plugins/claude/.mcp.json", _MCP_VERSION),
    Site("plugins/claude/scripts/launch.sh", _CLAUDE_VERSION),
    Site("plugins/codex/.codex-plugin/plugin.json", _MANIFEST_VERSION),
    Site("plugins/codex/.mcp.json", _MCP_VERSION),
    Site("plugins/codex/hooks/hooks.json", _CODEX_VERSION, count=2),
)


@dataclass(frozen=True)
class Source:
    """A checked file, with offsets for replacing just its version values."""

    path: Path
    name: str
    content: str
    mode: int
    matches: tuple[re.Match[str], ...]

    def updated(self, version: str) -> str:
        """Return the file with the version fields set to the requested value."""
        content = self.content
        for match in reversed(self.matches):
            start, end = match.span("version")
            content = content[:start] + version + content[end:]
        return content


def _version_argument(value: str) -> str:
    if not _VERSION.fullmatch(value):
        raise argparse.ArgumentTypeError("use a version in X.Y.Z format without leading zeros")
    return value


def _contents(path: Path) -> tuple[str, int]:
    mode = path.lstat().st_mode
    if not stat.S_ISREG(mode) or path.resolve() != path:
        raise ReleaseError(f"{path}: expected a regular file in the source checkout")
    return path.read_bytes().decode("utf-8"), stat.S_IMODE(mode)


def _table_bounds(content: str, site: Site) -> tuple[int, int]:
    # The lock file can contain many packages. The editable FlowKit package is our own.
    tables = list(_TOML_HEADER.finditer(content))
    sections = []
    for index, header in enumerate(tables):
        if header[1] != site.table:
            continue
        start = header.end()
        end = tables[index + 1].start() if index + 1 < len(tables) else len(content)
        if site.path == "uv.lock" and not (
            _LOCK_NAME.search(content, start, end) and _LOCK_SOURCE.search(content, start, end)
        ):
            continue
        sections.append((start, end))
    if len(sections) != 1:
        table = "editable FlowKit package" if site.path == "uv.lock" else site.table
        raise ReleaseError(f"{site.path}: expected one {table} table, found {len(sections)}")
    return sections[0]


def _read(root: Path, site: Site) -> Source:
    path = root / site.path
    content, mode = _contents(path)
    start, end = _table_bounds(content, site) if site.table else (0, len(content))
    matches = tuple(re.compile(site.pattern).finditer(content, start, end))
    if len(matches) != site.count:
        raise ReleaseError(f"{site.path}: expected {site.count} version field(s), found {len(matches)}")
    for match in matches:
        if not _VERSION.fullmatch(match["version"]):
            line = content.count("\n", 0, match.start("version")) + 1
            raise ReleaseError(f"{site.path}:{line}: expected a version in X.Y.Z format")
    return Source(path, site.path, content, mode, matches)


def _check(sources: list[Source]) -> str:
    first = sources[0]
    version = first.matches[0]["version"]
    disagreements = []
    for source in sources:
        for match in source.matches:
            if match["version"] != version:
                line = source.content.count("\n", 0, match.start("version")) + 1
                disagreements.append(f"{source.name}:{line} is {match['version']}")
    if disagreements:
        differences = ", ".join(disagreements)
        raise ReleaseError(f"{first.name} is {version}, but {differences}. Reconcile these versions and rerun --check.")
    return version


def _stage(path: Path, content: str, mode: int) -> None:
    path.write_bytes(content.encode("utf-8"))
    path.chmod(mode)


def _apply(changes: list[tuple[Source, str]]) -> None:
    with ExitStack() as temporary:
        pending = []
        for source, version in changes:
            folder = Path(temporary.enter_context(TemporaryDirectory(prefix=".release-", dir=source.path.parent)))
            backup, updated = folder / "original", folder / "updated"
            _stage(backup, source.content, source.mode)
            _stage(updated, source.updated(version), source.mode)
            pending.append((source, backup, updated))

        for source, _, _ in pending:
            if _contents(source.path) != (source.content, source.mode):
                raise ReleaseError(f"{source.name} changed during preparation. Review it and rerun --check.")

        replaced = []
        try:
            for source, backup, updated in pending:
                os.replace(updated, source.path)
                replaced.append((source, backup))
        except (OSError, KeyboardInterrupt):
            failed = []
            for source, backup in reversed(replaced):
                try:
                    os.replace(backup, source.path)
                except OSError:
                    failed.append(source.name)
            if failed:
                files = ", ".join(failed)
                raise ReleaseError(f"Could not restore {files}. Review git diff and reconcile the versions.") from None
            raise


def _run(args: argparse.Namespace, script: Path) -> None:
    changes: list[tuple[Source, str]] = []
    lines = []
    for product, sites, requested in (
        ("FlowKit", _FLOWKIT, args.flowkit),
        ("Plugins (Claude Code and Codex)", _PLUGINS, args.plugins),
    ):
        sources = [_read(script.parent.parent, site) for site in sites]
        current = _check(sources)
        if requested is None or requested == current:
            lines.append(f"{product}: {current}")
            continue
        lines.append(f"{product}: {current} -> {requested}")
        for source in sources:
            locations = f" ({len(source.matches)} fields)" if len(source.matches) > 1 else ""
            lines.append(f"  {source.name}{locations}")
            changes.append((source, requested))
    print("\n".join(lines))
    if changes and args.apply:
        _apply(changes)
        print("Updated the source checkout.")
    elif changes:
        print("Preview only. Repeat with --apply to write these changes.")


def main() -> int:
    """Run the release version check or prepare a change in the source checkout."""
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_true", help="check the versions without changing files (default)")
    action.add_argument("--apply", action="store_true", help="apply the requested versions instead of previewing")
    parser.add_argument("--flowkit", metavar="X.Y.Z", type=_version_argument, help="set the program version")
    parser.add_argument("--plugins", metavar="X.Y.Z", type=_version_argument, help="set the version of both plugins")
    args = parser.parse_args()
    has_versions = args.flowkit is not None or args.plugins is not None
    if args.check and has_versions:
        parser.error("--check cannot be combined with --flowkit or --plugins")
    if args.apply and not has_versions:
        parser.error("--apply requires --flowkit or --plugins")

    script = Path(__file__).resolve()
    try:
        # Keep concurrent runs in this checkout from observing or applying a partial update.
        with script.open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX if args.apply else fcntl.LOCK_SH)
            _run(args, script)
    except (OSError, UnicodeError, ReleaseError) as error:
        print(f"release: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("release: interrupted", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
