"""Public work commands with projects that declare no workflows."""
from pathlib import Path
import shutil

from flowkit.runtime import journal
from flowkit.runtime.cli import execute
from flowkit.runtime.database import Database
from flowkit.runtime.yamlio import load


FIXTURE = Path(__file__).parent / 'fixtures' / 'v3'


class Workspace:
    def __init__(self, base, monkeypatch):
        self.root = base / 'workspace'
        self.fixtures = base / 'fixture'
        shutil.copytree(FIXTURE, self.fixtures)
        monkeypatch.chdir(base)
        assert self.result('init', self.root)['core'] == 'core@0.3.1'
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

    def register(self, project):
        assert self.result('register', self.fixtures / 'instances' / project)['id'] == project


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
