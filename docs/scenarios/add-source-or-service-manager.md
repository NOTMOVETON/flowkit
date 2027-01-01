# How do I add a source of extensions or a service manager?

Both are small classes that you put into a list of the kernel. A source of extensions gets a text such as `team:reading-list` and provides a folder; FlowKit checks, copies and approves that folder as any other. A service manager starts a program of an extension with the session of the user and stops it again; FlowKit does the checks and the permissions. Neither class decides what is allowed.

The two have nothing to do with each other, but they are added in the same way. The example is a robotics team. Its extensions lie in a folder on a shared disk, whose place differs from machine to machine, and its lab computers run `runit` instead of `systemd`. You work in a clone of FlowKit in `~/flowkit` and try things in the project `~/trial`, which has the instance `robotics`. The shared folder is `~/shared/extensions` here and holds the extension `reading-list`.

<!-- setup
shim="$(command -v flowkit)"
repo="$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$shim")"
python="$(sed -n '1s/^#!//p' "$shim")"
mkdir -p ~/flowkit/tests ~/flowkit/docs/reference
cp -r "$repo/flowkit" "$repo/scripts" "$repo/pyproject.toml" ~/flowkit/
cp -r "$repo/tests/kernel" "$repo/tests/adapters" ~/flowkit/tests/
cp -r "$repo/docs/reference/commands" ~/flowkit/docs/reference/
find ~/flowkit -name __pycache__ -prune -exec rm -r {} +
sed -i "3s|'.*'|'$HOME/flowkit'|" "$shim"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$HOME/flowkit' exec '$python' -B \"\$@\""; } > "$(dirname "$shim")/python"
chmod +x "$(dirname "$shim")/python"
mkdir -p ~/trial && cd ~/trial
flowkit init
mkdir -p robotics/claims
printf '# Захват\n\n## Почему проскальзывает\n\nГладкая накладка.\n\n## Что проверить\n\n### Сила\n' > robotics/claims/grip.md
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit register robotics claims/grip.md --about "Why the gripper slips"
mkdir -p ~/shared/extensions && cp -r "$repo/examples/extensions/reading-list" ~/shared/extensions/
cd ~/flowkit
-->
## A source of extensions

FlowKit knows three kinds: a git address, `bundled:` for what comes with the program, and a local folder. A path to the shared folder would work at once. But `flowkit.yaml` would then record a path that is wrong on the next machine. A source with a name of its own solves this: the project records `team:reading-list`, and each machine knows where the team folder is.

This is `flowkit/kernel/extensions/team.py`:

<!-- file: flowkit/kernel/extensions/team.py -->
```python
"""Extensions from the shared folder of a team: ``team:<name>``."""

from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
from typing import Iterator

from ..errors import KernelError
from ..fields import is_name
from .sources import Fetched

_PREFIX = "team:"


class TeamSource:
    """Folders below the one that ``TEAM_EXTENSIONS`` names."""

    name = "team"

    def accepts(self, source: str) -> bool:
        """Accept the texts that begin with ``team:``."""
        return source.startswith(_PREFIX)

    @contextmanager
    def fetch(self, source: str, base: Path, extension_id: str | None) -> Iterator[Fetched]:
        """Provide the folder in place."""
        shared, name = os.environ.get("TEAM_EXTENSIONS"), source.removeprefix(_PREFIX)
        if not shared:
            raise KernelError("source_failed", "Set TEAM_EXTENSIONS to the shared folder of the team.", source=source)
        if not is_name(name) or not (Path(shared) / name).is_dir():
            raise KernelError("source_failed", f"The team folder {shared} has no extension {name!r}.", source=source)
        yield Fetched((Path(shared) / name).resolve(), source)
```

| Member | What it does |
|---|---|
| `name` | Appears in the message about a text that no source understands |
| `accepts(source)` | Looks at the text only. It is asked for every source text, so it must not open anything |
| `fetch(source, base, extension_id)` | A context manager. The folder has to exist until the `with` block ends. A source that downloads makes a temporary folder and removes it after the `yield`, as `GitSource` does. `base` is the folder that a relative path is meant from. `extension_id` is known when a project restores its extensions, and `None` at a first installation |

`Fetched` holds the folder and the text to record. The text may differ from what the person typed: the kind for local folders turns a relative path into a full one. Never put a password into it, because `flowkit.yaml` is shared. An address that a person types with a password in it, `<scheme>://<user>:<password>@…`, is refused before your code sees it.

