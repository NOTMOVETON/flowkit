"""The agent environments FlowKit has a wrapper for. A new one is a package and a line here."""

from __future__ import annotations

from types import MappingProxyType
from typing import Mapping

from .claude import ClaudeHost
from .codex import CodexHost
from .common.host import Host

HOSTS: Mapping[str, Host] = MappingProxyType({host.name: host for host in (ClaudeHost(), CodexHost())})
