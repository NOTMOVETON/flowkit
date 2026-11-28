"""Deterministic, readable public responses; structured storage stays internal."""

import json
from pathlib import Path
import shlex
from urllib.parse import quote

from .context_output import fence, inline, instruction_text, render_context, contract_text


SECTIONS = ('project', 'instructions', 'skills', 'connections', 'work', 'plans', 'runs', 'materials')
PREVIEW_LIMIT = 10


def structured_text(value, depth=0):
    """A neutral typed tree retains unknown fields, values, and nesting."""
    indent = '  ' * depth
    if isinstance(value, dict):
        if not value:
            return indent + '(empty mapping)'
        parts = []
        for key, item in value.items():
            label = json.dumps(key, ensure_ascii=False) if isinstance(key, str) else scalar(key)
            if isinstance(item, (dict, list)):
                kind = 'mapping' if isinstance(item, dict) else 'list'
                parts.append(f'{indent}- {inline(label)} ({kind}):\n{structured_text(item, depth + 1)}')
            elif isinstance(item, str) and '\n' in item:
                block = fence(item, 'text')
                parts.append(f'{indent}- {inline(label)} (text):\n\n' + '\n'.join(indent + '  ' + line for line in block.splitlines()))
            else:
                parts.append(f'{indent}- {inline(label)}: {scalar(item)}')
        return '\n'.join(parts)
    if isinstance(value, list):
        if not value:
            return indent + '(empty list)'
        return '\n'.join(f'{indent}- Item {index + 1}:\n{structured_text(item, depth + 1)}'
                         for index, item in enumerate(value))
    return indent + scalar(value)


def scalar(value):
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'true (boolean)' if value else 'false (boolean)'
    if isinstance(value, str):
        return inline(json.dumps(value, ensure_ascii=False)) + ' (text)'
    return inline(str(value)) + f' ({type(value).__name__})'


def command(workspace, *parts):
    prefix = ['flowkit', '--workspace', str(Path(workspace).resolve())]
    return shlex.join([*prefix, *map(str, parts)])


def operation_command(workspace, operation, arguments):
    return command(workspace, 'call', operation, '--args', json.dumps(arguments, ensure_ascii=False))


def heading(title, text):
    return f'## {title}\n\n{text}'


def detail_command(workspace, instance, section):
    return fence(command(workspace, 'context', instance, '--section', section), 'bash')


def reference_text(value, workspace, instance=None):
    if isinstance(value, dict) and isinstance(value.get('id'), str):
        version = value.get('version', value.get('revision'))
        if type(version) is int:
            ref = f"{value['id']}@{version}"
            text = inline(ref)
            if instance:
                text += '\n\n' + fence(command(workspace, 'read', instance, ref), 'bash')
            extra = {key: item for key, item in value.items() if key not in {'id', 'version', 'revision'}}
            return text + ('\n\n' + structured_text(extra) if extra else '')
    return structured_text(value)


def record_line(record):
    if not isinstance(record, dict):
        return structured_text(record)
    fields = ('id', 'title', 'entry', 'state', 'status', 'stage', 'step', 'waiting_for', 'work')
    return ' · '.join(f'{key}: {inline(record[key])}' for key in fields if key in record) or '(unnamed record)'


def document_text(document, kind, full, workspace, instance):
    role = document.get('role', kind)
    parts = [f'### Role {inline(role)}']
    if document.get('error'):
        return '\n\n'.join([*parts, 'Unavailable: ' + document['error']])
    parts.append('Source: ' + inline(document.get('path', 'not declared')))
    value = document.get('value')
    if value is None:
        parts.append('Document is absent; no work or plan state inferred.')
        return '\n\n'.join(parts)
    key = 'work' if kind == 'work' else 'items'
    records = value.get(key) if isinstance(value, dict) else None
    known = isinstance(records, list) and all(isinstance(item, dict) and isinstance(item.get('id'), str) for item in records)
    if not known:
        parts.append('This document has no recognized ' + key + ' list; its fields follow without inferred meaning.')
        parts.append(structured_text(value))
    else:
        shown = records if full else records[:PREVIEW_LIMIT]
        parts.append(f'{len(records)} records; showing {len(shown)}.' + (' Original order.' if kind == 'plans' else ''))
        for record in shown:
            parts.append('- ' + record_line(record))
            if not full and record.get('task') is not None:
                parts.append('Task: ' + reference_text(record['task'], workspace, instance))
            if full:
                remainder = {name: item for name, item in record.items()
                             if name not in {'id', 'title', 'entry', 'status', 'stage', 'step', 'waiting_for', 'work'}}
                if remainder:
                    parts.append(structured_text(remainder))
            elif isinstance(record.get('steps'), list):
                parts.append(f"  Steps: {len(record['steps'])}.")
            if kind == 'work' and isinstance(record.get('entry'), str):
                parts.append(fence(operation_command(workspace, 'roadmap.context', {
                    'instance': instance, 'entry': record['entry'], 'work': record['id']}), 'bash'))
        extra = {name: item for name, item in value.items() if name != key}
        if full and extra:
            parts.append('Document fields:\n\n' + structured_text(extra))
    if full and 'digest' in document:
        parts.append('Save concurrency token: ' + inline(document['digest']))
    if not full:
        parts.append(fence(command(workspace, 'state', instance, role), 'bash'))
    return '\n\n'.join(parts)


