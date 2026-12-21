import hashlib
from pathlib import Path
import re
from urllib.parse import unquote

import pytest

from flowkit.runtime import cli, journal, state
from flowkit.runtime.database import Database
from flowkit.runtime.errors import FlowError
from flowkit.runtime.yamlio import dump, load


def call(workspace, *arguments, response_format='yaml', **kwargs):
    return cli.execute('flowkit', ['--workspace', str(workspace), *arguments], response_format, **kwargs)


def success(answer):
    assert answer.exit_code == 0, (answer.stdout, answer.stderr)
    return answer.envelope['result']


def error(answer, code):
    assert answer.exit_code == 1
    assert answer.envelope['error']['code'] == code, (answer.stdout, answer.stderr)
    return answer.envelope['error']


def write(root, name, data):
    location = root / name
    location.parent.mkdir(parents=True, exist_ok=True)
    location.write_bytes(data if isinstance(data, bytes) else data.encode() if isinstance(data, str) else dump(data).encode())
    return location


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    core = tmp_path / 'core'
    write(core, 'extension.yaml', {'id': 'core', 'version': '0.2.0', 'ontology': 'ontology.yaml',
                                   'process': 'process.yaml'})
    write(core, 'process.yaml', {'skills': {'flowkit': {'source': 'FlowKit.md', 'views': {
        'header': {'file': 'skill:/source#/frontmatter/name'},
        'brief': {'text': 'Read project instructions and record calls.'},
        'full': {'file': 'skill:/source#/body'},
    }}}})
    write(core, 'FlowKit.md', '---\nname: flowkit\ndescription: Read and record work\n---\nOpen the project session.\n')
    write(core, 'ontology.yaml', {'types': {'core.note@0.2.0': {
        'description': 'A note', 'format': 'markdown-frontmatter', 'instructions': {'text': 'Write an exact result.'},
        'schema': {'type': 'object', 'required': ['id', 'version', 'type', 'relations'], 'properties': {
            'id': {'type': 'string', 'format': 'uuid'}, 'version': {'type': 'integer', 'minimum': 1},
            'type': {'const': 'core.note@0.2.0'}, 'relations': {'type': 'array'},
        }},
    }}})
    location = tmp_path / 'workspace'
    success(call(location, 'init', str(location), core_directory=core))
    package = tmp_path / 'package'
    write(package, 'extension.yaml', {
        'id': 'fixture', 'version': '1.0.0', 'dependencies': ['core@0.2.0'],
        'process': 'process.yaml',
        'context': {'views': {'entry': {
            'assembly': ['rules', 'guide'],
            'rules': {'include': 'space:/ancestors'},
            'guide': {'file': 'instance:/guide.md'},
        }}},
    })
    write(package, 'process.yaml', {
        'workflows': {'record': 'record.yaml'},
        'skills': {'record': {'source': 'Record.md', 'views': {
            'header': {'file': 'skill:/source#/frontmatter/name'},
            'brief': {'text': 'Write one note.'},
            'full': {'assembly': ['base', 'task'],
                     'base': {'file': 'instance:/guide.md'},
                     'task': {'file': 'skill:/source#/body'}},
        }}},
    })
    write(package, 'Record.md', b'---\r\nname: Record\r\ndescription: Save evidence\r\n---\r\nKeep this exact body.\r\n')
    write(package, 'record.yaml', {
        'id': 'record', 'initial': 'ready', 'binding': {'status': 'status'},
        'transitions': {
            'begin': {'operation': 'work.begin', 'from': 'ready', 'to': 'running'},
            'finish': {'operation': 'work.finish', 'from': 'running', 'to': 'done',
                       'argument_schema': {'type': 'object', 'required': ['result'],
                                           'properties': {'result': {'type': 'object', 'required': ['report']}}},
                       'requires': ['argument.result.message == state.work.input.message'],
                       'effects': {'work.result': 'argument.result', 'plan_item.status': 'done',
                                   'plan_item.result': 'argument.result', 'revision': 'increment'}},
        },
    })
    success(call(location, 'install', str(package)))
    project = tmp_path / 'project'
    write(project, 'instance.yaml', {
        'id': 'example', 'extension': 'fixture@1.0.0',
        'resources': {
            'states': {
                'checkpoint': {'type': 'capture-checkpoint', 'path': 'state/checkpoint.yaml'},
                'record': {'type': 'notes', 'workflows': ['record'], 'path': 'state/record.yaml', 'roadmap': 'notes'},
            },
            'roadmaps': {'notes': {'path': 'plan.yaml'}},
            'material_map': 'map.yaml',
            'roles': {'notes': {'directory': 'notes', 'types': {'core.note@0.2.0': {}}}},
        },
        'context': {'views': {'entry': {'include': 'pkg:fixture@1.0.0/extension.yaml#/context/views/entry'}}},
    })
    write(project, 'state/checkpoint.yaml', b'revision: 1\r\ncursor: collect\r\n')
    write(project, 'state/record.yaml', {'revision': 1, 'work': None})
    write(project, 'plan.yaml', {'revision': 1, 'order': ['capture'], 'items': {
        'capture': {'status': 'planned', 'kind': 'work', 'process': 'record', 'depends_on': []},
    }})
    write(project, 'map.yaml', {'format_version': 1, 'revision': 1, 'files': []})
    write(project, 'guide.md', b'  Live instruction with exact CRLF.\r\n')
    success(call(location, 'register', str(project)))
    monkeypatch.chdir(tmp_path)
    return location, project, package


