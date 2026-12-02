"""Public work commands with projects that declare no workflows."""
from pathlib import Path
import shutil

import pytest

from flowkit.runtime import journal
from flowkit.runtime.cli import execute, main
from flowkit.runtime.database import Database
from flowkit.runtime.yamlio import dump, load


FIXTURE = Path(__file__).parent / 'fixtures' / 'v3'


def add_required_input_packages(fixtures):
    for package, project in (('mock-alpha', 'alpha'), ('mock-beta', 'beta-local')):
        manifest_path = fixtures / package / 'extension.yaml'
        manifest = load(manifest_path.read_bytes())
        manifest['version'] = '0.3.1'
        if package == 'mock-alpha':
            manifest['dependencies'] = ['core@0.3.0', 'mock-beta@0.3.1']
        manifest_path.write_text(dump(manifest), encoding='utf-8')
        config = fixtures / 'instances' / project / 'instance.yaml'
        config.write_text(config.read_text(encoding='utf-8').replace(f'{package}@0.3.0', f'{package}@0.3.1'),
                          encoding='utf-8')

    alpha_process = fixtures / 'mock-alpha' / 'process.yaml'
    alpha = load(alpha_process.read_bytes())
    alpha['skills']['create-marker']['use']['check']['required_inputs'] = ['path']
    alpha_process.write_text(dump(alpha), encoding='utf-8')
    beta_process = fixtures / 'mock-beta' / 'process.yaml'
    beta = load(beta_process.read_bytes())
    beta['skills']['verify-marker']['required_inputs'] = ['expected']
    beta_process.write_text(dump(beta), encoding='utf-8')


class Workspace:
    def __init__(self, base, monkeypatch, *, declared_inputs=False):
        self.root = base / 'workspace'
        self.fixtures = base / 'fixture'
        shutil.copytree(FIXTURE, self.fixtures)
        if declared_inputs:
            add_required_input_packages(self.fixtures)
        monkeypatch.chdir(base)
        assert self.result('init', self.root)['core'] == 'core@0.3.2'
        for name in ('mock-beta', 'mock-alpha'):
            self.result('install', self.fixtures / name)
        self.register('beta-local')

    def run(self, *args, format='yaml'):
        return execute('flowkit', ('--workspace', str(self.root), *map(str, args)), format=format)

    def result(self, *args):
        execution = self.run(*args)
        assert execution.exit_code == 0, execution.envelope
        return execution.envelope['result']

    def rejects(self, code, *args):
        execution = self.run(*args)
        assert execution.exit_code == 1, execution.envelope
        assert execution.envelope['error']['code'] == code, execution.envelope
        return execution.envelope['error']

    def register(self, project):
        assert self.result('register', self.fixtures / 'instances' / project)['id'] == project

    def reregister(self, project, config):
        manifest = self.fixtures / 'instances' / project / 'instance.yaml'
        old_digest = next(record['config_digest'] for record in self.result('instances')['instances']
                          if record['id'] == project)
        manifest.write_text(dump(config), encoding='utf-8')
        self.result('register', manifest, '--expected-config', old_digest)


@pytest.fixture
def assignment_workspace(tmp_path, monkeypatch):
    workspace = Workspace(tmp_path, monkeypatch)
    workspace.register('alpha')
    return workspace


def publish_observations(workspace, markdown, prior=None):
    note_type = 'core.note@0.3.0'
    project = workspace.fixtures / 'instances' / 'beta-local'
    if prior is None:
        manifest = load((project / 'instance.yaml').read_bytes())
        manifest['resources'].update(
            material_map='map.yaml',
            roles={'evidence': {'directory': 'evidence', 'types': {note_type: {}}}},
        )
        (project / 'map.yaml').write_text('format_version: 1\nrevision: 1\nfiles: []\n', encoding='utf-8')
        workspace.reregister('beta-local', manifest)
    context = workspace.result('placement', 'context', 'beta-local', '--role', 'evidence', '--type', note_type)
    metadata = {'type': note_type, 'relations': []}
    if prior is not None:
        metadata.update(id=prior['id'], based_on=prior['version'])
    draft = workspace.fixtures / 'observations.md'
    draft.write_text(f'---\n{dump(metadata)}---\n\n{markdown}', encoding='utf-8')
    return workspace.result('place', 'beta-local', draft, '--to', 'evidence/observations.md',
                            '--role', 'evidence', '--type', note_type, '--map-revision', context['map_revision'])


