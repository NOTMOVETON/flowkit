"""Rebind only declared package fields in an instance manifest."""
from __future__ import annotations

from copy import deepcopy
from json import dumps

import yaml
from yaml.nodes import MappingNode, ScalarNode, SequenceNode

from .errors import FlowError
from .resolver import selector
from .yamlio import Loader, load


def _address_fields(node, path):
    for field in ('file', 'include'):
        if field in node:
            yield (*path, field)
    if 'render' in node:
        yield (*path, 'render', 'template')
        yield from _data_fields(node['render'].get('data', {}), (*path, 'render', 'data'))
    for child in node.get('assembly', []):
        yield from _address_fields(node[child], (*path, child))


def _data_fields(value, path):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _data_fields(child, (*path, key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _data_fields(child, (*path, index))
    elif isinstance(value, str):
        yield path


def _fields(config):
    for role, record in config.get('resources', {}).get('roles', {}).items():
        for kind, choices in record.get('types', {}).items():
            if 'template' in choices:
                yield ('resources', 'roles', role, 'types', kind, 'template')
    for view, node in config.get('context', {}).get('views', {}).items():
        yield from _address_fields(node, ('context', 'views', view))
    for occurrence, patch in config.get('occurrences', {}).items():
        root = ('occurrences', occurrence)
        if 'instructions' in patch:
            yield from _address_fields(patch['instructions'], (*root, 'instructions'))
        for alias, wrapper in patch.get('use', {}).items():
            child = (*root, 'use', alias)
            if 'shared' in wrapper:
                yield from _address_fields(wrapper['shared'], (*child, 'shared'))
            for view, node in wrapper.get('views', {}).items():
                yield from _address_fields(node, (*child, 'views', view))
    for group in ('states', 'state_types', 'roadmaps'):
        for resource, declaration in config.get('resources', {}).get(group, {}).items():
            if 'schema' in declaration:
                yield ('resources', group, resource, 'schema')


def _native_packages(config):
    for path in (('native_skills',), ('space', 'native_skills')):
        raw = config if len(path) == 1 else config.get('space', {})
        for alias, item in raw.get('native_skills', {}).get('entries', {}).items():
            if 'package' in item:
                yield (*path, 'entries', alias, 'package')


def _value(root, path):
    for part in path:
        root = root[part]
    return root


def _node(root, path):
    for part in path:
        if isinstance(root, SequenceNode):
            root = root.value[part]
        elif isinstance(root, MappingNode):
            root = next(value for key, value in root.value if key.value == part)
    return root


def pointer(path):
    return selector(tuple(str(part) for part in path))


def _unsupported(source, path):
    return FlowError('upgrade_candidate_required', 'Use --candidate for this manifest representation',
                     path=source, pointer=pointer(path))


def _scalar_edit(node, text, before, after, source, path):
    if not isinstance(node, ScalarNode) or node.style not in (None, "'", '"'):
        raise _unsupported(source, path)
    span = node.start_mark.index, node.end_mark.index
    quote = node.style or ''
    if text[slice(*span)] != quote + before + quote:
        raise _unsupported(source, path)
    return span, quote + after + quote


def rewrite(raw, config, old, new, *, keep_old: bool, source: str, package_closure=set):
    """Return exact proposed bytes and JSON-pointer changes, preserving other source text."""
    desired = deepcopy(config)
    changes = {}

    def replace(path, new_value):
        target = _value(desired, path[:-1])
        before = target.get(path[-1]) if isinstance(target, dict) else target[path[-1]]
        if before != new_value:
            changes[path] = (before, new_value)
            target[path[-1]] = new_value

    if config.get('extension') == old:
        replace(('extension',), new)
    old_prefix, new_prefix = f'pkg:{old}/', f'pkg:{new}/'
    for path in _fields(config):
        address = _value(config, path)
        if isinstance(address, str) and address.startswith(old_prefix):
            replace(path, new_prefix + address[len(old_prefix):])
    dependencies = config.get('dependencies', [])
    previous = package_closure([old])
    replacements = package_closure([new])
    for path in _native_packages(config):
        bound = _value(config, path)
        if bound == old:
            replace(path, new)
        elif bound in previous - replacements and bound not in dependencies:
            # Rebind an inherited native provider only when the replacement is unique.
            family = bound.partition('@')[0]
            matches = [key for key in replacements if key.partition('@')[0] == family]
            if len(matches) == 1:
                replace(path, matches[0])
    updated = list(dict.fromkeys(new if key == old else key for key in dependencies))
    if changes or updated != dependencies:
        available = package_closure([desired['extension'], *updated])
        if new not in available:
            updated.append(new)
            available.update(package_closure([new]))
        if keep_old and old not in available:
            updated.append(old)
    if updated != dependencies:
        replace(('dependencies',), updated)
    if not changes:
        return raw, []

    text = raw.decode('utf-8')
    root = yaml.compose(text, Loader=Loader)
    edits = {}
    for path, (before, after) in changes.items():
        if path == ('dependencies',) and before is None:
            ending = '\r\n' if '\r\n' in text else '\n'
            # Insert after the last mapping value and its trailing comment. A
            # YAML document end marker and any surrounding text stay intact.
            last = root.value[-1][1].end_mark.index
            line_end = text.find('\n', last)
            position = len(text) if line_end < 0 else line_end
            if text[position - 1:position] == '\r':
                position -= 1
            edits[(position, position)] = ending + 'dependencies: ' + dumps(after, ensure_ascii=False)
            continue
        node = _node(root, path)
        begin, end = node.start_mark.index, node.end_mark.index
        if isinstance(node, SequenceNode) and path == ('dependencies',):
            if len(before) == len(after):
                for index, (old_key, new_key) in enumerate(zip(before, after)):
                    if old_key != new_key:
                        span, value = _scalar_edit(node.value[index], text, old_key, new_key, source, (*path, index))
                        edits[span] = value
                continue
            if not node.flow_style:
                end = node.value[-1].end_mark.index
            if text[begin:begin + 1] not in {'[', '-'} or '#' in text[begin:end]:
                raise _unsupported(source, path)
            value = dumps(after, ensure_ascii=False)
        else:
            (begin, end), value = _scalar_edit(node, text, before, after, source, path)
        if (begin, end) in edits and edits[begin, end] != value:
            raise _unsupported(source, path)
        edits[begin, end] = value
    boundary = len(text)
    for (begin, end), value in sorted(edits.items(), reverse=True):
        if end > boundary:
            raise _unsupported(source, ())
        text = text[:begin] + value + text[end:]
        boundary = begin
    try:
        actual = load(text, source=source)
    except FlowError as exc:
        raise _unsupported(source, ()) from exc
    if actual != desired:
        raise _unsupported(source, ())
    return text.encode(), [{'pointer': pointer(path), 'before': before, 'after': after}
                           for path, (before, after) in changes.items()]
