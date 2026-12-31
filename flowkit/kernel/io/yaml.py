"""The JSON-compatible YAML dialect: safe reading, canonical writing, careful editing."""

from __future__ import annotations

from io import StringIO
import math
import re
from typing import Any, Callable

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.error import YAMLError as RoundTripError
import yaml
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

from ..errors import KernelError

MAX_DEPTH = 100
MAX_NODES = 100_000
_NO_WRAP = 1_000_000

_STRING = "tag:yaml.org,2002:str"
_NULL = "tag:yaml.org,2002:null"
_BOOL = "tag:yaml.org,2002:bool"
_INT = "tag:yaml.org,2002:int"
_FLOAT = "tag:yaml.org,2002:float"
_MAP = "tag:yaml.org,2002:map"
_SEQ = "tag:yaml.org,2002:seq"
_NON_FINITE = "tag:flowkit.dev,2026:non-finite"

_MERGE_MARK = re.compile(r"^(?:<{7}|>{7}) ", re.MULTILINE)
_INTEGER = re.compile(r"-?(?:0|[1-9][0-9]*)\Z")
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z")


class _Loader(yaml.BaseLoader):
    yaml_implicit_resolvers = {}


_Loader.add_implicit_resolver(_NULL, re.compile(r"(?:null|~)?\Z"), ["n", "~", ""])
_Loader.add_implicit_resolver(_BOOL, re.compile(r"(?:true|false)\Z"), ["t", "f"])
_Loader.add_implicit_resolver(_INT, _INTEGER, list("-0123456789"))
_Loader.add_implicit_resolver(_FLOAT, _NUMBER, list("-0123456789"))
_Loader.add_implicit_resolver(
    _NON_FINITE, re.compile(r"[+-]?\.(?:nan|inf)\Z", re.IGNORECASE), list(".+-"))


class _Tree:
    """Convert composed nodes to plain values within the dialect limits."""

    def __init__(self, source: str | None) -> None:
        self.source = source
        self.nodes = 0
        self.active: set[int] = set()

    def error(self, node: Node, path: tuple[str, ...], message: str) -> KernelError:
        pointer = "".join("/" + part.replace("~", "~0").replace("/", "~1") for part in path)
        return KernelError("invalid_yaml", f"Invalid YAML: {message}", source=self.source, pointer=pointer,
                           line=node.start_mark.line + 1, column=node.start_mark.column + 1)

    def convert(self, node: Node, path: tuple[str, ...] = ()) -> Any:
        self.nodes += 1
        if self.nodes > MAX_NODES or len(path) > MAX_DEPTH:
            raise self.error(node, path, f"more than {MAX_NODES} values or {MAX_DEPTH} levels")
        if id(node) in self.active:
            raise self.error(node, path, "cyclic alias")
        self.active.add(id(node))
        try:
            if isinstance(node, ScalarNode):
                return self.scalar(node, path)
            if isinstance(node, SequenceNode) and node.tag == _SEQ:
                return [self.convert(value, (*path, str(index))) for index, value in enumerate(node.value)]
            if isinstance(node, MappingNode) and node.tag == _MAP:
                return self.mapping(node, path)
            raise self.error(node, path, f"unsupported tag {node.tag!r}")
        finally:
            self.active.remove(id(node))

    def scalar(self, node: ScalarNode, path: tuple[str, ...]) -> Any:
        value = node.value
        if node.tag == _STRING:
            return value
        if node.tag == _NULL and value in {"", "null", "~"}:
            return None
        if node.tag == _BOOL and value in {"true", "false"}:
            return value == "true"
        try:
            if node.tag == _INT and _INTEGER.fullmatch(value):
                return int(value)
            if node.tag == _FLOAT and _NUMBER.fullmatch(value):
                number = float(value)
                if math.isfinite(number):
                    return number
        except ValueError as exc:
            raise self.error(node, path, f"invalid number {value!r}") from exc
        raise self.error(node, path, f"unsupported scalar {value!r} ({node.tag})")

    def mapping(self, node: MappingNode, path: tuple[str, ...]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key_node, value_node in node.value:
            if not isinstance(key_node, ScalarNode) or key_node.tag != _STRING:
                raise self.error(key_node, path, "mapping keys must be strings")
            key = key_node.value
            key_path = (*path, key)
            if key == "<<":
                raise self.error(key_node, key_path, "merge keys are unsupported")
            if key in result:
                raise self.error(key_node, key_path, f"duplicate key {key!r}")
            result[key] = self.convert(value_node, key_path)
        return result


def _unicode_scalars(value: Any) -> Any:
    """Combine valid surrogate pairs that escaped JSON strings leave in the reader."""
    if isinstance(value, str):
        return value.encode("utf-16-le", errors="surrogatepass").decode("utf-16-le")
    if isinstance(value, list):
        return [_unicode_scalars(item) for item in value]
    if isinstance(value, dict):
        normalized = {_unicode_scalars(k): _unicode_scalars(v) for k, v in value.items()}
        if len(normalized) != len(value):
            raise KernelError("invalid_yaml", "Invalid YAML: duplicate Unicode key.")
        return normalized
    return value


def check_merged(text: str, source: str | None) -> None:
    """Refuse a file in which git left the marks of a merge that nobody has finished."""
    if _MERGE_MARK.search(text):
        file = source or "<file>"
        raise KernelError("unresolved_merge", f"Unresolved git merge in {file}. Either run flowkit setup-git and "
                          f"then: git checkout --merge -- {file}. Or write the three versions (git show :1:./{file}, "
                          f":2: and :3:) into files of the project, run flowkit merge-file <base> <ours> <theirs> "
                          f"{file} and put the result in its place.", source=source)


def load_value(text: str, *, source: str | None = None) -> Any:
    """Read one YAML value of any kind; an empty text is ``None``."""
    try:
        root = yaml.compose(text, Loader=_Loader)
    except (UnicodeError, yaml.YAMLError, RecursionError, TypeError) as exc:
        check_merged(text, source)
        raise KernelError("invalid_yaml", f"Invalid YAML: {exc}", source=source) from exc
    if root is None:
        return None
    try:
        value = _Tree(source).convert(root)
        # Double-quoted escapes can introduce unpaired surrogates into valid UTF-8 files.
        return _unicode_scalars(value) if "\\u" in text or "\\U" in text else value
    except UnicodeError as exc:
        raise KernelError("invalid_yaml", "Invalid YAML: invalid Unicode escape.", source=source) from exc


def is_literal(text: str) -> bool:
    """Tell whether an unquoted text means ``true``, ``false``, ``null`` or a number."""
    return text in {"true", "false", "null"} or _NUMBER.fullmatch(text) is not None


def load(text: str, *, source: str | None = None) -> dict[str, Any]:
    """Read a YAML document that must be a mapping."""
    value = load_value(text, source=source)
    if not isinstance(value, dict):
        raise KernelError("invalid_yaml", "Expected a YAML mapping.", source=source)
    return value


class _Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data: Any) -> bool:
        return True

    def represent_text(self, data: str) -> ScalarNode:
        plain_would_change = _NUMBER.fullmatch(data) or data in {"null", "true", "false", "~"}
        return self.represent_scalar(_STRING, data, style="'" if plain_would_change else None)