def sources_text(sources, workspace, instance, full=False):
    shown = sources if full else sources[:PREVIEW_LIMIT]
    parts = [f'{len(sources)} sources; showing {len(shown)}.']
    for item in shown:
        parts.append(f"- {item.get('kind', 'source')}: {inline(item['id'])}")
        if item.get('error'):
            parts.append('Unavailable: ' + item['error'])
        parts.append(fence(command(workspace, 'context', instance, '--source', item['id']), 'bash'))
    if len(shown) != len(sources):
        parts.append('Read the complete source catalog:\n\n' + detail_command(workspace, instance, 'project'))
    return '\n\n'.join(parts)


def overview_text(context, workspace):
    """Bound the discovery map; complete documents belong to focused queries."""
    instance = context['instance']
    lines = [f'# Instance {inline(instance)}', '',
             'Project: ' + context.get('description', 'No description declared; read the project sources.'),
             f"Extension: {inline(context.get('package', 'unspecified'))}. Directory: {inline(context.get('instance_directory', 'unspecified'))}."]

    def group(title, summary, cards, section):
        lines.extend(['', f'## {title}', '', summary])
        lines.extend('- ' + card for card in cards)
        lines.append('Details: ' + inline(command(workspace, 'context', instance, '--section', section)))

    def preview(records, label):
        shown = records[:3]
        return shown, f'{len(records)} {label}; showing {len(shown)}.'

    documents = context.get('project_state', [])
    works = []
    issues = []
    for document in documents:
        if document.get('error'):
            issues.append('Unavailable: ' + document['error'])
            continue
        value = document.get('value')
        if value is None:
            issues.append('Active document absent; no work state inferred.')
        elif (isinstance(value, dict) and isinstance(value.get('work'), list)
              and all(isinstance(item, dict) and isinstance(item.get('id'), str) for item in value['work'])):
            works.extend(value['work'])
        else:
            issues.append('Active document has an unrecognized work structure; read its complete fields.')
    shown, summary = preview(works, 'project work records')
    cards = [record_line(work) + (' · task: ' + exact_ref(work['task']) if work.get('task') else '') for work in shown]
    if context.get('state_error'):
        issues.append('Unavailable: ' + context['state_error'])
    group('Project work', summary + (' ' + ' '.join(issues) if issues else ''), cards, 'work')

    plans = context.get('plans', [])
    plan_cards = []
    plan_total = 0
    for document in plans:
        value = document.get('value')
        if document.get('error'):
            plan_cards.append(inline(document['role']) + ': unavailable — ' + document['error'])
        elif (isinstance(value, dict) and isinstance(value.get('items'), list)
              and all(isinstance(item, dict) and isinstance(item.get('id'), str) for item in value['items'])):
            plan_total += len(value['items'])
            for item in value['items']:
                plan_cards.append(inline(document['role']) + ': ' + record_line(item))
        elif value is None:
            plan_cards.append(inline(document['role']) + ': plan document absent; no items inferred.')
        else:
            plan_cards.append(inline(document['role']) + ': unrecognized plan structure; read its complete fields.')
    group('Plans', f'{len(plans)} plan documents; {plan_total} recognized items. Showing {min(3, len(plan_cards))} cards in document order; readiness is not inferred.', plan_cards[:3], 'plans')

    runs = context.get('runs', [])
    opened = [run for run in runs if run.get('status') in {'active', 'waiting'}]
    shown = opened[:3]
    cards = []
    for run in shown:
        card = record_line(run) + f" · revision: {inline(run.get('revision'))}"
        supplied = run.get('input')
        if isinstance(supplied, str):
            card += ' · assignment excerpt: ' + inline(supplied[:120].replace('\n', ' '))
            if len(supplied) > 120:
                card += f' (120/{len(supplied)} characters; exact input in resume)'
        elif isinstance(supplied, dict):
            names = list(supplied)
            card += ' · input fields: ' + ', '.join(inline(name) for name in names[:5])
            if len(names) > 5:
                card += f' (5/{len(names)} fields; exact input in resume)'
        cards.append(card)
    group('Runtime runs', f'{len(runs)} recorded; {len(opened)} active or waiting; showing {len(shown)} active or waiting runs. Run IDs and project work IDs are separate.', cards, 'runs')

    entries = context.get('entries', {})
    shown_entries = list(entries.items())[:5]
    group('Skills', f'{len(entries)} entry skills; showing {len(shown_entries)}.',
          [inline(name) + ': ' + (item.get('description', '') if isinstance(item, dict) else str(item)).replace('\n', ' ')
           for name, item in shown_entries], 'skills')
    calls = []
    for caller, group_cards in context.get('connections', {}).items():
        if isinstance(group_cards, dict) and 'available' in group_cards:
            calls.append(inline(caller) + (': unavailable — ' + group_cards.get('error', '') if not group_cards['available'] else ''))
        elif isinstance(group_cards, dict):
            for alias, card in group_cards.items():
                calls.append(inline(caller) + ' → ' + inline(alias) +
                             (' → ' + inline(card.get('skill', card.get('use', 'target'))) if card.get('available')
                              else ': unavailable — ' + card.get('error', 'No reason supplied')))
    group('Connections', f'{len(calls)} scoped calls; showing {min(3, len(calls))}.', calls[:3], 'connections')
    mapped = context.get('mapped_materials')
    material_summary = f"{len(context.get('materials', []))} workspace-store materials; "
    material_summary += f'{len(mapped)} mapped files.' if mapped is not None else 'map completeness is unknown.'
    if context.get('map_error'):
        material_summary += ' ' + context['map_error']
    group('Materials', material_summary, [], 'materials')
    sources = context.get('source_catalog', [])
    group('Sources and common rules', f'{len(context.get("instance_files", []))} project context documents; {len(sources)} permitted sources; showing {min(3, len(sources))} source IDs.',
          [item.get('kind', 'source') + ': ' + inline(item['id']) for item in sources[:3]], 'project')
    lines.append('Common instructions: ' + inline(command(workspace, 'context', instance, '--section', 'instructions')))
    return '\n'.join(lines) + '\n'


