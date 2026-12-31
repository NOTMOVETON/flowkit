"""The kinds of state parts that FlowKit comes with."""

from __future__ import annotations

from types import MappingProxyType
from typing import Mapping

from .document import DocumentKind
from .parts import Kind
from .records import RecordsKind
from .works import WorksKind

KINDS: Mapping[str, Kind] = MappingProxyType(
    {"works": WorksKind(), "records": RecordsKind(), "document": DocumentKind()})
