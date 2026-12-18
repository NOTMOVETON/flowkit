"""Public CLI checks for the RSVP occurrence and delivery coordination scenario."""

from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import yaml

from test_extensions import CASE, PACKAGES, fk, project, ref, save, write


RSVP = CASE['rsvp']
EXAMPLE = PACKAGES.parent / 'examples/rsvp'
ARCHITECT = 'discuss.architecture'
PROTOTYPE = f'{ARCHITECT}.prototype'


def install(fk, name):
    package = f"{name}@{CASE['versions'][name]}"
    assert fk('install', PACKAGES / name)['id'] == package
    return package


def children(fk, project_id, path):
    return [child['path'] for child in fk('skill', 'children', project_id, path)['children']]


def assignment(fk, tmp_path, project_id, session, path, title, inputs, result, return_to):
    """Reject every individually omitted input before saving the complete assignment."""
    request = tmp_path / 'assignment.yaml'
    create = ('work', 'create', project_id, '--input-file', request, '--session', session)
    job = {'title': title, 'current_state': 'Входы согласованы.', 'assignment': {
        'skill': path, 'result': result, 'return': return_to,
    }}
    for omitted in inputs:
        job['assignment']['inputs'] = {name: value for name, value in inputs.items() if name != omitted}
        write(request, job)
        assert fk(*create, error='assignment_input_missing')['missing'] == [omitted]
    job['assignment']['inputs'] = inputs
    write(request, job)
    return fk(*create)


@pytest.fixture
def rsvp_dev(fk, tmp_path):
    install(fk, 'research')
    project(fk, tmp_path, 'lab')
    assert install(fk, 'code-process') == RSVP['development']['extension']
    project(fk, tmp_path, 'cards')  # Same package, without the occurrence settings.
    development = RSVP['development']
    name = development['id']
    folder = tmp_path / name
    shutil.copytree(PACKAGES / 'code-process/instance', folder)
    manifest_file = folder / 'instance.yaml'
    manifest = yaml.safe_load(manifest_file.read_text(encoding='utf-8'))
    occurrences = {**manifest['occurrences'], **development['occurrences']}
    write(manifest_file, {**manifest, **development, 'occurrences': occurrences})
    assert fk('register', folder)['id'] == name
    return name


def test_reading_app_is_independent_of_development(fk, tmp_path):
    reading = RSVP['library']
    name = reading['id']
    folder = tmp_path / name
    shutil.copytree(EXAMPLE / name, folder)
    package = tmp_path / 'reader-source'
    shutil.copytree(EXAMPLE / 'extension', package)
    assert fk('install', package)['id'] == reading['extension']
    relative, = RSVP['application_files']
    source = (package / relative).read_bytes()
    (package / relative).write_bytes(b'raise RuntimeError("unapproved change")')
    fk('install', package, error='immutable_package_conflict')
    rendered = fk('instructions', f"pkg:{reading['extension']}", relative)['text']
    assert rendered.encode() == source
    script = tmp_path / 'read.py'
    script.write_bytes(source)
    assert fk('register', folder)['id'] == name
    assert not fk('processes', name)['processes']
    opened = fk('session', 'open', name, '--context')
    assert 'Открывайте только выбранную читателем локальную книгу.' in opened['text']
    assert 'read-book' in opened['text']
    assert 'Граница поставки' not in opened['text']
    fk('skill', 'instructions', name, 'discuss', error='unknown_skill')
    rule = fk('skill', 'instructions', name, 'read-book', '--session', opened['session'])['text']
    assert 'Первое слово имеет номер 0' in rule

    book = folder / 'sample.txt'
    original = book.read_bytes()
    run = subprocess.run([sys.executable, str(script), str(book), '--start', '2', '--delay', '0'],
                         check=True, capture_output=True, encoding='utf-8')
    assert run.stdout.splitlines() == ['рекой.', 'Лодка', 'ждёт.']
    assert book.read_bytes() == original