def exact_ref(value):
    if isinstance(value, dict) and isinstance(value.get('id'), str):
        version = value.get('version', value.get('revision'))
        if type(version) is int:
            return inline(f"{value['id']}@{version}")
    return '(unrecognized reference; read complete work fields)'


def project_snapshot_text(layer, workspace):
    """Describe the captured declared data; subsequent queries read current files."""
    view = layer['project_data']
    kind, instance, role = view['kind'], view['instance'], view['role']
    labels = {'work': 'Project work', 'map': 'Material map', 'plans': 'Plan'}
    lines = [f"### {labels[kind]} snapshot · {inline(role)}", '',
             'Source: ' + inline(layer['source'])]
    if view.get('error'):
        lines.append('Unavailable: ' + view['error'])
    else:
        key = {'work': 'work', 'map': 'files', 'plans': 'items'}[kind]
        value = view['value']
        records = value[key]
        shown = records[:3]
        lines.append(f'{len(records)} {key} records captured for this response; showing {len(shown)} in source order.')
        for record in shown:
            if kind == 'map':
                line = inline(record['path'])
                if record.get('note'):
                    line += ' · note: ' + exact_ref(record['note'])
                if record.get('role'):
                    line += ' · role: ' + inline(record['role'])
            else:
                line = record_line(record)
                if record.get('task'):
                    line += ' · task: ' + exact_ref(record['task'])
                refs = record.get('refs')
                if isinstance(refs, list):
                    line += f' · refs ({min(3, len(refs))}/{len(refs)} shown): ' + ', '.join(exact_ref(ref) for ref in refs[:3])
                if isinstance(record.get('steps'), list):
                    line += f" · steps: {len(record['steps'])}"
            lines.append('- ' + line)
    lines.append('Read current ' + ('map' if kind == 'map' else 'state') + ': ' + inline(
        command(workspace, 'context', instance, '--section', 'materials') if kind == 'map'
        else command(workspace, 'state', instance, role)))
    lines.append('Read current exact source: ' + inline(command(workspace, 'context', instance, '--source', layer['source'])))
    return '\n'.join(lines)