def test_fresh_worker_gets_the_saved_assignment_and_exact_input_in_two_calls(assignment_workspace, tmp_path, capsys):
    workspace = assignment_workspace
    sample = workspace.fixtures / 'requests' / 'blue-assignment.yaml'
    work = load(sample.read_bytes())
    inline = work['assignment']['inputs']
    inline['comparison']['data']['alternatives'] = [False, 'OFF', None]

    original = '# Original observations\n\n' + '\n\n'.join(
        f'Observation {index}. Compare UTF-8 bytes with the original fixture.' for index in range(1, 41)
    ) + '\n\n```text\nBLUE\n```\n\nLast line of the original observations.\n'
    note = publish_observations(workspace, original)
    exact = f"{note['id']}@{note['version']}"
    work['assignment']['required_inputs'].append('observations')
    inline['observations'] = {'material': {'instance': 'beta-local', 'ref': exact}}
    sample.write_text(dump(work), encoding='utf-8')

    parent = workspace.result('session', 'open', 'alpha', '--skill', 'create-marker')
    parent_session = ('--session', parent['session'])
    brief = workspace.result('skill', 'brief', 'alpha', 'create-marker.check', *parent_session)
    assert 'признак точного совпадения' in brief['text']
    root = workspace.result('work', 'create', 'alpha', '--title', 'Записать метку', '--situation',
                            'Метка записана.', *parent_session)
    created = workspace.run('work', 'create', 'alpha', '--parent', root['id'], '--id', 'check-blue',
                            '--input-file', sample, *parent_session)
    assert created.exit_code == 0, created.envelope
    revision = created.envelope['result']['revision']
    workspace.result('work', 'update', 'alpha', 'check-blue', '--revision', revision, '--situation',
                     'Проверка может начаться.', *parent_session)
    newer = publish_observations(workspace, '# Replacement observations\n\nWrong generation.\n', prior=note)
    assert newer['version'] == 2 and newer['id'] == note['id']

    alpha = workspace.fixtures / 'instances' / 'alpha' / 'instance.yaml'
    config = load(alpha.read_bytes())
    baseline = config['context']['views']['baseline']
    original_style = baseline['text']

    cli = ('--workspace', str(workspace.root))
    assert main((*cli, '--format', 'yaml', 'session', 'open', 'alpha', '--parent', parent['session'],
                 '--parent-call', created._call_id)) == 0
    worker = load(capsys.readouterr().out)['result']
    assert worker['session'] != parent['session']
    assert original_style in worker['text']
    assert 'сравни фактический текст с ожидаемым побайтно' not in worker['text']
    assert worker.get('selection') is None

    instructions = ('work', 'instructions', 'alpha', 'check-blue')
    worker_session = ('--session', worker['session'])
    assert main((*cli, *instructions, *worker_session)) == 0
    text = capsys.readouterr().out
    assert original_style not in text
    assert original_style in workspace.result(*instructions)['text']
    for content in (
        work['title'], work['description'],
        'сравни фактический текст с ожидаемым побайтно', 'признак точного совпадения', 'blue.txt',
        'trailing_newline: false', '- false', '- null', exact, original,
        work['assignment']['result'], work['assignment']['return'],
    ):
        assert content in text
    assert 'Wrong generation.' not in text
    assert '### Порядок сборки' not in text
    repeated = workspace.result(*instructions, *worker_session)
    assert repeated['text'].strip() == text.strip()
    assert repeated['selection']['owner'] == 'beta-local'

    baseline['text'] = 'CURRENT SOURCE PROJECT CONVENTIONS'
    workspace.reregister('alpha', config)
    assert main((*cli, *instructions, *worker_session)) == 0
    changed = capsys.readouterr().out
    assert baseline['text'] in changed
    assert original_style not in changed

    report_file = tmp_path / 'assignment-report.md'
    workspace.result('diagnostic', 'report', worker['session'], '--output', report_file)
    report = report_file.read_text(encoding='utf-8')
    for source in ('work/tree.yaml', 'skills/verify-marker/SKILL.md', 'observations.md', exact, note['digest']):
        assert source in report
    assert 'Last line of the original observations.' in report
    assert 'Дословный stdout' in report