def test_rsvp_can_resume_one_of_two_topics_from_the_public_overview(fk, rsvp_dev, tmp_path):
    name = rsvp_dev
    work = RSVP['work']
    for key in ('active', 'deferred'):
        topic = work[key]
        job = fk('work', 'create', name, '--id', topic['id'], '--title', topic['title'],
                 '--situation', topic['current_state'])
        started = fk('work', 'start', name, job['id'], '--revision', job['revision'])
    chosen = started['id']
    note = 'Нужны размеры экрана для пробы.'
    pause = fk('work', 'defer', name, chosen, '--revision', started['revision'], '--note', note)
    plan_input = write(tmp_path / 'display.yaml', work['item'])
    fk('roadmap', 'add', name, 'talk', '--revision', 1, '--input-file', plan_input)
    entry = fk('session', 'open', name, '--context')
    assert note in entry['text'] and work['item']['title'] in entry['text']
    view = fk('work', 'overview', name, '--session', entry['session'])
    assert [row['id'] for row in view['current']] == [work['active']['id']]
    assert [row['id'] for row in view['deferred']] == [chosen]
    plan = next(row for row in view['plans'] if row['id'] == 'talk')
    assert plan['items'][0]['work'] == chosen and plan['next'] is None
    fk('work', 'start', name, chosen, '--revision', started['revision'], error='stale_revision')
    live = fk('work', 'start', name, chosen, '--revision', pause['revision'], '--note', 'Проверяем размеры.')
    fk('close', chosen, '--project', name, '--revision', live['revision'], '--note', 'Размеры проверены.')
    linked = fk('roadmap', 'show', name, 'talk', '--item', work['item']['id'])
    assert linked['value']['status'] == 'done' and linked['revision'] == plan['revision']
    assert not fk('work', 'overview', name)['deferred']


def test_rsvp_architecture_occurrence_has_its_own_children_and_views(fk, rsvp_dev):
    name = rsvp_dev
    local = RSVP['development']['occurrences'][ARCHITECT]
    limits, example = (local['instructions'][part]['text'] for part in local['instructions']['assembly'])
    use = local['use']['prototype']
    caller_brief = use['views']['brief']['text']

    routes = children(fk, name, 'discuss')
    assert ARCHITECT in routes and 'discuss.prototype' not in routes
    assert 'discuss.investigate' not in routes  # experiments is not the package's optional research alias.
    assert children(fk, name, ARCHITECT)[-1:] == [PROTOTYPE]
    assert PROTOTYPE not in children(fk, 'cards', ARCHITECT)
    for absent in RSVP['absent']:
        fk('skill', 'instructions', name, absent, error='unknown_skill_occurrence')
    fk('skill', 'instructions', 'cards', PROTOTYPE, error='unknown_skill_occurrence')

    full = fk('skill', 'instructions', name, ARCHITECT)['text']
    assert full.count(limits) == full.count(example) == 1
    assert full.count(f'`{PROTOTYPE}`') == 1
    discussion = fk('skill', 'instructions', name, 'discuss')['text']
    assert f'`{ARCHITECT}`' in discussion and 'discuss.investigate' not in discussion
    assert full.index(limits) < full.index(example)
    for instance, path, view in [(name, ARCHITECT, 'brief'), (name, 'architecture', 'instructions'),
                                 (name, 'discuss', 'instructions'), ('cards', ARCHITECT, 'instructions')]:
        text = fk('skill', view, instance, path)['text']
        assert limits not in text and example not in text and PROTOTYPE not in text

    brief = fk('skill', 'brief', name, PROTOTYPE)['text']
    assert caller_brief in brief
    for field in CASE['research']['steps']['prototype']:
        assert f'`{field}`' in brief
    contract = fk('skill', 'view', name, PROTOTYPE, 'contract')['text']
    assert contract.strip() and caller_brief not in contract
    assert limits not in contract and example not in contract
    standalone = fk('skill', 'instructions', 'lab', 'prototype')['text']
    assert use['shared']['text'] not in standalone and caller_brief not in standalone


