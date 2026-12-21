"""Install the released packages, not miniature substitutes or registered local projects."""
from pathlib import Path

import pytest
import yaml

from flowkit.runtime.cli import execute


PACKAGES = Path(__file__).resolve().parents[1] / 'extensions'
CASE = yaml.safe_load((Path(__file__).parent / 'fixtures/spaces/extensions.yaml').read_text(encoding='utf-8'))
RESEARCH_LIMIT = 'Правило только для исследователей этого заказчика.'
CARDS_RULE = 'RULE-cards: публикуйте только согласованные карточки.'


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


def exact_package(name):
    return f"{name}@{CASE['versions'][name]}"


def install(fk, name):
    package = exact_package(name)
    source = PACKAGES / name
    assert not (source / 'instance').exists() and not (source / 'docs-only').exists()
    assert fk('install', source)['id'] == package
    return package


def create_project(fk, folder, package, template):
    name = folder.name
    catalog = fk('project', 'templates', package)
    assert catalog['package'] == package
    assert isinstance(catalog['templates'], dict)
    description = catalog['templates'][template]
    assert description['description'].strip()
    assert isinstance(description['files'], dict)
    for file in description['files'].values():
        assert file['description'].strip()

    language = CASE['creation']['language']
    assert description['language_question']
    created = fk('project', 'create', package, template, name, folder, '--language', language)
    assert created['language'] == language
    assert f'Language for replies and new materials: {language}.' in (folder / CASE['creation']['language_files'][template]).read_text()
    assert (created['package'], created['template'], created['id']) == (package, template, name)
    assert Path(created['path']) == folder
    assert created['registered'] is False
    assert all(row['id'] != name for row in fk('instances')['instances'])
    assert isinstance(created['files'], list)
    assert sorted(created['files']) == sorted(
        path.relative_to(folder).as_posix() for path in folder.rglob('*') if path.is_file())
    assert description['files'].keys() <= set(created['files'])

    manifest = yaml.safe_load((folder / 'instance.yaml').read_text(encoding='utf-8'))
    assert (manifest['id'], manifest['extension']) == (name, package)
    assert 'parent' not in manifest and 'connections' not in manifest
    if template == 'development':
        assert set(catalog['templates']) == {'development'}
        assert set(created['files']) == set(CASE['creation']['development'])
        assert set(description['files']) == {'AGENTS.md', 'project.md', 'implement.md'}
        assert all(not (folder / path).exists() for path in CASE['creation']['forbidden'])
        agents = (folder / 'AGENTS.md').read_text(encoding='utf-8')
        assert f'session open {name}' in agents and '{{project}}' not in agents
    return manifest


def register_project(fk, folder, manifest, processes, *, local=None):
    if local:
        manifest.update({key: value for key, value in local.items() if key != 'occurrences'})
        if 'occurrences' in local:
            manifest.setdefault('occurrences', {}).update(local['occurrences'])
        write(folder / 'instance.yaml', manifest)
    registered = fk('register', folder)
    assert (registered['id'], registered['package']) == (manifest['id'], manifest['extension'])
    assert list(fk('processes', manifest['id'])['processes']) == processes
    return manifest


def project(fk, tmp_path, name, *, local=None):
    rule = CASE['projects'][name]
    folder = tmp_path / name
    manifest = create_project(fk, folder, exact_package(rule['package']), rule['template'])
    return register_project(fk, folder, manifest, rule['processes'], local=local)


@pytest.fixture
def family(fk, tmp_path):
    for name in CASE['packages']:
        install(fk, name)
    for name, rule in CASE['projects'].items():
        folder = tmp_path / name
        manifest = create_project(fk, folder, exact_package(rule['package']), rule['template'])
        local = {key: rule[key] for key in ('parent', 'connections', 'occurrences') if key in rule}
        if name in ('library', 'books'):
            (folder / 'rules/shared.md').write_text(f'RULE-{name}\n', encoding='utf-8')
        elif name == 'cards':
            (folder / 'limits.md').write_text(RESEARCH_LIMIT + '\n', encoding='utf-8')
            with (folder / 'project.md').open('a', encoding='utf-8') as rules:
                rules.write(f'\n{CARDS_RULE}\n')
        register_project(fk, folder, manifest, rule['processes'], local=local)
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
    install(fk, package)
    manifest = project(fk, tmp_path, name)
    entry = fk('session', 'open', name, '--context')['text']
    for process in CASE['projects'][name]['processes']:
        assert f'processes {name} {process}' in entry
    for skill in CASE['packages'][package]:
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
        assert entry.count('Laboratory limits') == 1
    if package == 'code-process':
        assert f'skill children {name} discuss' in entry
        assert {item['path'] for item in fk('skill', 'children', name, 'discuss')['children']} == {
            'discuss.architecture', 'discuss.scenarios', 'discuss.document'}
        assert 'investigate' not in entry
        fk('skill', 'instructions', name, CASE['research']['skill'], error='unknown_skill_occurrence')
        assert 'ship' in manifest['resources']['roadmaps'] and 'tasks' in manifest['resources']['roles']