Try it before you change anything else. `setup=` puts the class into the kernel of one call. This is `~/trial/team.py`:

<!-- file: ../trial/team.py -->
```python
import sys

from flowkit.kernel.api import dispatch, dump
from flowkit.kernel.extensions.team import TeamSource

command, source = sys.argv[1], sys.argv[2:]
answer = dispatch(command, {"source": source[0]} if source else {}, session="s-1", human=True,
                  setup=lambda kernel: kernel.sources.register(TeamSource()))
print(dump(answer.get("error", {"ok": answer["ok"]})))
```

`human=True` answers the question that a person would be asked. Use it only in a trial project with a FlowKit home of its own.

<!-- run -->
```sh
cd ~/trial
export TEAM_EXTENSIONS=~/shared/extensions
python team.py install team:reading-list
flowkit connect reading-list robotics/reading --name reading --description "What we read about grippers" > /dev/null
grep -A6 "reading-list:" flowkit.yaml
```

<!-- output -->
```
ok: true

  reading-list:
    version: 1.0.0
    source: team:reading-list
    digest: <digest>
```

The project records `team:reading-list` and no path. A second FlowKit home shows what happens on another machine, which has the project and not the extension:

<!-- run -->
```sh
cd ~/trial
export TEAM_EXTENSIONS=~/shared/extensions FLOWKIT_HOME=~/second-machine
python team.py allow > /dev/null
flowkit status | grep "code:" | sort -u
python team.py sync
flowkit status | grep "address:"
```

<!-- output -->
```
    code: extension_not_installed
ok: true

- address: robotics
- address: robotics.reading
```

`sync` gave the recorded text to the source again and installed what it got. The folder must hold the id and the version that `flowkit.yaml` names, and the files whose digest stands there: if somebody changes the shared folder under the same version, `sync` refuses it with `source_mismatch`. A source that can name an exact state should put it into its text, as the git source does with `@<tag>`, so that it goes on giving the recorded files.

`register` puts the new kind before the present ones. This matters: the kind for local folders accepts every text without `://`, `team:reading-list` too, and would look for a folder of this name. An object at the end of the list would never be asked.

**To make it permanent,** add the object to `default_sources()` in `flowkit/kernel/extensions/sources.py`, before `FolderSource()`. The command `flowkit` never passes `setup=`, so without this step the kind exists only in your script.

**You are done when** a machine without the extension restores it with `flowkit sync`, and `flowkit status` lists the instance as working.

### When the source cannot be reached

<!-- run -->
```sh
cd ~/trial
python team.py install team:reading-list
TEAM_EXTENSIONS=~/shared/extensions python team.py install team:welding
```

<!-- output -->
```
code: source_failed
message: Set TEAM_EXTENSIONS to the shared folder of the team.
details:
  source: team:reading-list

code: source_failed
message: The team folder /home/you/shared/extensions has no extension 'welding'.
details:
  source: team:welding
```

Nothing was installed or recorded. The extension that is installed already goes on working, because FlowKit uses its own copy and not the shared folder. Only installing and `sync` need the source. Raise a `KernelError` with the code `source_failed` for everything that can go wrong here, and say what helps.

## A service manager

`flowkit service-enable` hands a program of an extension to the service manager of the system. FlowKit has one for `systemd`. `runit` is another: its program `runsvdir` watches a folder and keeps running what the file `run` in each subfolder starts.

This is `flowkit/kernel/programs/runit.py`:

<!-- file: ../flowkit/flowkit/kernel/programs/runit.py -->
```python
"""The service manager runit with a service folder of one user."""

from __future__ import annotations

from pathlib import Path
import shlex
import shutil
from typing import Any

from .services import Service


class RunitUser:
    """One folder with a file ``run`` for each service. ``runsvdir`` watches them."""

    name = "runit"

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def available(self) -> bool:
        """Tell whether this user has a service folder."""
        return self._folder.is_dir()

    def enable(self, service: Service) -> dict[str, Any]:
        """Write the folder of a service; runsvdir finds it and starts the program."""
        self.disable(service.id)
        draft = self._folder / f".{service.id}"
        shutil.rmtree(draft, ignore_errors=True)
        draft.mkdir()
        run = draft / "run"
        variables = [f"{name}={value}" for name, value in service.environment.items()]
        run.write_text(f"#!/bin/sh\nexec {shlex.join(['env', *variables, *service.command])}\n", encoding="utf-8")
        run.chmod(0o700)
        draft.rename(self._folder / service.id)
        return {"folder": str(self._folder / service.id)}

    def disable(self, service: str) -> bool:
        """Remove the folder; runsvdir then stops the program."""
        if not self.enabled(service):
            return False
        shutil.rmtree(self._folder / service)
        return True

    def enabled(self, service: str) -> bool:
        """Tell whether the service has a folder."""
        return (self._folder / service).is_dir()
```

