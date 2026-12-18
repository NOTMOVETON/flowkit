"""Install the released packages, not miniature substitutes or registered local projects."""
from pathlib import Path
import shutil

import pytest
import yaml

from flowkit.runtime.cli import execute


PACKAGES = Path(__file__).resolve().parents[1] / 'extensions'
CASE = yaml.safe_load((Path(__file__).parent / 'fixtures/spaces/extensions.yaml').read_text(encoding='utf-8'))


def write(path, data):
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding='utf-8')
    return path


@pytest.fixture
def fk(tmp_path):
    def run(*args, error=None):
        call = execute('flowkit', ('--workspace', str(tmp_path), *map(str, args)), format='yaml')
        if error:
            assert call.exit_code and call.envelope['error']['code'] == error, call.envelope
            return call.envelope['error']
        assert not call.exit_code, (args, call.envelope)
        return call.envelope['result']

    assert run('init', tmp_path)['core'] == CASE['core']
    return run


def project(fk, tmp_path, name, *, linked=False, settings=None):
    rule = CASE['projects'][name]
    folder = tmp_path / name
    shutil.copytree(PACKAGES / rule['package'] / rule['template'], folder)
    path = folder / 'instance.yaml'
    manifest = yaml.safe_load(path.read_text(encoding='utf-8'))
    if linked:
        manifest.update(id=name, **{key: rule[key] for key in ('parent', 'connections') if key in rule})
    if settings:
        manifest['settings'] = settings
    write(path, manifest)
    assert fk('register', folder)['id'] == name
    assert list(fk('processes', name)['processes']) == rule['processes']
    return manifest


@pytest.fixture
def family(fk, tmp_path):
    for name in CASE['packages']:
        fk('install', PACKAGES / name)
    for name in CASE['projects']:
        project(fk, tmp_path, name, linked=True)
    return fk


def save(fk, tmp_path, name, path, text, metadata=None, *, session=None, error=None):
    key = ('--session', session or fk('session', 'open', name)['session'])
    fk('material', 'open', name, path, *key)
    file = tmp_path / name / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding='utf-8')
    meta = ('--metadata-file', write(tmp_path / 'metadata.yaml', metadata)) if metadata else ()
    return fk('material', 'save', name, path, *meta, *key, error=error)


def ref(note):
    return f"{note['id']}@{note['version']}"


@pytest.mark.parametrize('name', ['library', 'lab', 'cards', 'manual'])
def test_package_is_independent_and_has_executable_views(fk, tmp_path, name):
    package = CASE['projects'][name]['package']
    version = CASE['versions'][package]
    assert fk('install', PACKAGES / package)['id'] == f'{package}@{version}'
    manifest = project(fk, tmp_path, name)
    entry = fk('session', 'open', name, '--context')['text']
    for process in CASE['projects'][name]['processes']:
        assert f'processes {name} {process}' in entry
    for skill in CASE['packages'][package]:
        if name == 'manual' and skill in {'implement', 'prepare', 'execute', 'review'}:
            assert f'`{skill}`' not in entry and f'skill instructions manual {skill}' not in entry
            continue
        assert skill in entry
        for view in ('header', 'brief', 'instructions'):
            assert fk('skill', view, name, skill)['text'].strip()
    for role, config in manifest['resources']['roles'].items():
        for kind in config['types']:
            placement = fk('placement', 'context', name, '--role', role, '--type', kind)
            assert placement['template'].strip().startswith('#')
            assert placement['instructions'] and placement['directory'] == config['directory']
    for plan in manifest['resources'].get('roadmaps', {}):
        assert not fk('roadmap', 'next', name, plan)['item']
    if package == 'research':
        assert entry.count('Пределы работы лаборатории') == 1
    if package == 'code-process':
        assert f'skill children {name} discuss' in entry
        assert {item['path'] for item in fk('skill', 'children', name, 'discuss')['children']} == {
            'discuss.architecture', 'discuss.scenarios', 'discuss.document'}
        fk('skill', 'instructions', name, 'discuss.investigate', error='connection_unbound')
    if name == 'manual':
        fk('processes', name, 'deliver', error='unknown_process')
        assert 'ship' not in manifest['resources']['roadmaps'] and 'tasks' not in manifest['resources']['roles']
        assert 'Граница поставки' not in entry
        fk('placement', 'context', name, '--role', 'tasks', '--type', f'code-process.slice@{version}',
           error='unknown_role')