def test_rsvp_prototype_assignment_keeps_project_and_laboratory_context_separate(fk, rsvp_dev, tmp_path):
    name = rsvp_dev
    local = RSVP['development']['occurrences'][ARCHITECT]
    architecture_only = [local['instructions'][part]['text'] for part in local['instructions']['assembly']]
    shared = local['use']['prototype']['shared']['text']
    project_rule = 'Исходный проект проверяет только единицу позиции паузы.'
    lab_rule = 'Лаборатория работает только в отдельной временной папке.'
    for relative, marker in [(f'{name}/project.md', project_rule), ('lab/method.md', lab_rule)]:
        with (tmp_path / relative).open('a', encoding='utf-8') as file:
            file.write(f'\n{marker}\n')

    values = {
        'hypothesis': 'Позиция после паузы — индекс слова, а не строки.',
        'scope': 'Только разрешённая одноразовая копия синтетического текста.',
        'inputs': 'Остановка после первого слова и продолжение чтения.',
        'snapshot': 'Первая строка: «раз два». Вторая строка: «три».',
        'criterion': 'Следующее выведенное слово — «два», а не «три».',
    }
    assert values.keys() == CASE['research']['steps']['prototype'].keys()
    architect = fk('session', 'open', name, '--skill', ARCHITECT)
    assert project_rule in architect['text'] and lab_rule not in architect['text']
    assert all(rule in architect['text'] for rule in architecture_only)
    title = 'Сравнить позиции на границе строки'
    result = 'Вернуть выведенное слово для каждого способа продолжения.'
    return_to = 'Передать наблюдения архитектору, не делать выводов о читателях.'
    work = assignment(fk, tmp_path, name, architect['session'], PROTOTYPE, title,
                      {key: {'text': value} for key, value in values.items()}, result, return_to)
    opened = fk('session', 'open', name, '--parent', architect['session'])
    worker = opened['session']
    instructions = fk('work', 'instructions', name, work['id'], '--session', worker)
    selection = instructions['selection']
    assert (selection['project'], selection['owner'], selection['occurrence'], selection['package']) == (
        name, 'lab', PROTOTYPE, f"research@{CASE['versions']['research']}")
    text = instructions['text']
    assert project_rule in opened['text'] or project_rule in text
    assert text.count(lab_rule) == text.count(shared) == 1
    assert all(value in text for value in (title, *values.values(), result, return_to))
    assert all(rule not in opened['text'] and rule not in text for rule in architecture_only)
    full = fk('skill', 'instructions', name, PROTOTYPE, '--session', worker)['text']
    assert all(full.count(rule) == 1 for rule in (project_rule, lab_rule, shared))
    fk('skill', 'instructions', 'cards', ARCHITECT, '--session', worker, error='session_scope')
    lab = fk('skill', 'instructions', 'lab', 'prototype')['text']
    assert lab_rule in lab and shared not in lab and project_rule not in lab

    started = fk('work', 'start', name, work['id'], '--session', worker)
    outcome = 'В модели продолжение по индексу слова даёт «два».'
    done = fk('close', work['id'], '--project', name, '--revision', started['revision'], '--note', outcome,
              '--session', worker)
    observed = fk('work', 'show', name, work['id'], '--session', architect['session'])
    assert observed['status'] == done['status'] == 'done'
    assert observed['outcome'] == done['outcome'] == outcome


@pytest.mark.parametrize('path,required', CASE['coordination']['expected'].items(),
                         ids=list(CASE['coordination']['expected']))
def test_implement_assignment_requires_role_inputs_and_can_be_read_again(fk, tmp_path, path, required):
    package = install(fk, 'code-process')
    project(fk, tmp_path, 'cards')
    spec = CASE['coordination']
    if path == 'implement':
        assert set(children(fk, 'cards', path)) == set(spec['expected']) - {path}
        project(fk, tmp_path, 'manual')
        fk('processes', 'manual', 'deliver', error='unknown_process')

    parent = fk('session', 'open', 'cards')['session']
    basis = 'Черновик можно сохранить без ISBN, но публикация отклоняется.'
    note = save(fk, tmp_path, 'cards', CASE['knowledge']['path'], f'# Правило ISBN\n\n{basis}',
                CASE['knowledge']['metadata'], session=parent)
    values = {
        'basis': {'material': {'instance': 'cards', 'ref': ref(note)}},
        'scope': {'text': spec['scope']},
        'authority': {'text': spec['authority']},
        'checkout': {'text': 'Выделенная рабочая копия cards; исходная редакция checkout-1.'},
        'task': {'text': 'Срез: отклонить публикацию карточки без ISBN.'},
        'plan': {'text': 'Сначала проверить сохранение, затем отдельно проверить публикацию.'},
        'candidate': {'text': 'Снимок candidate-1: публикация ошибочно принимает карточку без ISBN.'},
    }
    brief = fk('skill', 'brief', 'cards', path, '--session', parent)['text']
    assert all(f'`{field}`' in brief for field in required)
    result = spec['evaluator'] if path == 'implement.review' else 'Вернуть результат текущей роли поставки.'
    work = assignment(fk, tmp_path, 'cards', parent, path, spec['request'],
                      {field: values[field] for field in required}, result, 'Вернуть инициатору назначения.')
    worker = fk('session', 'open', 'cards', '--parent', parent)['session']
    instructions = ('work', 'instructions', 'cards', work['id'], '--session', worker)
    first = fk(*instructions)
    again = fk(*instructions)
    assert first['text'] == again['text']
    assert first['revision'] == again['revision'] == work['revision']
    assert first['selection'] == again['selection']
    assert first['selection']['occurrence'] == path and first['selection']['package'] == package
    assert basis in first['text'] and ref(note) in first['text']
    assert spec['request'] in first['text'] and result in first['text']
    for field, value in values.items():
        if 'text' in value:
            assert (value['text'] in first['text']) == (field in required)