def test_document_and_implement_are_independent_requests_in_one_project(fk, tmp_path):
    install(fk, 'code-process')
    name = 'manual'
    project(fk, tmp_path, name)
    folder = tmp_path / name

    def project_files():
        return {path.relative_to(folder): path.read_bytes() for path in folder.rglob('*') if path.is_file()}

    before = project_files()
    registration, = fk('instances')['instances']
    processes = fk('processes', name)['processes']
    session = fk('session', 'open', name)['session']
    instructions = {}
    for order in CASE['independent_requests']:
        for skill in order:
            result = fk('skill', 'instructions', name, skill, '--session', session)
            assert (result['instance'], result['skill']) == (name, skill)
            text = result['text']
            assert text.strip()
            assert ('Delivery boundary' in text) == (skill == 'implement')
            assert text == instructions.setdefault(skill, text)
            assert fk('processes', name)['processes'] == processes
            assert project_files() == before
        assert fk('instances')['instances'] == [registration]
    assert instructions['document'] != instructions['implement']


def test_research_connection_alone_does_not_add_skill_occurrences(fk, tmp_path):
    install(fk, 'research')
    project(fk, tmp_path, 'lab')
    install(fk, 'code-process')
    name = 'cards'
    manifest = project(fk, tmp_path, name, local={'connections': CASE['projects'][name]['connections']})
    spec = CASE['research']
    assert manifest['connections'] == {'research': 'lab'}
    assert spec['skill'].rsplit('.', 1)[0] not in manifest.get('occurrences', {})
    for parent in ('discuss', 'discuss.architecture'):
        children = fk('skill', 'children', name, parent)['children']
        assert not any(child['path'].endswith('.investigate') for child in children)
    fk('skill', 'instructions', name, 'investigate', error='unknown_skill')
    for absent in (spec['skill'], *spec['absent']):
        fk('skill', 'instructions', name, absent, error='unknown_skill_occurrence')


def test_wiki_discovers_descendants_but_not_connections(family, tmp_path):
    fk = family
    data = CASE['knowledge']
    for name in ('books', 'library'):
        save(fk, tmp_path, name, 'notes/isbn.md', f'# ISBN: {name}')
    for name in ('manual', 'cards'):
        save(fk, tmp_path, name, data['path'], data['text'], data['metadata'])
    save(fk, tmp_path, 'lab', 'observations/isbn.md', '# ISBN: lab', CASE['research']['observation'])
    opened = fk('session', 'open', 'cards', '--context')
    entry = opened['text']
    assert entry.count('RULE-library') == entry.count('RULE-books') == 1
    assert entry.index('RULE-library') < entry.index('RULE-books') < entry.index(CARDS_RULE)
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
    marker = RESEARCH_LIMIT
    parent_path = route.rsplit('.', 1)[0]
    assert route in {item['path'] for item in fk('skill', 'children', 'cards', parent_path)['children']}
    for absent in spec['absent']:
        fk('skill', 'instructions', 'cards', absent, error='unknown_skill_occurrence')
    contract = fk('skill', 'view', 'cards', route, 'contract')['text']
    assert contract.strip() and contract == fk('skill', 'view', 'lab', 'investigate', 'contract')['text']
    lab_rule = 'Только внутри изолированной копии лаборатории.'
    with (tmp_path / 'lab/method.md').open('a', encoding='utf-8') as rules:
        rules.write(lab_rule)
    assert lab_rule in fk('session', 'open', 'lab', '--context')['text']
    cards_entry = fk('session', 'open', 'cards', '--context')['text']
    assert lab_rule not in cards_entry and marker not in cards_entry
    assert marker not in fk('skill', 'instructions', 'cards', 'execute')['text']
    assert marker not in fk('skill', 'instructions', 'lab', 'prototype')['text']
    brief = fk('skill', 'brief', 'cards', route)['text']
    assert all(field in brief for field in spec['inputs'])
    children = fk('skill', 'children', 'cards', route)['children']
    assert {item['path'] for item in children} == {route + '.' + child for child in CASE['packages']['research'][1:]}
    for child in children:
        text = fk('skill', 'instructions', 'cards', child['path'])['text']
        assert text.count(marker) == 1 and 'Delivery boundary' not in text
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
    assert instructions['selection']['package'] == exact_package('research')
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
    install(fk, 'code-process')
    project(fk, tmp_path, 'cards', local={'settings': {'deliver': {'review_required': False}}})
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
        'skill': 'execute', 'inputs': inputs, 'return': 'Сохранить результат.', 'result': 'Результат реализации.'}}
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
    assert 'Carry out exactly the agreed slice' in handoff and 'Assess a specific revision' not in handoff
    assert f'independent_review: {str(independent_review).lower()}' in handoff and 'review_required: false' in handoff
    job['assignment']['skill'] = 'review'
    write(tmp_path / 'job.yaml', job)
    assert fk(*create, error='assignment_input_missing')['missing'] == ['implementation-result']