def test_wiki_discovers_descendants_but_not_connections(family, tmp_path):
    fk = family
    data = CASE['knowledge']
    for name in ('books', 'library'):
        (tmp_path / name / 'rules/shared.md').write_text(f'RULE-{name}\n', encoding='utf-8')
        save(fk, tmp_path, name, 'notes/isbn.md', f'# ISBN: {name}')
    for name in ('manual', 'cards'):
        save(fk, tmp_path, name, data['path'], data['text'], data['metadata'])
    save(fk, tmp_path, 'lab', 'observations/isbn.md', '# ISBN: lab', CASE['research']['observation'])
    opened = fk('session', 'open', 'cards', '--context')
    entry = opened['text']
    assert entry.count('RULE-library') == entry.count('RULE-books') == 1
    assert entry.index('RULE-library') < entry.index('RULE-books') < entry.index('Границы разработки')
    key = ('--session', opened['session'])
    for route in ['library::curate', 'books::curate', 'library::create-instance']:
        assert route in entry
        assert route in fk('skill', 'instructions', 'cards', route, *key)['text']
    find = ('material', 'find', 'cards', data['query'])
    assert len(fk(*find, *key)['matches']) == 1
    shared = fk(*find, '--wiki', *key)
    assert [row['instance'] for row in shared['matches']] == data['wiki_members']
    first = shared['matches'][0]
    assert 'ISBN: books' in fk('read', 'cards', ref(first), '--wiki', *key)['markdown']
    fk('read', 'cards', ref(first), *key, error='material_missing')
    (tmp_path / 'books/notes/isbn.md').write_text('# Неизвестная правка', encoding='utf-8')
    diff, = fk(*find, '--wiki', *key)['changes']
    assert diff['instance'] == 'books' and 'Неизвестная правка' in diff['diff']


def test_research_handoff_and_return_to_the_product(family, tmp_path):
    fk = family
    spec = CASE['research']
    route = spec['skill']
    marker = 'Правило только для исследователей этого заказчика.'
    (tmp_path / 'cards/research.md').write_text(marker, encoding='utf-8')
    lab_rule = 'Только внутри изолированной копии лаборатории.'
    with (tmp_path / 'lab/method.md').open('a', encoding='utf-8') as rules:
        rules.write(lab_rule)
    assert lab_rule in fk('session', 'open', 'lab', '--context')['text']
    assert lab_rule not in fk('session', 'open', 'cards', '--context')['text']
    assert marker not in fk('skill', 'instructions', 'cards', 'execute')['text']
    assert marker not in fk('skill', 'instructions', 'lab', 'prototype')['text']
    brief = fk('skill', 'brief', 'cards', route)['text']
    assert all(field in brief for field in spec['inputs'])
    children = fk('skill', 'children', 'cards', route)['children']
    assert {item['path'] for item in children} == {route + '.' + child for child in CASE['packages']['research'][1:]}
    for child in children:
        text = fk('skill', 'instructions', 'cards', child['path'])['text']
        assert text.count(marker) == 1 and 'Граница поставки' not in text
        assert text.count(lab_rule) == 1
    parent = fk('session', 'open', 'cards')['session']
    request = tmp_path / 'request.yaml'
    job = {'title': 'Сравнить поиск', 'current_state': 'Доступна модель с двумя книгами.',
           'assignment': {'skill': route, 'inputs': {key: {'text': value} for key, value in spec['inputs'].items()},
                          'result': 'Отчёт и наблюдения.', 'return': 'Указать проверенные ссылки.'}}
    create = ('work', 'create', 'cards', '--input-file', request, '--session', parent)
    inputs = job['assignment']['inputs']
    for field in spec['inputs']:
        item = inputs.pop(field)
        write(request, job)
        assert fk(*create, error='assignment_input_missing')['missing'] == [field]
        inputs[field] = item
    write(request, job)
    work = fk(*create)
    child = fk('session', 'open', 'cards', '--parent', parent)['session']
    instructions = fk('work', 'instructions', 'cards', work['id'], '--session', child)
    assert instructions['selection']['owner'] == 'lab'
    assert instructions['text'].count(lab_rule) == 1
    assert marker in instructions['text'] and all(value in instructions['text'] for value in spec['inputs'].values())
    started = fk('work', 'start', 'cards', work['id'], '--session', child)
    observation = save(fk, tmp_path, 'lab', 'observations/case.md', '# Модель\n\nORWELL и Orwell → book-1.',
                       spec['observation'], session=child)
    evidence = {'relation': 'core.based_on@0.3.0', 'target': {'kind': 'note', 'id': observation['id'], 'version': 1}}
    report = save(fk, tmp_path, 'lab', 'reports/comparison.md', '# Регистр не влияет на результат модели.',
                  {**spec['report'], 'relations': [evidence]}, session=child)
    assert fk('material', 'impact', 'lab', report['path'], '--session', child)['outgoing'][0]['target'] == evidence['target']
    assert 'модели' in fk('read', 'lab', ref(report), '--session', parent)['markdown']
    fk('read', 'cards', ref(report), '--wiki', '--session', parent, error='material_missing')
    outcome = write(tmp_path / 'answer.yaml', {'text': 'Оба запроса нашли book-1 только на модели в lab.',
                                               'materials': [ref(report), ref(observation)]})
    done = fk('close', work['id'], '--project', 'cards', '--revision', started['revision'],
              '--outcome-file', outcome, '--session', child)
    assert done['status'] == 'done'
    answer = fk('work', 'show', 'cards', work['id'], '--session', parent)['outcome']
    assert [ref(item) for item in answer['materials']] == [ref(report), ref(observation)]


