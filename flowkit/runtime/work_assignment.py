"""Assignment bindings, validation, and exact material inputs for the work tree."""
from __future__ import annotations

from dataclasses import dataclass

from .contracts import Data, Occurrence
from .definitions import unique
from .errors import FlowError
from .materials import parse_ref, read_material
from .occurrence import required_input_sources, restore_occurrence, select_occurrence
from .registry import mapping, name


@dataclass(frozen=True)
class AssignmentDetails:
    work: dict[str, Data]
    assignment: dict[str, Data]
    occurrence: Occurrence


def _text(value: Data, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FlowError('invalid_assignment', f'{field} must be a nonempty string', field=field)
    return value


def _fields(value, *, saved=False):
    assignment = mapping(value, 'assignment')
    selection_key = 'selection' if saved else 'skill'
    allowed = {selection_key, 'required_inputs', 'inputs', 'result', 'return'}
    if extra := sorted(assignment.keys() - allowed):
        raise FlowError('invalid_assignment', f'Unknown assignment fields: {", ".join(extra)}', fields=extra)
    if saved:
        selection = mapping(assignment.get(selection_key), 'assignment.selection')
    else:
        selection = _text(assignment.get(selection_key), 'assignment.skill')
    required = unique(assignment.get('required_inputs', []), 'assignment.required_inputs')
    inputs = {}
    for key, entry in mapping(assignment.get('inputs'), 'assignment.inputs').items():
        _text(key, 'assignment input name')
        field = f'assignment.inputs.{key}'
        if not isinstance(entry, dict) or len(entry) != 1 or entry.keys() - {'text', 'data', 'material'}:
            raise FlowError('invalid_assignment', f'{field} requires exactly one of text, data or material', field=field)
        if 'text' in entry:
            entry = {'text': _text(entry['text'], f'{field}.text')}
        elif 'material' in entry:
            material = mapping(entry['material'], f'{field}.material')
            if material.keys() != {'instance', 'ref'}:
                raise FlowError('invalid_assignment', f'{field}.material requires instance and ref',
                                field=f'{field}.material')
            instance = name(material['instance'], f'{field}.material.instance')
            ref = material['ref']
            if not isinstance(ref, str) or len(ref.rpartition('@')[2]) > 19:
                raise FlowError('invalid_material_ref', 'Expected exact material ID@VERSION', ref=ref)
            exact = parse_ref(ref)
            if exact['version'] >= 2 ** 63:
                raise FlowError('invalid_material_ref', 'Material version exceeds the supported range', ref=ref)
            entry = {'material': {'instance': instance, 'ref': f"{exact['id']}@{exact['version']}"}}
        inputs[key] = entry
    return {
        selection_key: selection, 'required_inputs': required, 'inputs': inputs,
        'result': _text(assignment.get('result'), 'assignment.result'),
        'return': _text(assignment.get('return'), 'assignment.return'),
    }


def _check_required(assignment, occurrence):
    required = list(assignment['required_inputs'])
    for source in required_input_sources(occurrence):
        required.extend(source.value)
    missing = [key for key in dict.fromkeys(required) if key not in assignment['inputs']]
    if missing:
        raise FlowError('assignment_input_missing', f'Missing required assignment inputs: {", ".join(missing)}',
                        occurrence=occurrence.path, missing=missing)


def bind(snapshot, target, value, *, check_scope=None):
    assignment = _fields(value)
    occurrence = select_occurrence(target, assignment.pop('skill'), snapshot)
    assignment = {'selection': occurrence.selection(target), **assignment}
    _check_required(assignment, occurrence)
    assignment_inputs(snapshot, assignment, check_scope=check_scope)
    return assignment


def restore(snapshot, target, work):
    assignment = _fields(work['assignment'], saved=True)
    selection = assignment['selection']
    if selection.get('project') != target:
        raise FlowError('selection_changed', 'The saved skill selection belongs to a different project',
                        previous=selection, project=target)
    occurrence = restore_occurrence(snapshot, selection, selection.get('owner'))
    _check_required(assignment, occurrence)
    return AssignmentDetails(work, assignment, occurrence)


def assignment_inputs(snapshot, assignment, *, check_scope=None):
    inputs = {}
    for key, entry in assignment['inputs'].items():
        if 'material' in entry:
            material = entry['material']
            instance = material['instance']
            ref = parse_ref(material['ref'])
            if check_scope is not None:
                check_scope(instance)
            resolved = read_material(snapshot, instance, ref['id'], ref['version'])
            entry = {**entry, **{field: resolved[field] for field in ('markdown', 'digest', 'path', 'archive')}}
        inputs[key] = entry
    return inputs
