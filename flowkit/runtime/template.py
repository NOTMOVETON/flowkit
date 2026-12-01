"""Small deterministic templates for declared assembly data."""
from __future__ import annotations

import json
import re

from .contracts import Data
from .errors import FlowError


_FIELD = re.compile(r'[^.\s{}]+(?:\.[^.\s{}]+)*\Z')


def render(template: str, data: dict[str, Data], address: str) -> str:
    def failure(message: str) -> FlowError:
        return FlowError('invalid_template', f'{message}: {address}', template=address)

    def field(path: str, scope: Data) -> Data:
        if not _FIELD.fullmatch(path):
            raise failure(f'Invalid template field {path!r}')
        value = scope
        for key in path.split('.'):
            if not isinstance(value, dict) or key not in value:
                raise failure(f'Missing template field {path!r}')
            value = value[key]
        return value

    def parse(position: int, nested: bool = False, depth: int = 0) -> tuple[list[tuple[str, str, list]], int]:
        if depth > 100:
            raise failure('Template blocks exceed the supported depth')
        parts = []
        while position < len(template):
            start = template.find('{{', position)
            if start < 0:
                parts.append(('literal', template[position:], []))
                break
            if position < start:
                parts.append(('literal', template[position:start], []))
            end = template.find('}}', start + 2)
            if end < 0:
                raise failure('Unclosed interpolation')
            token = template[start+2:end].strip()
            position = end + 2
            if token == '/each':
                if not nested:
                    raise failure('Unexpected closing each block')
                return parts, position
            if token.startswith('#each '):
                item = token[6:].strip()
                body, position = parse(position, True, depth+1)
                parts.append(('each', item, body))
            elif token.startswith(('#', '/')) or not _FIELD.fullmatch(token):
                raise failure(f'Invalid template expression {token!r}')
            else:
                parts.append(('field', token, []))
        if nested:
            raise failure('Unclosed each block')
        return parts, len(template)

    def evaluate(parts: list, scope: Data) -> str:
        output = []
        for kind, token, body in parts:
            if kind == 'literal':
                output.append(token)
                continue
            value = field(token, scope)
            if kind == 'each':
                if not isinstance(value, list):
                    raise failure(f'each requires a list at {token!r}')
                output.extend(evaluate(body, item) for item in value)
            else:
                output.append(value if isinstance(value, str) else json.dumps(
                    value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False))
        return ''.join(output)

    return evaluate(parse(0)[0], data)
