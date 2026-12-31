"""The service manager of systemd for one user."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
from typing import Any, Mapping

from ..errors import KernelError
from ..io.files import write_text
from .services import Service

_SYSTEMCTL = "systemctl"
_SECONDS = 60
_UNIT = """\
# Written by flowkit service-enable; flowkit service-disable removes it.
[Unit]
Description={description}
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
Type=exec
{environment}ExecStart={command}
KillMode=mixed
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
"""


class SystemdUser:
    """Units in the folder of the user, handled with ``systemctl --user``."""

    name = "systemd"

    def __init__(self, environment: Mapping[str, str]) -> None:
        self._environment = environment

    @property
    def _folder(self) -> Path:
        given = self._environment.get("XDG_CONFIG_HOME")
        home = Path(given) if given and os.path.isabs(given) else Path.home() / ".config"
        return home / "systemd/user"

    def available(self) -> bool:
        """Tell whether the manager of the user answers; in a container it often does not."""
        if shutil.which(_SYSTEMCTL, path=self._environment.get("PATH")) is None:
            return False
        return self._run("show-environment").returncode == 0

    def enable(self, service: Service) -> dict[str, Any]:
        """Write the unit, start it and let it start with every session of the user."""
        self._folder.mkdir(parents=True, exist_ok=True)
        unit = f"{service.id}.service"
        write_text(self._folder.resolve(), unit, _UNIT.format(
            description=_plain(service.description), command=" ".join(map(_quoted, service.command)),
            environment="".join(f"Environment={_quoted(f'{name}={value}', variable=False)}\n"
                                for name, value in service.environment.items())))
        try:
            self._ask("daemon-reload")
            self._ask("enable", unit)
            self._ask("restart", unit)
        except KernelError:
            self.disable(service.id)
            raise
        return {"unit": str(self._folder / unit), "log": f"journalctl --user -u {unit}"}

    def disable(self, service: str) -> bool:
        """Stop the unit and remove it."""
        unit = f"{service}.service"
        if not self.enabled(service):
            return False
        self._run("disable", "--now", unit)
        (self._folder / unit).unlink(missing_ok=True)
        self._ask("daemon-reload")
        return True

    def enabled(self, service: str) -> bool:
        """Tell whether the unit exists."""
        return (self._folder / f"{service}.service").is_file()

    def _ask(self, *words: str) -> None:
        done = self._run(*words)
        if done.returncode:
            raise KernelError("service_failed", f"systemctl --user {' '.join(words)} failed: {done.stderr.strip()}",
                              command=[_SYSTEMCTL, "--user", *words])

    def _run(self, *words: str) -> subprocess.CompletedProcess[str]:
        command = [_SYSTEMCTL, "--user", *words]
        try:
            return subprocess.run(command, env=dict(self._environment), capture_output=True, text=True, check=False,
                                  timeout=_SECONDS)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return subprocess.CompletedProcess(command, 1, "", str(exc))


def _plain(text: str) -> str:
    """Write a description on one line. A percent sign is a placeholder in a unit."""
    return " ".join(text.split()).replace("%", "%%")


def _quoted(word: str, variable: bool = True) -> str:
    """Quote a word of a unit. ``variable`` tells that a dollar sign would start a variable there."""
    if not word.isprintable():
        raise KernelError("service_failed", f"systemd cannot take {word!r}, because it has a control character.")
    text = word.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
    return f'"{text.replace("$", "$$") if variable else text}"'
