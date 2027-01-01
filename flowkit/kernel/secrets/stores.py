"""Where secrets lie: a file for each, found by its name in the project and then with the user."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import shlex
import stat
from typing import Literal, Sequence

from ..errors import KernelError
from ..io.files import MAX_FILE_BYTES, read_bytes, write_bytes
from ..io.git import ignore_folder
from ..io.paths import SECRETS_FOLDER, join, secret_name

Place = Literal["project", "user"]
PLACES: tuple[Place, ...] = ("project", "user")
# An environment variable cannot hold much more.
MAX_VALUE_BYTES = 64 * 1024
# Files that say something about the folder and are no secrets.
_ABOUT_FOLDER = frozenset({".gitignore", ".gitattributes", ".gitkeep"})


def set_command(name: str, place: Place = "project") -> str:
    """Return the command with which a person stores a secret."""
    return f"flowkit set-secret {shlex.quote(name)}" + (" --user" if place == "user" else "")


def _not_a_store(place: Place, folder: Path) -> KernelError:
    """Say what is wrong with a store that is no folder itself, and how a person repairs it."""
    is_link, quoted = folder.is_symlink(), shlex.quote(str(folder))
    if is_link and folder.is_dir():
        way = (f"Put a real folder with the files there: rm {quoted} && cp -a "
               f"{shlex.quote(os.path.realpath(folder))} {quoted}")
        way += f". Then make sure that git ignores {folder.name}/." if place == "project" else ""
    else:
        way = "Remove it; flowkit set-secret creates the folder."
    return KernelError("invalid_secret", f"The {place} store {folder} is a {'link' if is_link else 'file'}, not a "
                       f"folder, so no secret is taken from it or put into it. {way}", store=place, path=str(folder))


@dataclass(frozen=True)
class SecretFile:
    """A secret that is there. ``folder`` is its store and ``path`` the file itself, both with links followed."""

    name: str
    place: Place
    folder: Path
    path: Path

    def content(self, max_bytes: int = MAX_FILE_BYTES) -> bytes:
        """Return the bytes of the file."""
        return read_bytes(self.folder, self.path.relative_to(self.folder).as_posix(), max_bytes=max_bytes)

    def value(self) -> str:
        """Return the text of the secret without space around it. An error never shows any of it."""
        try:
            text = self.content(MAX_VALUE_BYTES).decode("utf-8").strip()
        except UnicodeError:
            raise self._unusable("is not text") from None
        except KernelError as exc:
            if exc.code != "file_too_large":
                raise
            raise self._unusable(f"is larger than {MAX_VALUE_BYTES // 1024} KiB") from None
        if not text or "\0" in text:
            raise self._unusable("is empty" if not text else "is not text")
        return text

    def _unusable(self, reason: str) -> KernelError:
        command = set_command(self.name, self.place)
        return KernelError("invalid_secret", f"The secret {self.name} ({self.place} store) {reason}, so it cannot be "
                           f"handed over as a value. A person can store it again in a terminal with: {command}",
                           secret=self.name, store=self.place, command=command)


class Stores:
    """The folder ``.secrets`` of a project, if there is one, and the folder ``secrets`` of the user."""

    def __init__(self, project: Path | None, user: Path) -> None:
        self._folders: dict[Place, Path] = {"user": user}
        if project is not None:
            self._folders["project"] = project / SECRETS_FOLDER

    def _folder(self, place: Place) -> Path | None:
        """Return the real folder of a store, or ``None`` when there is none."""
        folder = self._folders.get(place)
        if folder is None:
            return None
        try:
            status = folder.lstat()
        except FileNotFoundError:
            return None
        if not stat.S_ISDIR(status.st_mode):
            raise _not_a_store(place, folder)
        return Path(os.path.realpath(folder))

    def find(self, name: str, places: Sequence[Place] = PLACES) -> SecretFile | None:
        """Return a secret from the first of the stores that has it."""
        secret_name(name)
        return next((found for place in places if (found := self._in(place, name)) is not None), None)

    def _in(self, place: Place, name: str) -> SecretFile | None:
        folder = self._folder(place)
        if folder is None:
            return None
        path = Path(os.path.realpath(folder / name))
        if not path.is_relative_to(folder):
            raise KernelError("invalid_secret", f"The secret {name} ({place} store) is a link that leads out of its "
                              "store. Put the file itself there.", secret=name, store=place)
        return SecretFile(name, place, folder, path) if path.is_file() else None

    def names(self, place: Place) -> list[str]:
        """List the names of all secrets in a store, sorted."""
        folder = self._folder(place)
        if folder is None:
            return []
        found = []
        for parent, _, files in os.walk(folder):
            inner = Path(parent).relative_to(folder).as_posix()
            found += [join(inner, file) for file in files if file not in _ABOUT_FOLDER]
        return sorted(name for name in found if self._usable(place, name))

    def _usable(self, place: Place, name: str) -> bool:
        try:
            name.encode("utf-8")
            secret_name(name)
            return self._in(place, name) is not None
        except (KernelError, UnicodeError):
            return False

    def destination(self, place: Place, name: str) -> tuple[Path, bool]:
        """Return the file that :meth:`save` would write and whether it is there already."""
        folder = self._folders.get(place)
        if folder is None:
            raise KernelError("project_not_found", "No FlowKit project here. Choose its root, or store the secret for "
                              "all your projects with --user.")
        self._folder(place)
        path = folder / secret_name(name)
        if path.name in _ABOUT_FOLDER:
            raise KernelError("invalid_path", f"{path.name} says something about the folder it lies in and is no "
                              "secret. Choose another name.", path=name)
        return path, os.path.lexists(path)

    def save(self, place: Place, name: str, content: bytes) -> Path:
        """Write a secret as a file only the user can read. A project store that is new is kept out of git;
        one that is there already is left as it is."""
        path, _ = self.destination(place, name)
        folder = self._folders[place]
        if place == "user":
            folder.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        elif not os.path.lexists(folder):
            ignore_folder(folder.parent, folder.name)
        write_bytes(folder.parent, join(folder.name, name), content, private=True)
        return path