def instance_text(context, workspace):
    instance = context['instance']
    selected = context.get('section', 'overview')
    if selected == 'overview':
        return overview_text(context, workspace)
    parts = [f'# Instance {inline(instance)}',
             f"Extension: {inline(context.get('package', 'unspecified'))}\n\nDirectory: {inline(context.get('instance_directory', 'unspecified'))}"]
    parts.append('Project: ' + context['description'] if 'description' in context
                 else 'No project description declared. Read the project context sources below.')
    overview = selected == 'overview'
    if selected == 'source':
        for source in context['sources']:
            parts.append(heading('Source ' + inline(source['id']), instruction_text(source)))
            if source.get('file'):
                link = quote(source['file'], safe='/')
                if '#' in source.get('source', ''):
                    link += '#' + quote(source['source'].split('#', 1)[1])
                parts.append('[Open source file](' + link + ')')
            elif isinstance(source.get('source'), str) and Path(source['source']).is_absolute():
                parts.append('[Open source file](' + quote(source['source'], safe='/') + ')')
        return '\n\n'.join(parts) + '\n'
    if selected == 'instructions':
        layers = [*context.get('instructions', [])]
        core = context.get('core_ontology', {}).get('instructions')
        if core:
            layers.append(core)
        parts.append(heading('Common instructions', '\n\n'.join(
            f'### Layer {index}\n\n{instruction_text(layer)}' for index, layer in enumerate(layers, 1)) or 'No common instruction sources declared.'))
        parts.append('Read the selected skill to obtain its additional instructions and contract:\n\n' + detail_command(workspace, instance, 'skills'))
    if selected == 'project':
        project = [project_snapshot_text(item, workspace) if item.get('project_data') else instruction_text(item)
                   for item in context.get('instance_files', [])]
        if context.get('parameters'):
            project.append('Parameters:\n\n' + structured_text(context['parameters']))
        project.extend(instruction_text(item) for item in context.get('parameter_files', {}).values())
        parts.append(heading('Project documents', '\n\n'.join(project) or 'No project context documents declared. Project contents have not been inferred.'))
        parts.append(heading('Complete source catalog', sources_text(context.get('source_catalog', []), workspace, instance, full=True)))
    if overview:
        parts.append(heading('Project context', f"{len(context.get('instance_files', []))} declared context documents.\n\n" + detail_command(workspace, instance, 'project')))
    for section, key, label in (('work', 'project_state', 'Project work'), ('plans', 'plans', 'Plans')):
        if overview or selected == section:
            documents = context.get(key, [])
            text = '\n\n'.join(document_text(doc, section, not overview, workspace, instance) for doc in documents)
            if not text:
                text = 'No declared documents were resolved; no project state inferred.'
            if context.get('state_error'):
                text += '\n\nUnavailable: ' + context['state_error']
            if section == 'plans':
                for role, entries in context.get('plan_entries', {}).items():
                    for entry in entries:
                        text += f'\n\nRole {inline(role)}, entry {inline(entry)} — select or resume work:\n\n' + fence(operation_command(workspace, 'roadmap.context', {'instance': instance, 'entry': entry}), 'bash')
            parts.append(heading(label, text))
    if overview or selected == 'runs':
        runs = context.get('runs', [])
        opened = [run for run in runs if run.get('status') in {'active', 'waiting'}]
        shown = opened[:PREVIEW_LIMIT] if overview else runs
        text = f'{len(runs)} recorded runs; {len(opened)} active or waiting. Showing {len(shown)}' + (' active or waiting runs.' if overview else ' runs.')
        for run in shown:
            text += '\n\n- ' + record_line(run) + f" · revision: {inline(run.get('revision'))}"
            if not overview:
                text += '\n\nInput:\n\n' + structured_text(run.get('input'))
            elif isinstance(run.get('input'), str):
                supplied = run['input']
                text += '\n\nAssignment: ' + inline(supplied[:160])
                if len(supplied) > 160:
                    text += f' (showing 160 of {len(supplied)} characters; resume reads the exact assignment).'
            elif isinstance(run.get('input'), dict):
                text += '\n\nInput fields: ' + ', '.join(inline(name) for name in run['input']) + '. Resume reads the exact input.'
            text += '\n\n' + fence(command(workspace, 'resume', run['id']), 'bash')
        if overview:
            text += '\n\n' + detail_command(workspace, instance, 'runs')
        parts.append(heading('Runtime runs', text))
    if overview or selected == 'skills':
        entries = context.get('entries', {})
        shown = list(entries.items())[:PREVIEW_LIMIT] if overview else list(entries.items())
        text = f'{len(entries)} entry skills; showing {len(shown)}.'
        for name, item in shown:
            description = item.get('description', '') if isinstance(item, dict) else str(item)
            text += f'\n\n- {inline(name)}: {description}\n\n' + fence(command(workspace, 'context', instance, '--skill', name), 'bash')
            if not overview and isinstance(item, dict):
                extra = {key: value for key, value in item.items() if key != 'description'}
                if extra:
                    text += '\n\n' + structured_text(extra)
        if overview:
            text += '\n\n' + detail_command(workspace, instance, 'skills')
        parts.append(heading('Skills', text))
    if overview or selected == 'connections':
        groups = context.get('connections', {})
        cards = []
        for caller, group in groups.items():
            if isinstance(group, dict) and isinstance(group.get('available'), bool):
                cards.append((None, caller, group))
            elif isinstance(group, dict):
                cards.extend((caller, alias, card) for alias, card in group.items())
        shown = cards[:PREVIEW_LIMIT] if overview else cards
        text = f'{len(cards)} configured calls; showing {len(shown)}.'
        for caller, alias, card in shown:
            text += '\n\n- ' + (inline(caller) + ' → ' if caller else '') + inline(alias)
            if not card.get('available'):
                text += ': unavailable — ' + card.get('error', 'No reason supplied')
            else:
                text += ' → ' + inline(card.get('skill', card.get('use', card.get('instance', card.get('extension', 'target')))))
            query = card.get('describe')
            if query:
                text += '\n\n' + fence(operation_command(workspace, query['operation'], query.get('args', {})), 'bash')
                if caller and card.get('available'):
                    text += '\n\nAfter reading the contract, supply the actual assignment:\n\n' + fence(operation_command(workspace, 'run.start', {
                        'instance': instance, 'caller_skill': caller, 'connection': alias,
                        'input': 'ASSIGNMENT'}), 'bash')
        if overview:
            text += '\n\n' + detail_command(workspace, instance, 'connections')
        parts.append(heading('Connections', text))
    if overview or selected == 'materials':
        materials = context.get('materials', [])
        mapped = context.get('mapped_materials')
        text = f'{len(materials)} workspace-store materials.'
        if mapped is None:
            text += ' No map file list resolved; map completeness is unknown.'
        else:
            text += f' {len(mapped)} mapped files.'
        if context.get('map_error'):
            text += '\n\nMap unavailable: ' + context['map_error']
        for label, records in [('Workspace-store', materials), ('Map', mapped or [])]:
            shown = records[:PREVIEW_LIMIT] if overview else records
            text += f'\n\n### {label}: showing {len(shown)} of {len(records)}'
            for record in shown:
                reference = record.get('note', record) if isinstance(record, dict) else record
                text += '\n\n' + reference_text(reference, workspace, instance)
                if isinstance(record, dict) and 'path' in record:
                    text += '\n\nPath: ' + inline(record['path'])
        if overview:
            text += '\n\n' + detail_command(workspace, instance, 'materials')
        parts.append(heading('Materials', text))
    if overview:
        parts.append(heading('Instruction and context sources', sources_text(context.get('source_catalog', []), workspace, instance)))
        parts.append('Common rules:\n\n' + detail_command(workspace, instance, 'instructions'))
    return '\n\n'.join(parts) + '\n'