| Member | What it has to do |
|---|---|
| `name` | The person sees it in the question |
| `available()` | Tell whether this machine has the manager and it works. It is asked at every `service-enable`, never by agents |
| `enable(service)` | Start the program now and whenever the user logs in. It may be called for a service that exists; the new one then replaces it. What it returns is added to the answer, so say where the log is |
| `disable(id)` | Stop and forget it. Return `False` for a service that this manager does not know, without an error |
| `enabled(id)` | Answer quickly. `flowkit programs` asks it for every program, and agents call that often |

A `Service` has an `id` made of the program and a digest, a `description` in one line, the `command` as a list with a full path first, and the `environment`. This holds only `PATH` and `FLOWKIT_HOME`, and never a secret: the program gets its secrets from FlowKit when it starts. Quote every word of the command. Paths have spaces.

The script `~/trial/keep.py` tries it. It replaces the whole list, so the `systemd` of your computer is never asked:

<!-- file: ../trial/keep.py -->
```python
from pathlib import Path
import sys

from flowkit.kernel.api import dispatch, dump
from flowkit.kernel.programs.runit import RunitUser


def setup(kernel):
    kernel.service_managers[:] = [RunitUser(Path.home() / "service")]


answer = dispatch(sys.argv[1], {"instance": "robotics.reading", "program": "board"}, human=True, setup=setup)
print(dump(answer.get("error") or {key: answer[key] for key in ("program", "manager", "changed") if key in answer}))
listed = dispatch("programs", {}, setup=setup)["programs"]
print(dump({"service": [item["service"] for item in listed]}))
```

<!-- run -->
```sh
cd ~/trial
mkdir ~/service
python keep.py service-enable
cat ~/service/flowkit-board-*/run | grep -o "robotics.reading board"
echo "--- and off"
python keep.py service-disable
ls ~/service
```

<!-- output -->
```
program: board
manager: runit

service:
- true

robotics.reading board
--- and off
program: board
changed: true

service:
- false
```

The command in the file is `flowkit run robotics.reading board --root <project>`, with full paths. The manager starts FlowKit and not the program itself, so the usual checks are made at every start: is the project approved, is the code of the extension approved, has the person agreed to this service. If one fails, the program does not start. Your class cannot weaken this and does not have to care about it.

**To make it permanent,** put the object into the list `service_managers` in `flowkit/kernel/api.py`, and think about its place. `service-enable` takes the first manager that is available. An object after `SystemdUser` is used only on machines where `systemd` does not answer, which is right for `runit`. A manager that shall win over `systemd` stands before it. `service-disable` asks all of them, so a service that was made by one manager is also removed when another is now first.

**You are done when** the program answers after you log out and in, and `flowkit service-disable` stops it. The example above shows only what FlowKit and the class do. Whether the system really starts the program can be seen only on a machine with that manager.

### When no manager is available

<!-- run -->
```sh
cd ~/trial
rmdir ~/service
python keep.py service-enable
```

<!-- output -->
```
code: service_unavailable
message: 'This machine has no service manager that FlowKit can use. Start the program yourself: flowkit run robotics.reading board'
details:
  command: flowkit run robotics.reading board

service:
- false
```

Nothing was allowed or written, and the message names the command that works without a manager. If `enable` fails halfway, clean up what it has written and raise a `KernelError` with the code `service_failed`. FlowKit then takes back the permission that it had stored for the service.

## Tests

For a source, `tests/kernel/test_kernel_replacement.py` has a complete test with an invented kind `shelf:`, from the installation to the restoring on another computer. For a manager, look at `tests/kernel/programs/test_kernel_services.py`. No test may talk to the real manager of the computer: give the folder to the constructor, as here, or put a false program first in `PATH`, as the fixture `systemctl` does.

What a person sees of the two is described in [How do I install an extension and connect it to a folder?](connect-extension.md) and [How do I keep a program running after a restart?](keep-program-running.md)