def test_operation_passports_and_readable_default(tmp_path, workspace):
    location, _, _ = workspace
    passport = success(cli.execute('operations', ['work.instructions'], 'yaml'))
    assert passport['mode'] == 'read'
    assert any(item['flag'] == '--pointer' for item in passport['optional'] if 'flag' in item)
    assert 'context:project/VIEW[#/POINTER]' in passport['addresses']
    assert '--map-revision' in cli.execute('place', ['--help']).stdout
    listing = call(location, 'instances', response_format='markdown')
    success(listing)
    assert 'example' in listing.stdout and 'fixture@1.0.0' in listing.stdout
    assert '```yaml' not in listing.stdout
    assert success(call(location, 'state', 'example', '--state', 'checkpoint'))['revision'] == 1
    error(call(location, 'state', 'example', '--state', 'missing'), 'unknown_resource')
    error(call(location, 'place', 'example', 'note.md', '--to', 'notes/new.md',
               '--role', 'notes', '--type', 'core.note@0.2.0'), 'invalid_arguments')


def test_request_replay_uses_file_bytes_and_records_new_delivery(workspace, tmp_path, capsys):
    location, project, _ = workspace
    first = call(location, 'session', 'open', 'example')
    main = success(first)['session']
    second = call(location, 'session', 'open', 'example', '--parent', main, '--parent-call', first._call_id)
    worker = success(second)['session']
    payload = write(tmp_path, 'new.yaml', b'cursor: recorded\r\n')
    alternate = write(tmp_path, 'another-name.yaml', payload.read_bytes())
    common = ['state', 'replace', 'example', 'checkpoint', '--revision', '1', '--request-id', 'save-checkpoint']
    original = call(location, *common, '--input-file', str(payload), '--session', main)
    assert success(original)['revision'] == 2

    assert cli.main(['--workspace', str(location), *common, '--input-file', str(alternate),
                     '--session', worker, '--parent-call', original._call_id]) == 0
    delivered = capsys.readouterr()
    assert delivered.out.startswith('Request replayed. The original call result was returned.\n')
    assert 'State `checkpoint`' in delivered.out
    assert not delivered.err
    alternate.write_bytes(b'cursor: recorded\r\n# Different source bytes.\r\n')
    error(call(location, *common, '--input-file', str(alternate), '--session', worker), 'request_id_conflict')
    assert load((project / 'state/checkpoint.yaml').read_bytes())['revision'] == 2
    db = Database(location)
    try:
        _, calls = journal.history(db, main)
        replay = next(item for item in calls if item['event']['replay_of'] == original._call_id)
        assert replay['parent_call'] == original._call_id
        assert replay['session'] == worker
        assert replay['stdout'] == delivered.out.encode()
        assert replay['delivery']['status'] == 'written'
        prior = next(item for item in calls if item['id'] == original._call_id)
        assert prior['stdout'] == original.stdout.encode()
        assert prior['delivery'] is None
        assert db.captured(prior['prepared']['input_files'][0]['digest']) == payload.read_bytes()
    finally:
        db.close()