_Dumper.add_representer(str, _Dumper.represent_text)


def dump(value: Any) -> str:
    """Write the canonical form: block style, two-space indent, given key order, no wrapping."""
    try:
        text = yaml.dump(value, Dumper=_Dumper, allow_unicode=True, sort_keys=False,
                         default_flow_style=False, width=_NO_WRAP)
    except (RecursionError, UnicodeError, yaml.YAMLError, TypeError) as exc:
        raise KernelError("invalid_yaml", f"Cannot write YAML: {exc}") from exc
    # Reject Python values that have no representation in the dialect.
    load_value(text)
    return text


def _round_trip(document: CommentedMap) -> YAML:
    """Build a writer that repeats the indentation already used in the document."""
    mapping, dash = 2, None
    todo: list[Any] = [document]
    found = False
    while todo:
        node = todo.pop(0)
        children = node.values() if isinstance(node, CommentedMap) else node
        for child in children:
            if not isinstance(child, (CommentedMap, CommentedSeq)) or not len(child):
                continue
            todo.append(child)
            if not isinstance(node, CommentedMap) or child.fa.flow_style() or node.fa.flow_style():
                continue
            offset = child.lc.col - node.lc.col
            if isinstance(child, CommentedSeq):
                dash = offset if dash is None else dash
            elif not found and offset > 0:
                mapping, found = offset, True
    offset = 2 if dash is None else dash
    writer = YAML(typ="rt")
    writer.preserve_quotes = True
    writer.width = _NO_WRAP
    writer.allow_unicode = True
    writer.indent(mapping=mapping, sequence=offset + 2, offset=offset)
    return writer


def edit(text: str, change: Callable[[dict[str, Any]], None], *, source: str | None = None) -> str:
    """Apply ``change`` to a mapping written by a person and keep its comments and layout.

    ``change`` runs twice: on plain data and on the annotated document. The edited text is
    returned only when it reads back as exactly the plain result.
    """
    expected = load(text, source=source)
    change(expected)
    try:
        document = YAML(typ="rt", pure=True)
        document.preserve_quotes = True
        annotated = document.load(text)
        writer = _round_trip(annotated)
        change(annotated)
        stream = StringIO()
        writer.dump(annotated, stream)
        result = stream.getvalue()
        actual = load(result, source=source)
    except (RoundTripError, KernelError, ValueError, TypeError, RecursionError) as exc:
        raise KernelError("edit_failed", "Cannot edit this YAML file while preserving it. Edit it by hand.",
                          source=source) from exc
    if actual != expected:
        raise KernelError("edit_failed", "Editing would change unrelated content, for example a shared alias. "
                          "Edit the file by hand.", source=source)
    return result