def roadmap_text(context, workspace):
    instance = context['instance']
    parts = [f'# Work selection in {inline(instance)}',
             f"Entry: {inline(context['entry'])}. Mode: {inline(context['mode'])}."]
    if context.get('choices'):
        parts.append('Several open works match. Select one explicitly:')
        for choice in context['choices']:
            parts.append(record_line(choice))
            parts.append(fence(operation_command(workspace, 'roadmap.context', {
                'instance': instance, 'entry': context['entry'], 'work': choice['id']}), 'bash'))
    elif context.get('work'):
        parts.append(heading('Selected project work', structured_text(context['work'])))
    elif context.get('item'):
        parts.append('Selected the next unlinked plan item in document order. Priority, dependencies, and readiness have not been evaluated.')
    else:
        parts.append('No matching open work or unlinked plan candidate was selected.')
    for name in ('roadmap', 'item', 'step', 'stage', 'waiting_for', 'children', 'refs', 'connection', 'source'):
        if context.get(name) is not None:
            parts.append(heading(name.replace('_', ' ').capitalize(), structured_text(context[name])))
    skill = context.get('skill')
    if skill:
        parts.append(heading('Selected skill', inline(skill)))
        source = context.get('source')
        if context.get('connection'):
            query = {'instance': instance, 'caller_skill': context['entry'], 'connection': context['connection']}
            parts.append(fence(operation_command(workspace, 'connection.describe', query), 'bash'))
        elif not source:
            parts.append(fence(command(workspace, 'context', instance, '--skill', skill), 'bash'))
    task = context.get('task_material')
    if isinstance(task, dict):
        if task.get('available'):
            parts.append(heading('Exact task', reference_text({key: task[key] for key in ('id', 'version')}, workspace, instance)))
            parts.append(fence(task['text'], 'text'))
        else:
            parts.append(heading('Exact task unavailable', reference_text(task, workspace, instance)))
    return '\n\n'.join(parts) + '\n'