def test_work_create_rejects_missing_inputs_declared_by_package(tmp_path, monkeypatch):
    workspace = Workspace(tmp_path, monkeypatch, declared_inputs=True)
    workspace.register('alpha')
    for mode in ('brief', 'describe'):
        brief = workspace.result('skill', mode, 'alpha', 'create-marker.check')['text']
        assert 'Обязательные входы — `expected`, `path`' in brief
    sample = workspace.fixtures / 'requests' / 'blue-assignment.yaml'
    work = load(sample.read_bytes())
    assignment = work['assignment']
    del assignment['required_inputs']
    create = ('work', 'create', 'alpha', '--id', 'check-blue', '--input-file', sample)
    for field in ('path', 'expected'):
        value = assignment['inputs'].pop(field)
        sample.write_text(dump(work), encoding='utf-8')
        error = workspace.rejects('assignment_input_missing', *create)
        assert error['missing'] == [field]
        assignment['inputs'][field] = value
    assert workspace.result('work', 'list', 'alpha')['works'] == []


def test_worker_rejects_unavailable_exact_material(assignment_workspace, tmp_path, monkeypatch):
    workspace = assignment_workspace
    sample = workspace.fixtures / 'requests' / 'blue-assignment.yaml'
    work = load(sample.read_bytes())
    assignment = work['assignment']
    create = ('work', 'create', 'alpha', '--id', 'check-blue', '--input-file', sample)
    note = publish_observations(workspace, '# Existing material\n\nContents.\n')
    exact = f"{note['id']}@{note['version']}"
    assignment['inputs']['observations'] = {
        'material': {'instance': 'beta-local', 'ref': f"{note['id']}@99"},
    }
    sample.write_text(dump(work), encoding='utf-8')
    error = workspace.rejects('material_missing', *create)
    assert error['id'] == note['id'] and error['version'] == 99
    assignment['inputs']['observations'] = {'material': {'instance': 'beta-local', 'ref': exact}}
    sample.write_text(dump(work), encoding='utf-8')
    workspace.result(*create)
    workspace.rejects('invalid_arguments', 'work', 'instructions', 'alpha', 'check-blue', '--pointer', '/task')

    # A checkout can carry its work tree before its exact materials have been restored.
    root = tmp_path / 'checkout'
    root.mkdir()
    checkout = Workspace(root, monkeypatch)
    shutil.copyfile(workspace.fixtures / 'instances' / 'alpha' / 'work' / 'tree.yaml',
                    checkout.fixtures / 'instances' / 'alpha' / 'work' / 'tree.yaml')
    checkout.register('alpha')
    rejected = checkout.run('work', 'instructions', 'alpha', 'check-blue', format='markdown')
    assert rejected.exit_code == 1 and not rejected.stdout
    assert rejected.envelope['error']['code'] == 'material_missing', rejected.envelope
    assert exact in rejected.stderr

    alternative = workspace.fixtures / 'instances' / 'beta-other'
    shutil.copytree(FIXTURE / 'instances' / 'beta-local', alternative)
    alternative_manifest = alternative / 'instance.yaml'
    config = load(alternative_manifest.read_bytes())
    config['id'] = 'beta-other'
    alternative_manifest.write_text(dump(config), encoding='utf-8')
    workspace.register('beta-other')
    alpha = workspace.fixtures / 'instances' / 'alpha' / 'instance.yaml'
    config = load(alpha.read_bytes())
    config['connections']['verifier'] = 'beta-other'
    workspace.reregister('alpha', config)
    workspace.rejects('selection_changed', 'work', 'instructions', 'alpha', 'check-blue')


