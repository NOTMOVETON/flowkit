"""Render a saved assignment and record the precise sources of its contents."""
from __future__ import annotations

from dataclasses import replace

from .assembly import join_fragments, skill_view
from .occurrence import skill_source
from .report import fenced
from .resolver import Resolver, markdown, section
from .yamlio import dump


def _identity(fragment):
    source = fragment.get('source') or fragment.get('origin') or {}
    address, digest = source.get('address'), source.get('digest')
    if address and digest:
        return address, digest, fragment['text']
    return None


def _input_fragment(name, entry, source):
    heading = f'### {name}'
    if 'material' in entry:
        instance, ref = entry['material']['instance'], entry['material']['ref']
        archive = entry['archive']
        return {
            'text': f'{heading}\n\n`{instance} {ref}`\n\n' + fenced(entry['markdown'], 'markdown'),
            'source': {
                'address': f'material:{instance}/{ref}', 'owner': 'instance', 'id': instance,
                'path': entry['path'], 'origin': archive, 'archive': archive, 'digest': entry['digest'],
            },
            'dependencies': [section(source, ('material',)).source()],
        }
    if 'data' in entry:
        format_ = 'data'
        body = fenced(dump(entry['data']), 'yaml')
    else:
        format_ = 'text'
        body = fenced(entry['text'], 'text')
    return {'text': f'{heading}\n\n{body}', 'source': section(source, (format_,)).source()}


def render_assignment(snapshot, target, details, inputs, scope, delivered_base):
    resolver = Resolver(snapshot.registry)
    work = details.work
    path = snapshot.resources(target)['works/tree']['path']
    resource = resolver.read(resolver.instance_owner(target, path), snapshot)
    revision = section(resource, ('works', work['id']))
    if resource.value['format'] == 1:
        revision = section(revision, (str(work['revision'] - 1),))
    assignment = section(revision, ('assignment',))
    occurrence = details.occurrence
    source = skill_source(occurrence, scope, snapshot)
    header = section(replace(source, value=markdown(source.value, source.address)), ('frontmatter', 'name'))
    if scope.session is not None:
        snapshot.registry.store.snapshot(resource.raw)
        snapshot.registry.store.snapshot(source.raw)

    fragments = [{'text': f"# {work['title']}", 'source': section(revision, ('title',)).source()}]
    if description := work['description']:
        fragments.append({'text': description, 'source': section(revision, ('description',)).source()})
    if question := work['main_question']:
        fragments.append({'text': f'## Основной вопрос\n\n{question}',
                          'source': section(revision, ('main_question',)).source()})
    if questions := work['questions']:
        ordered = '\n'.join(f'{index}. {question}' for index, question in enumerate(questions, 1))
        fragments.append({'text': f'## Вопросы\n\n{ordered}', 'source': section(revision, ('questions',)).source()})

    fragments.append({
        'text': f'## Инструкция навыка\n\n{header.value} · `{occurrence.path}`',
        'source': header.source(),
        'dependencies': [section(assignment, ('selection', 'occurrence')).source()],
    })
    delivered = set()
    if scope.session is not None:
        delivered = {key for base in delivered_base if (key := _identity(base)) is not None}
    fragments.extend(fragment for fragment in skill_view(occurrence, 'full', scope, snapshot).fragments
                     if _identity(fragment) not in delivered)

    if inputs:
        source = section(assignment, ('inputs',))
        fragments.append({'text': '## Входные данные', 'source': source.source()})
        fragments.extend(_input_fragment(name, entry, section(source, (name,))) for name, entry in inputs.items())
    for key, title in (('result', 'Ожидаемый результат'), ('return', 'Условия возврата')):
        fragments.append({'text': f'## {title}\n\n{details.assignment[key]}',
                          'source': section(assignment, (key,)).source()})
    return join_fragments(fragments)
