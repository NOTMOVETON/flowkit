"""Where extensions come from. A new kind of source is one more object in the registry."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from typing import ContextManager, Iterator, Protocol, Sequence
from urllib.parse import urlsplit, urlunsplit

from ..errors import KernelError
from ..fields import is_name
from ..io import yaml
from ..io.files import checked_path
from ..io.paths import real_path, relative_path

_GIT_SCHEMES = ("https", "http", "ssh", "git", "file")
_GIT_TIMEOUT = 600
BUNDLED = "bundled"  # the recorded source of what comes with FlowKit
# ``user:password@`` where an address names its host. The second form is a password with ``/``, ``?`` or ``#`` in it,
# which nothing but a port before the path may look like.
_PASSWORD = re.compile(r"(?:(?<=://)|(?<=git\+))([^\s/?#@:\[\]]*):(?:[^\s/?#]*|(?!\d*(?:[/?#]|$))\S*)@")
# Tokens of GitHub and GitLab, which their own instructions put in the place of the user name.
_TOKEN_NAME = re.compile(r"(?<=://)(?:gh[a-z]_|github_pat_|glpat-)[^\s/?#@]*@")
# HTTP userinfo can itself be a token, with no colon or recognizable prefix.
_HTTP_USERINFO = re.compile(r"(https?://)[^\s/?#<>]*@", re.IGNORECASE)
_HTTP_SOURCE_USERINFO = re.compile(r"(\A(?:git\+)? *https?://)[^/?#]*@", re.IGNORECASE)
_GIT_QUERY = re.compile(r"(git\+[^\s?#]*)\?[^\s#]*")


def without_password(text: str) -> str:
    """Remove HTTP userinfo, other passwords and known tokens, and queries in git sources."""
    text = _TOKEN_NAME.sub("", text)
    text = _PASSWORD.sub(lambda found: found[1] and f"{found[1]}@", text)
    if "@" in text:
        # URL splitting ignores these characters, even inside the scheme or authority.
        compact = text.translate(str.maketrans("", "", "\t\r\n"))
        shown = _HTTP_SOURCE_USERINFO.sub(r"\1", compact)
        if shown != compact:
            text = shown
    return _GIT_QUERY.sub(r"\1", _HTTP_USERINFO.sub(r"\1", text))


def refuse_private_source(source: str) -> None:
    """Refuse credentials or a query in a source that would be recorded or passed to git."""
    shown = without_password(source)
    if shown != source:
        raise KernelError("unsupported_source", "The address has credentials or a query in it, and FlowKit would "
                          f"record it in files that others read. Leave them out: {shown}. Set up access in git "
                          "with its credential helper or an SSH key.", source=shown)


def load_source_yaml(text: str, file: str) -> dict:
    """Read YAML with extension sources, keeping private addresses out of syntax errors."""
    try:
        return yaml.load(text, source=file)
    except KernelError as exc:
        # A YAML parser can quote only the beginning of a long line, before the end of the userinfo.
        if exc.code != "invalid_yaml" or without_password(text) == text:
            raise
        mark = getattr(exc.__cause__, "problem_mark", None)
        location = {"line": mark.line + 1, "column": mark.column + 1} if mark else {
            key: exc.details[key] for key in ("line", "column") if key in exc.details}
        raise KernelError("invalid_yaml", f"Invalid YAML in {file}. Fix its syntax and remove any credentials from "
                          "extension sources.", source=file, **location) from exc


@dataclass(frozen=True)
class Fetched:
    """An extension folder available while its source is open, and the text to record for it.

    ``relative`` tells that a person named a local folder relative to where they were, so that
    projects may do so too.
    """

    folder: Path
    source: str
    relative: bool = False


class SourceKind(Protocol):
    """One way to obtain an extension folder."""

    name: str

    def accepts(self, source: str) -> bool:
        """Tell whether this kind understands the source text."""

    def fetch(self, source: str, base: Path, extension_id: str | None) -> ContextManager[Fetched]:
        """Provide the folder. ``base`` anchors relative paths; the id is known when restoring."""


class FolderSource:
    """A local folder path."""

    name = "folder"

    def accepts(self, source: str) -> bool:
        """Accept any text that is not a URL."""
        return "://" not in source

    @contextmanager
    def fetch(self, source: str, base: Path, extension_id: str | None) -> Iterator[Fetched]:
        """Use the folder in place."""
        folder = real_path(base, source)
        if not folder.is_dir():
            raise KernelError("source_failed", f"No extension folder at {folder}.", source=source)
        yield Fetched(folder, str(folder), relative=not os.path.isabs(source))


class GitSource:
    """``git+<url>[@ref][#subdir]`` fetched with the system ``git``."""

    name = "git"

    def accepts(self, source: str) -> bool:
        """Accept the ``git+`` prefix."""
        return source.startswith("git+")

    @contextmanager
    def fetch(self, source: str, base: Path, extension_id: str | None) -> Iterator[Fetched]:
        """Fetch only the selected revision into a temporary folder."""
        url, ref, subdir = parse_git(source)
        with TemporaryDirectory(prefix="flowkit-git-") as temporary:
            checkout = Path(temporary).resolve() / "checkout"
            self._git("init", "--quiet", str(checkout), source=source)
            self._git("-C", str(checkout), "fetch", "--quiet", "--depth", "1", "--no-tags", "--", url, ref,
                      source=source)
            self._git("-C", str(checkout), "checkout", "--quiet", "--detach", "FETCH_HEAD", source=source)
            yield Fetched(checked_path(checkout / subdir, directory=True), source)

    @staticmethod
    def _git(*arguments: str, source: str) -> None:
        environ = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": ":".join(_GIT_SCHEMES)}
        # Variables of a surrounding git command would redirect ours to another repository.
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            environ.pop(key, None)
        try:
            done = subprocess.run(["git", *arguments], env=environ, stdin=subprocess.DEVNULL, capture_output=True,
                                  text=True, errors="replace", timeout=_GIT_TIMEOUT, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise KernelError("source_failed", f"Cannot run git: {without_password(str(exc))}", source=source) from exc
        if done.returncode:
            # An address may get a password from the configuration of git.
            raise KernelError("source_failed", f"git failed: {without_password(done.stderr).strip()[-1000:]}",
                              source=source)


def parse_git(source: str) -> tuple[str, str, str]:
    """Split a git source into URL, revision and folder inside the repository."""
    refuse_private_source(source)
    wrong = KernelError("unsupported_source", "Expected git+<url>[@ref][#folder] with one of the schemes "
                        f"{', '.join(_GIT_SCHEMES)}.", source=without_password(source))
    try:
        parts = urlsplit(source[len("git+"):])
    except ValueError as exc:
        raise wrong from exc
    path, at, ref = parts.path.rpartition("@")
    if not at:
        path, ref = parts.path, ""
    if parts.scheme in ("http", "https") and "@" in parts.netloc:
        raise KernelError("unsupported_source", "Remove user information from the HTTP(S) address and configure "
                          "access in git.", source="git+<url>")
    if parts.scheme not in _GIT_SCHEMES or not path or parts.query or ref.startswith("-") or ":" in ref:
        raise wrong
    subdir = relative_path(parts.fragment, "folder inside the repository") if parts.fragment else "."
    return urlunsplit((parts.scheme, parts.netloc, path, "", "")), ref or "HEAD", subdir


class BundledSource:
    """An extension shipped with FlowKit: ``bundled:<id>``, or ``bundled`` when the id is known."""

    name = BUNDLED

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def accepts(self, source: str) -> bool:
        """Accept ``bundled`` and ``bundled:<id>``."""
        return source == BUNDLED or source.startswith(f"{BUNDLED}:")

    @contextmanager
    def fetch(self, source: str, base: Path, extension_id: str | None) -> Iterator[Fetched]:
        """Use the folder inside the FlowKit distribution."""
        identifier = source.partition(":")[2] or extension_id
        if not is_name(identifier) or not (self.directory / str(identifier)).is_dir():
            raise KernelError("source_failed", "Name a bundled extension as bundled:<id>.", source=source)
        yield Fetched(self.directory / str(identifier), BUNDLED)


class Sources:
    """An ordered registry of source kinds; the first one that accepts a source is used."""

    def __init__(self, kinds: Sequence[SourceKind]) -> None:
        self.kinds = tuple(kinds)

    def register(self, kind: SourceKind) -> None:
        """Add a kind that is asked before the present ones, because a folder accepts almost any text."""
        self.kinds = (kind, *self.kinds)

    def find(self, source: str) -> SourceKind | None:
        """Find the registered kind for a source without fetching it."""
        return next((kind for kind in self.kinds if kind.accepts(source)), None)

    def fetch(self, source: str, *, base: Path, extension_id: str | None = None) -> ContextManager[Fetched]:
        """Open a source with the kind that understands it. Refuse credentials before asking for the files."""
        refuse_private_source(source)
        kind = self.find(source)
        if kind is not None:
            return kind.fetch(source, base, extension_id)
        shown = source.partition("?")[0]
        raise KernelError("unsupported_source", f"Unknown extension source {shown!r}.", source=shown,
                          kinds=[kind.name for kind in self.kinds])


def default_sources(bundled: Path) -> Sources:
    """The kinds FlowKit supports by itself."""
    return Sources((GitSource(), BundledSource(bundled), FolderSource()))