def run_text(operation, run, workspace):
    parts = [f'# {operation}', record_line(run)]
    for key in ('package', 'instance', 'state', 'revision', 'parent', 'waiting_for'):
        if key in run:
            parts.append(f'{key}: {inline(run[key])}')
    for key in ('input', 'checkpoint', 'question', 'answer', 'result', 'input_materials', 'result_materials'):
        if run.get(key) is not None and run[key] != '':
            parts.append(heading(key.replace('_', ' ').capitalize(), structured_text(run[key])))
    if isinstance(run.get('id'), str):
        parts.append(heading('Read execution context', fence(run.get('worker_command') or command(workspace, 'resume', run['id']), 'bash')))
    # These are diagnostic records, available in the explicitly requested formats.
    accounted = {'id', 'title', 'entry', 'status', 'stage', 'step', 'work', 'waiting_for', 'package', 'instance',
                 'state', 'revision', 'parent', 'input', 'checkpoint', 'question', 'answer', 'result',
                 'input_materials', 'result_materials', 'settings', 'history', 'input_snapshot', 'result_snapshot',
                 'format_version', 'children', 'entry_skill', 'worker_command'}
    extra = {key: value for key, value in run.items() if key not in accounted}
    if run.get('children'):
        parts.append(heading('Child runs', structured_text(run['children'])))
    if extra:
        parts.append(heading('Additional fields', structured_text(extra)))
    return '\n\n'.join(parts) + '\n'


def material_text(material, workspace, instance=None):
    parts = ['# Material', reference_text({'id': material['id'], 'revision': material['revision']}, workspace, instance)]
    header = material.get('header', {})
    if header:
        parts.append(heading('Metadata', structured_text(header)))
    if 'body' in material:
        parts.append(heading('Content', material['body']))
    elif 'markdown' in material:
        # A source document is returned exactly, including its own front matter.
        parts.append(heading('Exact source document', fence(material['markdown'], 'text')))
    if material.get('path'):
        parts.append('Source path: ' + inline(material['path']))
    return '\n\n'.join(parts) + '\n'