def test_implement_launch_inputs_are_local_to_the_coordinator_and_assignment(fk, tmp_path):
    install(fk, 'code-process')
    manifest = project(fk, tmp_path, 'cards')
    project(fk, tmp_path, 'manual')
    assert manifest['occurrences']['implement']['instructions'] == {'file': 'instance:/implement.md'}
    assert fk('processes', 'cards', 'deliver')['description']['review_required'] is True
    spec = CASE['coordination']
    defaults = spec['launch']['defaults']
    once = spec['launch']['once']
    (tmp_path / 'cards/implement.md').write_text(defaults, encoding='utf-8')

    parent = fk('session', 'open', 'cards')['session']
    key = ('--session', parent)
    note = save(fk, tmp_path, 'cards', CASE['knowledge']['path'], CASE['knowledge']['text'],
                CASE['knowledge']['metadata'], session=parent)
    inputs = {
        'basis': {'material': {'instance': 'cards', 'ref': ref(note)}},
        'scope': {'text': spec['scope']},
        'authority': {'text': spec['authority']},
    }
    create = ('work', 'create', 'cards', '--input-file', tmp_path / 'launch.yaml')
    job = {'title': spec['request'], 'current_state': 'Проверяем входы запуска.', 'assignment': {
        'skill': 'implement', 'inputs': {**inputs, 'run': once}, 'result': 'Подготовить кандидата.',
        'return': 'Вернуть инициатору назначения.'}}
    write(tmp_path / 'launch.yaml', job)
    work = fk(*create, *key)
    coordinator = fk('session', 'open', 'cards', '--parent', parent)['session']
    coordinator_key = ('--session', coordinator)
    full = fk('skill', 'instructions', 'cards', 'implement', *coordinator_key)['text']
    handoff = fk('work', 'instructions', 'cards', work['id'], *coordinator_key)['text']
    assert full.count(defaults.strip()) == handoff.count(defaults.strip()) == 1
    run_heading = '### run\n\n```yaml\n'
    _, heading, body = handoff.partition(run_heading)
    assert heading
    delivered = yaml.safe_load(body.split('\n```', 1)[0])
    assert delivered == once['data'] and delivered['independent_review'] is False

    job['assignment']['inputs'] = inputs
    write(tmp_path / 'launch.yaml', job)
    next_work = fk(*create, *coordinator_key)
    next_handoff = fk('work', 'instructions', 'cards', next_work['id'], *coordinator_key)['text']
    assert defaults.strip() in next_handoff and run_heading not in next_handoff

    job['assignment'].update(skill='implement.prepare', inputs={
        **inputs, 'checkout': {'text': 'Выделенная тестовая копия cards.'}})
    write(tmp_path / 'launch.yaml', job)
    child = fk(*create, '--parent', work['id'], *coordinator_key)
    worker = fk('session', 'open', 'cards', '--parent', coordinator)['session']
    child_handoff = fk('work', 'instructions', 'cards', child['id'], '--session', worker)['text']
    for text in (child_handoff, fk('skill', 'instructions', 'cards', 'implement.prepare', *key)['text'],
                 fk('skill', 'brief', 'cards', 'implement', *coordinator_key)['text'],
                 fk('skill', 'instructions', 'manual', 'implement')['text']):
        assert all(line not in text for line in defaults.splitlines())
        assert run_heading not in text