def test_report_preserves_tree_order_exact_sources_and_parse_rejection(workspace, tmp_path, capsys):
    location, project, package = workspace
    opening = call(location, 'session', 'open', 'example', '--context')
    main = success(opening)['session']
    one = call(location, 'session', 'open', 'example', '--parent', main, '--parent-call', opening._call_id)
    child = success(one)['session']
    two = call(location, 'session', 'open', 'example', '--parent', main)
    other = success(two)['session']
    deep = call(location, 'session', 'open', 'example', '--parent', child, '--parent-call', one._call_id)
    grandchild = success(deep)['session']
    selected = call(location, 'skill', 'instructions', 'example', 'record',
                    '--pointer', '/task', '--session', grandchild, response_format='markdown')
    success(selected)
    assert selected.stdout == 'Keep this exact body.\r\n'
    after = call(location, 'state', 'example', '--session', main)
    success(after)
    bad = ['--workspace', str(location), 'state', 'example', '--wrong-option', '--session', other]
    assert cli.main(bad) == 1
    observed = capsys.readouterr()
    assert '--wrong-option' in observed.err
    assert cli.main(['--workspace', str(location), 'state', 'example', '--', '--session', other]) == 1
    capsys.readouterr()
    (project / 'guide.md').unlink()
    source = (package / 'Record.md').read_bytes()
    (package / 'Record.md').unlink()
    destination = tmp_path / 'saved report.md'
    result = success(call(location, 'diagnostic', 'report', main, '--output', str(destination)))
    assert result['sessions'] == 4 and result['calls'] == 7
    report = destination.read_text()
    outline = report.split('```text\n', 1)[1].split('\n```', 1)[0]
    assert '├── 1  flowkit session open example --context' in outline
    assert f'Session {child}' in outline
    assert f'Session {grandchild}' in outline
    assert f'Session {other}' in outline
    assert all(result._call_id not in outline for result in (opening, one, two, deep, selected, after))
    sought = ['<summary>1 · flowkit', f'<summary>Session {child}', f'<summary>Session {grandchild}',
              'skill instructions example record --pointer /task</summary>', f'<summary>Session {other}',
              'state example</summary>']
    assert [report.index(term) for term in sought] == sorted(report.index(term) for term in sought)
    assert 'Original path · ' + str(package / 'Record.md') in report
    assert str(project / 'guide.md') in report
    assert 'wrong-option' in report and 'invalid_arguments' in report
    assert 'diagnostic.report' not in report
    short = tmp_path / 'summary.md'
    counts = success(call(location, 'diagnostic', 'report', main, '--summary', '--output', str(short)))
    assert (counts['sessions'], counts['calls']) == (4, 7)
    summary = short.read_text()
    from flowkit import __version__
    assert f'FlowKit {__version__}' in summary and 'invalid_arguments' in summary
    assert summary.count('`session.open`') == 4 and '`skill.instructions`' in summary
    for secret in (main, child, other, grandchild, str(location), 'example', 'record', '--wrong-option',
                   'Keep this exact body', 'guide.md', 'Live instruction', '/task', opening._call_id):
        assert secret not in summary
    links = re.findall(r'\]\((/[^\n]*?/snapshots/[0-9a-f]{64})\)', report)
    assert links
    assert {Path(unquote(path)).read_bytes() for path in links} >= {source, b'  Live instruction with exact CRLF.\r\n'}