def test_skill_and_work_tree_without_workflows(tmp_path, monkeypatch):
    workspace = Workspace(tmp_path, monkeypatch)
    workspace.register('alpha')
    opened = workspace.result('session', 'open', 'alpha', '--context')
    session = ('--session', opened['session'])

    skill = workspace.result('skill', 'instructions', 'alpha', 'create-marker.check', *session)
    assert 'сравни фактический текст с ожидаемым побайтно' in skill['text']
    assert 'В проекте alpha создают файлы' in skill['text']

    assignment = workspace.fixtures / 'requests' / 'blue.yaml'
    parent = workspace.result('work', 'create', '--input-file', assignment, *session)
    parent_id = parent['id']
    update = workspace.run('work', 'update', parent_id, '--revision', parent['revision'],
                           '--title', 'Записать и сверить метку',
                           '--question', 'Совпала ли метка?',
                           '--questions', '["Сверены байты?", "Файл существует?"]',
                           '--situation', 'Запись готова к проверке.', *session, format='markdown')
    assert update.exit_code == 0, update.envelope
    assert update.envelope['mutation'] == {'status': 'saved'}
    updated = update.envelope['result']
    assert update.stdout.startswith('Изменения сохранены в `alpha`.\n')
    assert all(value in update.stdout for value in (f'`{parent_id}`', 'revision 2', updated['status_label']))
    assert updated['main_question'] == 'Совпала ли метка?'
    assert updated['questions'] == ['Сверены байты?', 'Файл существует?']
    stale = workspace.run('work', 'update', 'alpha', parent_id, '--revision', parent['revision'],
                          '--title', 'Устаревшая правка', format='markdown')
    assert stale.exit_code == 1
    assert stale.envelope['error']['code'] == 'stale_revision'
    assert 'mutation' not in stale.envelope and not stale.stdout
    started = workspace.result('work', 'start', 'alpha', parent_id, '--note', 'Проверяем результат.')
    assert started['current_state'] == 'Проверяем результат.'

    done = workspace.result('work', 'create', 'alpha', '--parent', parent_id, '--title',
                            'Сверить байты', '--situation', 'Сверка ожидается.')
    assert workspace.result('work', 'show', 'alpha', done['path'])['id'] == done['id']
    assert '/' in done['path'] and done['path'] != done['id']
    workspace.rejects('work_assignment_missing', 'work', 'instructions', 'alpha', done['path'])
    cancelled = workspace.result('work', 'create', '--project', 'alpha', '--parent', parent_id,
                                 '--title', 'Повторить сверку', '--situation', 'Ждём решения.')
    done_id, cancelled_id = done['id'], cancelled['id']
    workspace.rejects('active_work_children', 'close', parent_id, '--project', 'alpha',
                      '--note', 'Метка записана.')
    workspace.result('work', 'start', done_id, *session)
    assert workspace.result('close', done_id, '--note', 'Байты совпали.', *session)['status'] == 'done'
    assert workspace.result('cancel', cancelled_id, '--project', 'alpha', '--note',
                            'Первой сверки достаточно.')['status'] == 'cancelled'
    shown = workspace.result('work', 'show', 'alpha', parent_id)
    assert shown['title'] == 'Записать и сверить метку'
    visible = workspace.result('work', 'list', 'alpha')['works']
    assert [work['id'] for work in visible] == [parent_id]
    assert {work['id']: work['status'] for work in visible[0]['children']} == {
        done_id: 'done', cancelled_id: 'cancelled',
    }
    context = workspace.result('context', 'alpha')
    assert all(f'`{key}`' in context['text'] for key in (parent_id, done_id, cancelled_id))
    assert done['current_state'] in context['text']
    assert cancelled['current_state'] in context['text']

    closed = workspace.run('close', parent_id, '--project', 'alpha', '--note', 'Метка записана и сверена.',
                           format='markdown')
    assert closed.exit_code == 0, closed.envelope
    assert closed.stdout.startswith('Изменения сохранены в `alpha`.\n')
    assert all(value in closed.stdout for value in (
        f'`{parent_id}`', closed.envelope['result']['status_label'], 'revision 4', 'Метка записана и сверена.',
    ))
    assert workspace.result('work', 'list', 'alpha')['works'] == []
    assert workspace.result('work', 'list', 'alpha', '--all')['works'][0]['status'] == 'done'
    history = workspace.result('work', 'history', 'alpha', parent_id)['revisions']
    assert [record['title'] for record in history][:2] == [parent['title'], updated['title']]
    assert history[2]['note'] == 'Проверяем результат.'
    assert history[-1]['status'] == 'done'
    assert 'Совпала ли метка?' in workspace.run('work', 'history', 'alpha', parent_id, format='markdown').stdout
    report_file = tmp_path / 'report.md'
    workspace.result('diagnostic', 'report', opened['session'], '--output', report_file)
    report = report_file.read_text()
    assert '**works/tree**' in report
    assert 'Записать и сверить метку' in report


