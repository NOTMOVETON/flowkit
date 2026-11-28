"""Keep actionable worker context and render its content as readable Markdown."""

import json
import re
import shlex

from .yamlio import dump


def without_digests(value):
    """Drop snapshot metadata without altering embedded user documents."""
    if isinstance(value, list):
        return [without_digests(item) for item in value]
    if isinstance(value, dict):
        return {key: item for key, item in value.items() if key != 'digest'}
    return value


def compact_worker_context(context):
    result = {}
    for key in ('package', 'skill', 'instance', 'description', 'instructions', 'instruction_source', 'instance_directory', 'instance_files',
                'parameters', 'parameter_files', 'actions', 'input_materials', 'children',
                'material_types', 'material_describe', 'skills'):
        if context.get(key):
            result[key] = context[key]
    for key in ('instructions', 'instance_files'):
        if key in result:
            result[key] = without_digests(result[key])
    if 'parameter_files' in result:
        result['parameter_files'] = {name: without_digests(snapshot)
                                     for name, snapshot in result['parameter_files'].items()}
    run = context.get('run', {})
    if run:
        result['run_id'] = run['id']
        for key in ('instance', 'package', 'state', 'status', 'revision', 'parent', 'waiting_for',
                    'result', 'result_materials'):
            if key in run:
                result[key] = run[key]
    supplied = run.get('input') if run else context.get('input')
    if supplied is not None:
        result['input'] = supplied
    for key in ('checkpoint', 'question', 'answer'):
        value = run.get(key, context.get(key))
        if value is not None and value != '':
            result[key] = value
    contract = context.get('contract', {})
    if any(contract.values()):
        result['contract'] = contract
    interface = context.get('interface', {})
    if 'interface' in context:
        result['interface'] = interface
    connections = {}
    for name, card in context.get('connections', {}).items():
        if not card.get('available'):
            connections[name] = {key: card[key] for key in ('available', 'error', 'describe') if key in card}
        else:
            connections[name] = {key: card[key] for key in (
                'available', 'extension', 'instance', 'use', 'skill', 'description', 'describe', 'entries', 'contract',
                'instructions', 'local_instructions', 'when') if card.get(key)}
            for key in ('instructions', 'local_instructions'):
                if key in connections[name]:
                    connections[name][key] = without_digests(connections[name][key])
    if connections:
        result['connections'] = connections
    core = context.get('core_ontology')
    if core:
        result['core_ontology'] = {key: without_digests(core[key]) for key in (
            'package', 'instructions', 'material_types', 'material_describe') if core.get(key)}
    return result


def fence(text, language=''):
    marker = '`' * max(3, max((len(item) + 1 for item in re.findall(r'`+', text)), default=0))
    return f'{marker}{language}\n{text.rstrip()}\n{marker}'


def inline(value):
    text = str(value)
    marker = '`' * (max((len(item) for item in re.findall(r'`+', text)), default=0) + 1)
    return f'{marker} {text} {marker}'


def value_text(value, depth=0):
    """Render prose directly, with small structured values below named fields."""
    if isinstance(value, str):
        return value.rstrip()
    if isinstance(value, dict):
        parts = []
        for name, item in value.items():
            if isinstance(item, (dict, list)):
                parts.append(f'**{name}**\n\n{value_text(item, depth + 1)}')
            elif isinstance(item, str) and '\n' in item:
                parts.append(f'**{name}**\n\n{item.rstrip()}')
            else:
                parts.append(f'- **{name}:** {value_text(item, depth + 1)}')
        return '\n\n'.join(parts)
    if isinstance(value, list):
        return '\n\n'.join(f'- {value_text(item, depth + 1)}' for item in value)
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    return str(value)


def instruction_text(layer):
    if isinstance(layer, str):
        return layer
    source = layer.get('source', layer.get('path', layer.get('file')))
    text = layer.get('text', layer.get('content', ''))
    parts = [f'Source: {inline(source)}'] if source else []
    if text:
        parts.append(text)
    if layer.get('error'):
        parts.append(f"Unavailable: {layer['error']}")
    return '\n\n'.join(parts)


def query_text(query, workspace=None):
    command = ['flowkit']
    if workspace is not None:
        from pathlib import Path
        command.extend(['--workspace', str(Path(workspace).resolve())])
    command.extend(['call', query['operation']])
    if query.get('args'):
        # Flow-style JSON remains valid YAML and gives a readable one-line command.
        arguments = json.dumps(query['args'], ensure_ascii=False)
        command.extend(['--args', arguments])
    text = fence(shlex.join(command), 'bash')
    if query.get('required'):
        text += '\n\nSupply: ' + ', '.join(inline(name) for name in query['required']) + '.'
    return text


