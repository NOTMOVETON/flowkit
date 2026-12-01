"""Small deterministic templates for declared assembly data."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .contracts import Data
from .errors import FlowError


_FIELD = re.compile(r'[^.\s{}]+(?:\.[^.\s{}]+)*\Z')


@dataclass
class Part:
    kind: str
    token: str
    body: list[Part] = field(default_factory=list)
    alternative: list[Part] = field(default_factory=list)


def render(template: str, data: dict[str, Data], address: str) -> str:
    def failure(message: str) -> FlowError:
        return FlowError('invalid_template', f'{message}: {address}', template=address)

    def lookup(path: str, scope: Data) -> Data:
        value = scope
        for key in path.split('.'):
            if not isinstance(value, dict) or key not in value:
                raise failure(f'Missing template field {path!r}')
            value = value[key]
        return value

    def parse(position: int, stops: tuple[str, ...] = (),
              depth: int = 0) -> tuple[list[Part], int, str | None]:
        if depth > 100:
            raise failure('Template blocks exceed the supported depth')
        parts = []
        while position < len(template):
            start = template.find('{{', position)
            if start < 0:
                parts.append(Part('literal', template[position:]))
                break
            if position < start:
                parts.append(Part('literal', template[position:start]))
            end = template.find('}}', start + 2)
            if end < 0:
                raise failure('Unclosed interpolation')
            token = template[start+2:end].strip()
            position = end + 2
            if token in stops:
                return parts, position, token
            if token.startswith(('#each ', '#if ')):
                kind, path = token[1:].split(None, 1)
                if not _FIELD.fullmatch(path):
                    raise failure(f'Invalid template field {path!r}')
                closing = f'/{kind}'
                block_stops = (closing, 'else') if kind == 'if' else (closing,)
                body, position, stop = parse(position, block_stops, depth + 1)
                part = Part(kind, path, body)
                if stop == 'else':
                    part.alternative, position, _ = parse(position, (closing,), depth + 1)
                parts.append(part)
            elif token == 'else' or token.startswith(('#', '/')) or not _FIELD.fullmatch(token):
                raise failure(f'Invalid template expression {token!r}')
            else:
                parts.append(Part('field', token))
        if stops:
            raise failure(f'Unclosed {stops[0][1:]} block')
        return parts, len(template), None

    def evaluate(parts: list[Part], scope: Data) -> str:
        output = []
        for part in parts:
            if part.kind == 'literal':
                output.append(part.token)
                continue
            value = lookup(part.token, scope)
            if part.kind == 'each':
                if not isinstance(value, list):
                    raise failure(f'each requires a list at {part.token!r}')
                output.extend(evaluate(part.body, item) for item in value)
            elif part.kind == 'if':
                output.append(evaluate(part.body if value else part.alternative, scope))
            else:
                output.append(value if isinstance(value, str) else json.dumps(
                    value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False))
        return ''.join(output)

    return evaluate(parse(0)[0], data)