def test_short_close_resolves_project_and_replays(tmp_path, monkeypatch):
    workspace = Workspace(tmp_path, monkeypatch)
    item = workspace.result('work', 'create', '--id', 'w17', '--title', 'Check the marker', '--situation', 'Ready.')
    work_id = item['id']
    workspace.result('work', 'start', work_id)
    arguments = ('close', work_id, '--note', 'Checked.', '--request-id', 'exact-close')
    original = workspace.run(*arguments)
    assert original.exit_code == 0, original.envelope
    assert load(original.stdout)['mutation'] == {'status': 'saved'}
    assert original.envelope['result']['status'] == 'done'
    updated = workspace.result('work', 'update', work_id, '--revision', original.envelope['result']['revision'],
                               '--situation', 'Checked and included in the report.')
    session = workspace.result('session', 'open', 'beta-local')['session']
    replayed = workspace.run(*arguments, '--session', session, format='markdown')
    assert replayed.exit_code == 0, replayed.envelope
    assert replayed.envelope['result'] == original.envelope['result']
    assert replayed.envelope['mutation'] == {'status': 'replayed', 'original_call': original.envelope['call_id']}
    assert replayed.stdout.startswith('Повтор запроса. Возвращён результат исходного вызова.\n')
    assert f"revision {original.envelope['result']['revision']}" in replayed.stdout
    assert f"revision {updated['revision']}" not in replayed.stdout
    database = Database(workspace.root)
    try:
        _, calls = journal.history(database, session)
        replay = next(call for call in calls if call['id'] == replayed.envelope['call_id'])
        assert replay['prepared']['arguments']['target'] == 'beta-local'
        assert replay['event']['replay_of'] == original.envelope['call_id']
    finally:
        database.close()

    workspace.register('alpha')
    workspace.rejects('ambiguous_instance', 'work', 'show', work_id)
    assert workspace.result('work', 'show', work_id, '--project', 'beta-local')['status'] == 'done'
    unchanged = workspace.run('work', 'migrate', 'beta-local', format='markdown')
    assert unchanged.exit_code == 0, unchanged.envelope
    assert unchanged.envelope['mutation'] == {'status': 'unchanged'}
    assert unchanged.stdout.startswith('Уже в требуемом состоянии.\n')
    monkeypatch.chdir(workspace.fixtures / 'instances' / 'beta-local')
    assert workspace.result('work', 'show', work_id)['status'] == 'done'