def test_research_steps_require_their_own_inputs(family, tmp_path):
    fk = family
    spec = CASE['research']
    for step, fields in spec['steps'].items():
        route = f"{spec['skill']}.{step}"
        brief = fk('skill', 'brief', 'cards', route)['text']
        assert all(f'`{key}`' in brief for key in fields)
        for missing in fields:
            inputs = {key: {'text': value} for key, value in fields.items() if key != missing}
            assignment = {'skill': route, 'inputs': inputs, 'return': 'Ответить заказчику.', 'result': 'Свидетельство.'}
            request = write(tmp_path / 'step.yaml', {'title': step, 'current_state': 'Проверка входов.',
                                                     'assignment': assignment})
            error = fk('work', 'create', 'cards', '--input-file', request, error='assignment_input_missing')
            assert error['missing'] == [missing]


@pytest.mark.parametrize('independent_review', [True, False])
def test_two_checks_and_exact_delivery_inputs(fk, tmp_path, independent_review):
    fk('install', PACKAGES / 'code-process')
    project(fk, tmp_path, 'cards', settings={'deliver': {'review_required': False}})
    assert fk('processes', 'cards', 'deliver')['description']['review_required'] is False
    check = CASE['acceptance']
    session = fk('session', 'open', 'cards')['session']
    task_path = 'work/tasks/key.md'
    for invalid in check['invalid']:
        save(fk, tmp_path, 'cards', task_path, '# Подготовка', invalid, session=session, error='schema_validation')
        (tmp_path / 'cards' / task_path).unlink()
    metadata = {'attributes': {**check['strict']['attributes'], 'independent_review': independent_review}}
    task = save(fk, tmp_path, 'cards', task_path, '# Проверка повторного ввода', metadata, session=session)
    plan = save(fk, tmp_path, 'cards', 'work/plans/repeat.md', '# Повторить один ввод дважды')
    inputs = {field: {'material': {'instance': 'cards', 'ref': ref(note)}} for field, note in [('task', task), ('plan', plan)]}
    job = {'title': 'Проверить повтор', 'current_state': 'Критерии согласованы.', 'assignment': {
        'skill': 'execute', 'inputs': inputs, 'return': 'Сохранить результат.', 'result': 'Кандидат.'}}
    create = ('work', 'create', 'cards', '--input-file', tmp_path / 'job.yaml')
    write(tmp_path / 'job.yaml', job)
    assert fk(*create, error='assignment_input_missing')['missing'] == ['checkout']
    inputs['checkout'] = {'text': 'Локальная копия приложения.'}
    write(tmp_path / 'job.yaml', job)
    job_id = fk(*create)['id']
    changed = save(fk, tmp_path, 'cards', task_path, '# Другая задача', check['human'], session=session)
    assert changed['version'] == 2
    worker = fk('session', 'open', 'cards', '--parent', session)['session']
    handoff = fk('work', 'instructions', 'cards', job_id, '--session', worker)['text']
    assert 'Проверка повторного ввода' in handoff and 'Другая задача' not in handoff
    assert 'Выполни ровно согласованный срез' in handoff and 'Оцени и предъяви' not in handoff
    assert f'independent_review: {str(independent_review).lower()}' in handoff and 'review_required: false' in handoff
    job['assignment']['skill'] = 'review'
    write(tmp_path / 'job.yaml', job)
    assert fk(*create, error='assignment_input_missing')['missing'] == ['candidate']