def test_rollback_captures_persisted_state_and_reports_pending_projection(workspace, tmp_path, monkeypatch):
    location, project, _ = workspace
    session = success(call(location, 'session', 'open', 'example'))['session']
    state_path = project / 'state/checkpoint.yaml'
    original = state_path.read_bytes()
    payload = write(tmp_path, 'change.yaml', {'cursor': 'review'})
    real = state.replace_state

    def reject_after_staging(*args, **kwargs):
        real(*args, **kwargs)
        raise FlowError('late_rejection', 'Reject after tentative file staging')

    arguments = ('state', 'replace', 'example', 'checkpoint', '--revision', '1',
                 '--input-file', str(payload), '--session', session)
    with monkeypatch.context() as patches:
        patches.setattr(state, 'replace_state', reject_after_staging)
        denied = call(location, *arguments)
        error(denied, 'late_rejection')
    assert state_path.read_bytes() == original
    db = Database(location)
    try:
        _, calls = journal.history(db, session)
        saved = next(e for e in calls if e['id'] == denied._call_id)
        digest = saved['event']['post_state']['example']['states/checkpoint']['digest']
        assert db.captured(digest) == original
    finally:
        db.close()

    synchronize = Database.synchronize

    def conflicting_write(database):
        if str(state_path) in database.pending_paths():
            state_path.write_bytes(b'revision: 10\ncursor: external edit\n')
        return synchronize(database)

    with monkeypatch.context() as patches:
        patches.setattr(Database, 'synchronize', conflicting_write)
        pending = call(location, *arguments, '--request-id', 'recoverable')
    error(pending, 'publication_pending')
    assert pending.envelope['committed'] and pending.envelope['result']['revision'] == 2
    assert 'mutation' not in pending.envelope
    retried = call(location, *arguments, '--request-id', 'recoverable', response_format='markdown')
    error(retried, 'publication_pending')
    assert 'State `checkpoint`' in retried.stdout
    assert 'Changes saved' not in retried.stdout and 'Request replayed' not in retried.stdout
    saved_report = tmp_path / 'archive report.md'
    success(call(location, 'diagnostic', 'report', session, '--output', str(saved_report)))
    report = saved_report.read_text()
    assert 'File writes · pending' in report
    assert 'cursor: review' in report
    assert state_path.read_bytes().endswith(b'external edit\n')
    for protected in (state_path, project / 'map.yaml', project / 'instance.yaml', location / '.flowkit/v2/workspace.sqlite3'):
        error(call(location, 'diagnostic', 'report', session, '--output', str(protected)), 'output_write_failed')
    state_path.write_bytes(original)
    assert success(call(location, 'workspace', 'sync'))['recovered'] == 1
    assert success(call(location, *arguments, '--request-id', 'recoverable'))['revision'] == 2
    assert load(state_path.read_bytes())['cursor'] == 'review'


def test_atomic_finish_routes_publication_and_map_compare_and_swap(workspace, tmp_path):
    location, project, _ = workspace
    session = success(call(location, 'session', 'open', 'example'))['session']
    task = write(tmp_path, 'assignment.yaml', {'message': 'keep'})
    created = success(call(location, 'work', 'create', 'example', '--workflow', 'record', '--skill', 'record',
                           '--input-file', str(task), '--state', 'record', '--revision', '1',
                           '--id', 'record-1', '--plan', 'notes', '--item', 'capture', '--plan-revision', '1'))
    assert created['revision'] == 2 and created['plan_revision'] == 2
    saved = success(call(location, 'work', 'show', 'example', 'record-1'))
    assert 'work instructions example record-1' in saved['instructions']
    normal = call(location, 'work', 'show', 'example', 'record-1', response_format='markdown')
    success(normal)
    assert 'Assignment' in normal.stdout and 'Message** — keep' in normal.stdout
    assert 'work instructions example record-1 --state record' in normal.stdout
    assert 'Available transitions' in normal.stdout and 'work begin' in normal.stdout
    assert all(field not in normal.stdout for field in ('Bindings', 'Process definition', 'Target package'))
    assert saved['skill']['bindings'] == []
    instructions = success(call(location, 'work', 'instructions', 'example', 'record-1',
                                '--pointer', '/task', '--session', session))
    assert instructions['selection']['owner'] == 'example'
    assert instructions['text'] == 'Keep this exact body.\r\n'
    success(call(location, 'work', 'begin', 'example', 'record-1', '--revision', '2'))
    draft = write(tmp_path, 'draft.md', '---\ntype: core.note@0.2.0\nrelations: []\n---\n\n# Evidence\n\nKeep.\n')
    publication = {'draft': str(draft), 'to': 'notes/evidence.md', 'role': 'notes', 'type': 'core.note@0.2.0',
                   'expected_map_revision': 2, 'result_field': 'report'}
    request = write(tmp_path, 'publish.yaml', publication)
    finish = ('work', 'finish', 'example', 'record-1', '--revision', '3', '--plan-revision', '2',
              '--result', '{message: keep}', '--publish-file', str(request), '--session', session)
    stale = error(call(location, *finish), 'stale_revision')
    assert (stale['resource'], stale['expected_revision'], stale['actual_revision']) == ('material_map', 2, 1)
    assert not (project / 'notes/evidence.md').exists()
    assert success(call(location, 'work', 'show', 'example', 'record-1'))['revision'] == 3
    write(tmp_path, 'publish.yaml', {**publication, 'expected_map_revision': 1})
    eventual = success(call(location, *finish, '--request-id', 'finish-transaction'))
    assert eventual['status'] == 'done' and eventual['revision'] == 4
    material = eventual['result']['report']
    assert material['version'] == 1
    ref = f"{material['id']}@1"
    assert success(call(location, 'read', 'example', ref))['markdown'].endswith('Keep.\n')
    graph = success(call(location, 'graph', 'example', ref))
    assert graph['nodes'] and not graph['edges']
    context = success(call(location, 'placement', 'context', 'example', '--role', 'notes', '--type', 'core.note@0.2.0'))
    assert context['map_revision'] == 2
    assert context['template'] is None
    content = (project / 'notes/evidence.md').read_bytes()
    assert hashlib.sha256(content).hexdigest() == success(call(location, 'read', 'example', ref))['digest']
    assert success(call(location, *finish, '--request-id', 'finish-transaction')) == eventual
    assert load((project / 'map.yaml').read_bytes())['revision'] == 2


