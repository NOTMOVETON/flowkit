"""The finite, JSON-compatible YAML dialect used by the local runtime."""
from __future__ import annotations

import math
import re
from typing import Any

import yaml
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

from .contracts import Data
from .errors import FlowError


MAX_DEPTH = 100
MAX_NODES = 100_000

_STRING = 'tag:yaml.org,2002:str'
_NULL = 'tag:yaml.org,2002:null'
_BOOL = 'tag:yaml.org,2002:bool'
_INT = 'tag:yaml.org,2002:int'
_FLOAT = 'tag:yaml.org,2002:float'
_MAP = 'tag:yaml.org,2002:map'
_SEQ = 'tag:yaml.org,2002:seq'
_NON_FINITE = 'tag:flowkit.dev,2026:non-finite'

INTEGER = re.compile(r'-?(?:0|[1-9][0-9]*)\Z')
NUMBER = re.compile(r'-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z')


class Loader(yaml.BaseLoader):
    yaml_implicit_resolvers = {}


Loader.add_implicit_resolver(_NULL, re.compile(r'(?:null|~)?\Z'), ['n', '~', ''])
Loader.add_implicit_resolver(_BOOL, re.compile(r'(?:true|false)\Z'), ['t', 'f'])
Loader.add_implicit_resolver(_INT, INTEGER, list('-0123456789'))
Loader.add_implicit_resolver(_FLOAT, NUMBER, list('-0123456789'))
Loader.add_implicit_resolver(_NON_FINITE, re.compile(r'[+-]?\.(?:nan|inf)\Z', re.IGNORECASE), list('.+-'))


class _Tree:
    def __init__(self, source: str | None) -> None:
        self.source = source
        self.nodes = 0
        self.active: set[int] = set()

    def error(self, node: Node, path: tuple[str, ...], message: str) -> FlowError:
        pointer = ''.join('/' + part.replace('~', '~0').replace('/', '~1') for part in path)
        return FlowError('invalid_yaml', message, source=self.source, pointer=pointer,
                         line=node.start_mark.line + 1, column=node.start_mark.column + 1)

    def convert(self, node: Node, path: tuple[str, ...] = ()) -> Data:
        self.nodes += 1
        if self.nodes > MAX_NODES or len(path) > MAX_DEPTH:
            raise self.error(node, path, f'YAML exceeds the limit of {MAX_NODES} values or depth {MAX_DEPTH}')
        if id(node) in self.active:
            raise self.error(node, path, 'Cyclic YAML alias')
        self.active.add(id(node))
        try:
            if isinstance(node, ScalarNode):
                return self.scalar(node, path)
            if isinstance(node, SequenceNode) and node.tag == _SEQ:
                return [self.convert(value, (*path, str(index))) for index, value in enumerate(node.value)]
            if isinstance(node, MappingNode) and node.tag == _MAP:
                return self.mapping(node, path)
            raise self.error(node, path, f'Unsupported YAML tag {node.tag!r}')
        finally:
            self.active.remove(id(node))

    def scalar(self, node: ScalarNode, path: tuple[str, ...]) -> Data:
        value = node.value
        if node.tag == _STRING:
            return value
        if node.tag == _NULL and value in {'', 'null', '~'}:
            return None
        if node.tag == _BOOL and value in {'true', 'false'}:
            return value == 'true'
        try:
            if node.tag == _INT and INTEGER.fullmatch(value):
                return int(value)
            if node.tag == _FLOAT and NUMBER.fullmatch(value):
                number = float(value)
                if math.isfinite(number):
                    return number
        except ValueError as exc:
            raise self.error(node, path, f'Invalid numeric scalar {value!r}') from exc
        raise self.error(node, path, f'Invalid or unsupported YAML scalar {value!r} ({node.tag})')

    def mapping(self, node: MappingNode, path: tuple[str, ...]) -> dict[str, Data]:
        result = {}
        for key_node, value_node in node.value:
            if not isinstance(key_node, ScalarNode) or key_node.tag != _STRING:
                raise self.error(key_node, path, 'YAML mapping keys must be strings')
            key = key_node.value
            key_path = (*path, key)
            if key == '<<':
                raise self.error(key_node, key_path, 'YAML merge keys are unsupported')
            if key in result:
                raise self.error(key_node, key_path, f'Duplicate YAML key {key!r}')
            result[key] = self.convert(value_node, key_path)
        return result


def load(raw: str | bytes, *, source: str | None = None) -> Data:
    try:
        text = raw.decode('utf-8') if isinstance(raw, bytes) else raw
        root = yaml.compose(text, Loader=Loader)
    except (UnicodeError, yaml.YAMLError, RecursionError, TypeError) as exc:
        raise FlowError('invalid_yaml', f'Cannot read YAML: {exc}', source=source) from exc
    return None if root is None else _Tree(source).convert(root)


class Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data: Any) -> bool:
        return True

    def represent_str(self, data: str):
        style = "'" if NUMBER.fullmatch(data) or data in {'null', 'true', 'false', '~'} else None
        return self.represent_scalar(_STRING, data, style=style)


Dumper.add_representer(str, Dumper.represent_str)


def dump(value: Data) -> str:
    try:
        result = yaml.dump(value, Dumper=Dumper, allow_unicode=True, sort_keys=False)
        # Reject Python values with no representation in the runtime dialect.
        load(result)
        return result
    except (RecursionError, UnicodeError, yaml.YAMLError, TypeError) as exc:
        raise FlowError('invalid_yaml', f'Cannot write YAML: {exc}') from exc
