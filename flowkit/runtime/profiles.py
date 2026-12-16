"""Validate package process profiles and resolve local process settings."""

from .errors import FlowError
from .registry import NAME


_REQUIRED_FIELDS = ('when', 'input', 'method', 'result', 'stop')
_FIELDS = {*_REQUIRED_FIELDS, 'review_required'}
_SETTING_FORMS = {'enabled', 'replace', 'add'}


def _invalid(owner: str, field: str, reason: str) -> FlowError:
    return FlowError('invalid_declaration', f'{owner}: {field} {reason}', owner=owner, field=field)


def _mapping(value: object, owner: str, field: str) -> dict:
    if not isinstance(value, dict):
        raise _invalid(owner, field, 'must be a mapping')
    return value


def _process_field(process: object, owner: str, table: str) -> str:
    if not isinstance(process, str) or not NAME.fullmatch(process):
        raise _invalid(owner, table, f'has an invalid process name: {process!r}')
    return f'{table}.{process}'


def _description(value: object, owner: str, field: str, *, complete: bool) -> dict:
    description = _mapping(value, owner, field)
    for key, item in description.items():
        location = f'{field}.{key}'
        if key not in _FIELDS:
            raise _invalid(owner, location, 'is not a process field')
        if key == 'review_required':
            if not isinstance(item, bool):
                raise _invalid(owner, location, 'must be a Boolean')
        elif not isinstance(item, str) or not item.strip():
            raise _invalid(owner, location, 'must be a non-empty string')
    if complete:
        for key in _REQUIRED_FIELDS:
            if key not in description:
                raise _invalid(owner, f'{field}.{key}', 'is required')
    return dict(description)


def effective_processes(manifest: dict, config: dict) -> dict:
    """Return validated active process descriptions without modifying either input."""
    package = config.get('extension')
    if not package:
        package = (f"{manifest['id']}@{manifest['version']}"
                   if 'id' in manifest and 'version' in manifest else 'extension.yaml')
    instance = config.get('id', 'instance.yaml')
    if 'knowledge' in manifest and manifest['knowledge'] != 'descendants':
        raise _invalid(package, 'knowledge', 'must be descendants')

    active = {}
    for process, value in _mapping(manifest.get('processes', {}), package, 'processes').items():
        field = _process_field(process, package, 'processes')
        active[process] = _description(value, package, field, complete=True)

    for process, value in _mapping(config.get('settings', {}), instance, 'settings').items():
        field = _process_field(process, instance, 'settings')
        change = _mapping(value, instance, field)
        if not change:
            raise _invalid(instance, field, 'must not be empty')
        forms = _SETTING_FORMS & change.keys()
        if forms and len(change) != 1:
            raise _invalid(instance, field, 'must use enabled, replace, or add alone')
        if 'add' in change:
            if process in active:
                raise _invalid(instance, f'{field}.add', 'requires a new process name; use replace for an existing process')
            active[process] = _description(change['add'], instance, f'{field}.add', complete=True)
        elif process not in active:
            raise _invalid(instance, field, 'names an unknown process; use add for a new process')
        elif 'enabled' in change:
            if change['enabled'] is not False:
                raise _invalid(instance, f'{field}.enabled', 'must be false')
            del active[process]
        elif 'replace' in change:
            active[process] = _description(change['replace'], instance, f'{field}.replace', complete=True)
        else:
            active[process].update(_description(change, instance, field, complete=False))
    return active