def test_stream_failure_retains_prepared_response_and_distinct_delivery_state(workspace, monkeypatch):
    location, _, _ = workspace
    key = success(call(location, 'session', 'open', 'example'))['session']

    class InterruptedStream:
        def write(self, text):
            raise BrokenPipeError('receiver vanished')

    with monkeypatch.context() as patches:
        patches.setattr(cli.sys, 'stdout', InterruptedStream())
        actual_exit = cli.main(['--workspace', str(location), 'context', 'example', '--session', key])
    assert actual_exit == 1
    db = Database(location)
    try:
        _, calls = journal.history(db, key)
        interrupted = calls[-1]
        assert interrupted['exit_code'] == 0
        assert interrupted['stdout'] == b'  Live instruction with exact CRLF.\r\n'
        assert interrupted['delivery'] == {
            'status': 'write_error', 'stream': 'stdout', 'message': 'receiver vanished',
        }
    finally:
        db.close()


def test_root_session_registers_descendant_and_opens_its_session(workspace, tmp_path):
    location, root, _ = workspace
    opened = call(location, 'session', 'open', 'example')
    main = success(opened)['session']
    extension = load((root / 'instance.yaml').read_bytes())['extension']
    for id, parent in (('branch', 'example'), ('leaf', 'branch'), ('unrelated', None)):
        instance = tmp_path / id
        config = {
            'id': id, 'extension': extension,
            'resources': {'states': {'checkpoint': {'type': 'phase-checkpoint', 'path': 'state.yaml'}}},
        }
        if parent:
            config['parent'] = parent
        manifest = write(instance, 'instance.yaml', config)
        write(instance, 'state.yaml', {'revision': 1, 'cursor': f'collect-{id}'})
        options = ('--session', main) if parent else ()
        registered = success(call(location, 'register', str(manifest), *options))
        assert registered['parent'] == parent

    leaf_opened = call(location, 'session', 'open', 'leaf', '--parent', main, '--parent-call', opened._call_id)
    leaf = success(leaf_opened)
    assert leaf['route'] == ['example', 'branch', 'leaf']
    assert success(call(location, 'state', 'leaf', '--session', main))['value']['cursor'] == 'collect-leaf'
    assert success(call(location, 'state', 'leaf', '--session', leaf['session']))['state'] == 'checkpoint'
    error(call(location, 'session', 'open', 'unrelated', '--parent', main), 'session_scope')

    database = Database(location)
    try:
        sessions, calls = journal.history(database, main)
        assert [session.project for session in sessions] == ['example', 'leaf']
        assert sessions[1].parent_call == opened._call_id
        leaf_state = next(entry['event']['post_state']['leaf']['states/checkpoint']
                          for entry in calls if entry['id'] == leaf_opened._call_id)
        assert load(database.captured(leaf_state['digest'])) == {'revision': 1, 'cursor': 'collect-leaf'}
    finally:
        database.close()
