"""The agent environments FlowKit has a wrapper for.

A wrapper translates between one environment, its *host*, and the code all wrappers share. To add a
host, write one module with a subclass of :class:`~flowkit.adapters.common.host.Host` and name the
class in ``HOSTS`` below. ``flowkit hook <name>`` and ``flowkit mcp <name>`` then work for it. The
defaults of ``Host`` describe an environment that tells FlowKit nothing, so a module overrides only
what its environment offers:

``name``
    Used on the command line and as the first part of every session key.
``hook(event, payload, services) -> Reply``
    Answers a hook event; unknown events get an empty ``Reply``. An implementation reads the ids, the
    folder and the edited files out of the payload and passes them on: ``session_entry`` and
    ``worker_entry`` for a starting agent, ``register_edits`` after an edit, ``watch_paths`` and
    ``change_result`` where files are watched. ``context_reply`` builds the JSON answer.
``call_key(meta)``, ``process_key(environ)``
    The session key of an MCP call: from the call itself, else from the environment of the server.
    Both build it with ``agent_key``, so that a hook and a call of one agent have the same key.
    A shell command without ``--session`` and ``FLOWKIT_SESSION`` asks ``process_key`` too.
``fills_session_key``
    Set it when ``hook`` puts the key into every tool call. Then no text names a key; else the texts of
    ``session_entry`` and ``worker_entry`` give it to the agent, which passes it on.
``process_folder(environ)``
    The folder an MCP server was started for, or ``None`` when it says nothing about the project.
``call_seconds``, ``tool_meta``
    How long an MCP call may take, and extra ``_meta`` of tools by command name.

A module holds formats and limits of its environment only. What every environment needs belongs into
``common``, and what an agent without any wrapper needs belongs into the kernel.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Mapping

from .claude import ClaudeHost
from .codex import CodexHost
from .common.host import Host

HOSTS: Mapping[str, Host] = MappingProxyType({host.name: host for host in (ClaudeHost(), CodexHost())})