def graph_text(graph, workspace, instance=None, arguments=None):
    parts = ['# Material relationships', f"{len(graph['nodes'])} exact nodes; {len(graph['edges'])} directed edges."]
    if arguments:
        parts.append(f"Selected endpoint: {inline(str(arguments['id']) + '@' + str(arguments['revision']))}. Direction: {inline(arguments.get('direction', 'outgoing'))}.")
        if arguments.get('relation'):
            parts.append('Relation filter: ' + inline(arguments['relation']))
    for edge in graph['edges']:
        source, target = edge['source'], edge['target']
        parts.append(f"- {inline(str(source['id']) + '@' + str(source['revision']))} → {inline(edge['relation'])} → {inline(str(target['id']) + '@' + str(target['revision']))}")
    for node in graph['nodes']:
        parts.append(reference_text(node, workspace, instance))
    return '\n\n'.join(parts) + '\n'


def render_response(operation, response, arguments=None, workspace='.'):
    arguments = arguments or {}
    if not response['ok']:
        text = f"Action failed: {operation}\n\n{response['error']}\n"
        if isinstance(arguments.get('run'), str):
            text += '\nRead current instructions and revision:\n\n' + fence(command(workspace, 'resume', arguments['run']), 'bash') + '\n'
        elif isinstance(arguments.get('instance'), str):
            text += '\nRead the instance context:\n\n' + fence(command(workspace, 'context', arguments['instance']), 'bash') + '\n'
        return text
    result = response['result']
    wrapped = isinstance(result, dict) and result.get('committed') is True and 'result' in result
    content = result['result'] if wrapped else result
    if operation in {'guide', 'guide.get', 'skill.context', 'run.context'}:
        text = render_context(operation, content, workspace)
        if content.get('run_id') and content.get('status') in {'active', 'waiting'}:
            text += '\n' + heading('Continue this run', fence(operation_command(workspace, 'run.checkpoint', {
                'run': content['run_id'], 'revision': content['revision'], 'note': 'CHECKPOINT'}), 'bash')) + '\n'
    elif operation == 'instance.context':
        text = instance_text(content, workspace)
    elif operation in {'state.read', 'state.save'}:
        parts = ['# Project state' + (' saved' if operation == 'state.save' else ''),
                 'Instance: ' + inline(content['instance'])]
        parts.extend(document_text(doc, 'work' if doc['role'] == 'active' else 'plans', True,
                                   workspace, content['instance']) for doc in content['documents'])
        text = '\n\n'.join(parts) + '\n'
    elif operation == 'roadmap.context':
        text = roadmap_text(content, workspace)
    elif operation == 'material.get':
        text = material_text(content, workspace, arguments.get('instance'))
    elif operation == 'graph':
        text = graph_text(content, workspace, arguments.get('instance'), arguments)
    elif operation == 'run.call':
        text = '# Delegated work\n\n' + heading('Parent', run_text('run', content['parent'], workspace))
        text += '\n\n' + heading('Child', run_text('run', content['child'], workspace))
        if content.get('caller'):
            text += '\n\n' + heading('Caller contract and instructions', structured_text(content['caller']))
        text += '\n\n' + heading('Worker command', fence(content['worker_command'], 'bash')) + '\n'
    elif operation.startswith('run.') and isinstance(content, dict) and 'id' in content:
        text = run_text(operation, content, workspace)
    elif operation == 'run.list':
        text = '# Runtime runs\n\n' + f"{len(content['runs'])} recorded runs.\n\n"
        text += '\n\n'.join(run_text('run', run, workspace) for run in content['runs'])
    elif operation == 'extension.install':
        text = '# Extension installation\n\n' + structured_text(content) + '\n'
        if isinstance(content.get('manifest'), dict):
            text += '\n' + content['manifest'].get('description', '') + '\n'
    elif operation in {'connection.describe', 'extension.describe', 'material.describe', 'placement.context'}:
        # Instruction-bearing cards retain their complete scoped prose and fields.
        text = f'# {operation}\n\n' + structured_text(content) + '\n'
    elif operation == 'instance.list':
        text = '# Registered instances\n\n' + f"{len(content['instances'])} instances.\n"
        for instance in content['instances']:
            text += '\n' + structured_text(instance) + '\n\n' + fence(command(workspace, 'context', instance['id']), 'bash') + '\n'
    else:
        text = f'# {operation}\n\n' + structured_text(content) + '\n'
    if wrapped:
        text += '\nThe change committed. Some file views still need synchronization.\n\n' + structured_text(result.get('view_errors', [])) + '\n'
        text += '\n' + fence(operation_command(workspace, 'workspace.sync', {}), 'bash') + '\n'
    return text