def contract_text(contract):
    parts = []
    for side, fields in contract.items():
        if not fields:
            continue
        parts.append(f'### {side.capitalize()}')
        for name, field in fields.items():
            requirement = 'required' if field.get('required') else 'optional'
            parts.append(f'**{name}** ({requirement})')
            for label, text in field.items():
                if label == 'required':
                    continue
                parts.append(f'{label.capitalize()}: {value_text(text)}')
    return '\n\n'.join(parts)


def render_context(operation, context, workspace=None):
    parts = []

    def section(title, text):
        if text:
            parts.append(f'## {title}\n\n{text}')

    if operation in {'guide', 'guide.get'}:
        return context.get('instructions', '').rstrip() + '\n'

    identity = []
    for key in ('run_id', 'instance', 'package', 'skill', 'state', 'status', 'revision', 'parent', 'waiting_for'):
        if key in context:
            identity.append(f'- **{key}:** {inline(context[key]) if context[key] is not None else "none"}')
    section('Execution', '\n'.join(identity))

    if 'input' in context:
        section('Input', value_text(context['input']))
    for name in ('checkpoint', 'question', 'answer'):
        if context.get(name) is not None:
            section(name.capitalize(), value_text(context[name]))
    layers = context.get('instructions', [])
    if isinstance(layers, (dict, str)):
        layers = [layers]
    section('Instructions', '\n\n'.join(
        f'### {index}. Instruction\n\n{instruction_text(layer)}'
        for index, layer in enumerate(layers, 1)))

    project = []
    if context.get('instance_directory'):
        project.append(f"Instance directory: {inline(context['instance_directory'])}")
    for layer in context.get('instance_files', []):
        if isinstance(layer, dict) and layer.get('project_data'):
            from .response_output import project_snapshot_text
            project.append(project_snapshot_text(layer, workspace or '.'))
        else:
            project.append(instruction_text(layer))
    if context.get('parameters'):
        project.append('### Parameters\n\n' + value_text(context['parameters']))
    for name, layer in context.get('parameter_files', {}).items():
        project.append(f'### Parameter file: {name}\n\n' + instruction_text(layer))
    section('Project context', '\n\n'.join(project))

    if context.get('contract'):
        section('Contract', contract_text(context['contract']))
    if context.get('interface'):
        from .response_output import structured_text
        section('Interface', structured_text(context['interface']))
    if context.get('actions'):
        section('Actions', value_text(context['actions']))
    calls = []
    for name, card in context.get('connections', {}).items():
        calls.append(f'### {name}')
        if card.get('available') is False:
            calls.append('Unavailable: ' + card.get('error', 'No reason supplied'))
        if card.get('description'):
            calls.append(card['description'])
        if card.get('use', card.get('skill')):
            calls.append('Skill: ' + inline(card.get('use', card.get('skill'))))
        if card.get('entries'):
            calls.append(value_text(card['entries']))
        for field in ('instructions', 'local_instructions'):
            for layer in card.get(field, []):
                calls.append(instruction_text(layer))
        if card.get('contract'):
            calls.append(contract_text(card['contract']))
        if card.get('describe'):
            calls.append(query_text(card['describe'], workspace))
    section('Available connections', '\n\n'.join(calls))
    if context.get('skills'):
        section('Local skills', value_text(context['skills']))
    if context.get('input_materials'):
        section('Input materials', value_text(context['input_materials']))
    children = []
    for child in context.get('children', []):
        children.append(f"### Child {child.get('run', '')} · {child.get('status', '')}")
        if child.get('result') is not None:
            children.append(value_text(child['result']))
        if child.get('materials'):
            children.append('Materials:\n\n' + value_text(child['materials']))
    section('Child results', '\n\n'.join(children))
    if context.get('result') is not None:
        section('Result', value_text(context['result']))
    if context.get('result_materials'):
        section('Result materials', value_text(context['result_materials']))

    core = context.get('core_ontology', {})
    if core.get('instructions'):
        section('Material rules', instruction_text(core['instructions']))
    types = context.get('material_types')
    if types:
        section('Material types', value_text(types))
    if context.get('material_describe'):
        section('Material definitions', query_text(context['material_describe'], workspace))
    if core.get('material_describe'):
        section('Core material definitions', query_text(core['material_describe'], workspace))
    return '\n\n'.join(parts).rstrip() + '\n'
