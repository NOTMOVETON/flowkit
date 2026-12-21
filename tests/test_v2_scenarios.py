"""Public CLI acceptance for the published runtime scenarios."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import unquote

import pytest
import yaml

from flowkit.runtime import journal
from flowkit.runtime.database import Database


FIXTURES = Path(__file__).parent / 'fixtures' / 'v2'
CHECK = 'create-marker.marker.inspect.check'
COMPARE = CHECK + '.compare'
CORE_ONTOLOGY = ('instructions', 'pkg:core@0.2.0', 'extension.yaml#/context/views/ontology')


@dataclass(frozen=True)
class Answer:
    process: subprocess.CompletedProcess
    envelope: dict

    @property
    def result(self):
        assert self.process.returncode == 0, self.error
        assert self.envelope['ok']
        return self.envelope['result']

    @property
    def call_id(self):
        return self.envelope['call_id']

    @property
    def error(self):
        return self.envelope.get('error', self.process.stderr.decode())

    def rejects(self, code):
        assert self.process.returncode != 0
        assert self.envelope.get('ok') is False
        assert self.error['code'] == code, self.error
        return self.error


class Scenario:
    def __init__(self, base: Path):
        self.base = base
        self.workspace = base / 'workspace'
        self.cwd = base / 'fixture'
        shutil.copytree(FIXTURES, self.cwd)
        self.observed = {}
        self.observe = None
        self.markers = {name: base / f'{name}.txt' for name in ('blue', 'green', 'red')}
        # The published sample paths are shared names under /tmp. Each test owns separate files.
        for request in (self.cwd / 'requests').iterdir():
            content = request.read_bytes()
            for name, path in self.markers.items():
                content = content.replace(f'/tmp/flowkit-fixture-{name}.txt'.encode(), str(path).encode())
            request.write_bytes(content)
        assert self.run('init', self.workspace).result['core'] == 'core@0.3.9'
        for package in ('mock-beta', 'mock-alpha'):
            assert self.run('install', package).result['id'] == f'{package}@0.2.0'
        for instance in ('mock-root', 'mock-branch', 'beta-mirror', 'beta-local', 'alpha'):
            assert self.run('register', f'instances/{instance}').result['id'] == instance

    def argv(self, *args, session=None):
        keys = ('--session', session) if session else ()
        return ['--workspace', str(self.workspace), '--format', 'yaml', *map(str, args), *keys]

    def outcome(self, process):
        envelope = yaml.safe_load(process.stdout)
        answer = Answer(process, envelope)
        if 'call_id' in envelope:
            self.observed[answer.call_id] = answer
            if self.observe is not None:
                self.observe(answer.call_id)
        return answer

    def run(self, *args, session=None):
        argv = [sys.executable, '-m', 'flowkit', *self.argv(*args, session=session)]
        actual = subprocess.run(argv, cwd=self.cwd, capture_output=True, timeout=40)
        return self.outcome(actual)

    def fault_at_projection(self, fault, *args, session):
        # Inject a fault in an isolated CLI process after its durable command transaction.
        interrupt = '''
import importlib
import os
import sys

from flowkit.runtime import cli

fault = sys.argv.pop(1)
if fault == "crash":
    dispatch = importlib.import_module("flowkit.runtime.dispatch")
    dispatch._materialize = lambda database, event: os._exit(73)
else:
    storage = importlib.import_module("flowkit.runtime.database")
    project = storage._materialize

    def blocked(base, relative, original, content):
        if relative == "plans/checks.yaml":
            raise OSError("injected check plan projection failure")
        return project(base, relative, original, content)

    storage._materialize = blocked
sys.exit(cli.main())
'''
        argv = [sys.executable, '-c', interrupt, fault, *self.argv(*args, session=session)]
        return subprocess.run(argv, cwd=self.cwd, capture_output=True, timeout=40)

    def race(self, *commands):
        # Both independent interpreters wait for the harness to release their CLI commands.
        launch = (
            'import os, sys\n'
            'sys.stdin.buffer.read(1)\n'
            'os.execv(sys.executable, [sys.executable, "-m", "flowkit", *sys.argv[1:]])'
        )
        processes = []
        try:
            for arguments, session in commands:
                processes.append(subprocess.Popen(
                    [sys.executable, '-c', launch, *self.argv(*arguments, session=session)],
                    cwd=self.cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                ))
            for process in processes:
                process.stdin.write(b'1')
                process.stdin.flush()
            answers = []
            for process in processes:
                stdout, stderr = process.communicate(timeout=40)
                answers.append(self.outcome(subprocess.CompletedProcess(
                    process.args, process.returncode, stdout, stderr,
                )))
            return answers
        finally:
            for process in processes:
                if process.poll() is None:
                    process.kill()
                process.communicate()

    def json_file(self, instance, path):
        return yaml.safe_load((self.cwd / 'instances' / instance / path).read_bytes())

    def write(self, name, value):
        path = self.cwd / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(value, allow_unicode=True, sort_keys=False))
        return path

    def mark_args(self, color, revision, request_id=None):
        idempotency = ('--request-id', request_id) if request_id else ()
        return ('work', 'create', 'alpha', '--workflow', 'create-marker', '--skill', 'create-marker',
                '--id', f'{color}-1', '--state', f'mark-{color}', '--revision', 1,
                '--plan', 'release', '--item', color, '--plan-revision', revision,
                '--input-file', f'requests/{color}.yaml', *idempotency)

    def begin_mark(self, color, session):
        self.run(*self.mark_args(color, 1), session=session).result
        stage = self.run('work', 'begin', 'alpha', f'{color}-1', '--state', f'mark-{color}',
                         '--revision', 2, session=session).result
        assert stage['status'] == 'executing' and stage['revision'] == 3
        with self.markers[color].open('xb') as marker:
            marker.write(color.upper().encode())

    def finish_args(self, color, revision, result=None):
        return ('work', 'finish', 'alpha', f'{color}-1', '--state', f'mark-{color}', '--revision', 3,
                '--plan-revision', revision, '--result-file', result or f'requests/{color}-result.yaml')

    def worker(self, parent, parent_call):
        saved = self.run('work', 'create', 'beta-local', '--workflow', 'verify-marker',
                         '--project', 'alpha', '--skill', CHECK, '--id', 'blue-check',
                         '--input-file', 'requests/blue-audit.yaml', '--state', 'verify-blue',
                         '--revision', 1, '--plan', 'checks', '--item', 'blue', '--plan-revision', 1,
                         session=parent).result
        assert saved['status'] == 'ready' and saved['revision'] == 2
        opened = self.run('session', 'open', 'alpha', '--parent', parent, '--parent-call', parent_call)
        worker = opened.result['session']
        assert 'ROOT-SHARED' in opened.result['text']
        return worker

    def begin_worker(self, session):
        state = self.run('work', 'begin', 'beta-local', 'blue-check', '--state', 'verify-blue',
                         '--revision', 2, session=session).result
        assert state['status'] == 'executing' and state['revision'] == 3

    def finish_worker_args(self, *, publication=None, request_id=None):
        args = ('work', 'finish', 'beta-local', 'blue-check', '--state', 'verify-blue',
                '--revision', 3, '--plan-revision', 2, '--result-file', 'requests/blue-audit-result.yaml')
        if publication:
            args += ('--publish-file', publication)
        if request_id:
            args += ('--request-id', request_id)
        return args

    def recorded(self, session):
        database = Database(self.workspace)
        try:
            sessions, records = journal.history(database, session)
            for record in records:
                state = record['event']['post_state'] if record['event'] else {}
                record['files'] = {owner: {name: database.captured(item['digest']) for name, item in values.items()
                                           if item.get('digest')}
                                   for owner, values in state.items()}
            return sessions, records
        finally:
            database.close()


@pytest.fixture
def scenario(tmp_path):
    return Scenario(tmp_path)


def in_order(text, *tokens):
    indexes = [text.index(token) for token in tokens]
    assert indexes == sorted(indexes), indexes


def test_01_fresh_alpha_builds_instructions_and_checks_assignment(scenario):
    s = scenario
    opening = s.run('session', 'open', 'alpha', '--context')
    key = opening.result['session']
    text = opening.result['text']
    in_order(text, 'core.note@0.2.0', 'ROOT-SHARED', 'BRANCH-SHARED', 'ALPHA-PROJECT', 'ALPHA-STYLE',
             'ALPHA-ONTOLOGY', 'create-marker.marker', 'mark-blue@1 — свободен', 'mark-green@1 — свободен',
             'План release@1 — blue: planned, green: planned, release-gate: planned',
             'BETA-LOCAL-STYLE', 'BETA-MIRROR-STYLE')
    assert text.count('ROOT-SHARED') == 1
    assert s.run('roadmap', 'next', 'alpha', 'release', session=key).result['item'] == 'blue'
    children = s.run('skill', 'children', 'alpha', 'create-marker', session=key).result['children']
    assert [child['path'] for child in children] == ['create-marker.marker', 'create-marker.summarize']
    full = s.run('skill', 'instructions', 'alpha', 'create-marker.marker', session=key).result['text']
    task = s.run('skill', 'instructions', 'alpha', 'create-marker.marker', '--pointer', '/task', session=key).result['text']
    assert task in full and 'MODE-CREATE' in task
    assert 'ROOT-SHARED' in full and 'ROOT-SHARED' not in task
    assert s.run('work', 'list', 'alpha', session=key).result['works'] == []
    s.run('state', 'replace', 'alpha', 'mark-blue', '--revision', 1, '--input-file',
          'requests/free-slot.yaml', session=key).rejects('managed_state')
    bad = s.write('requests/missing-marker-path.yaml', {'marker': 'BLUE'})
    args = s.mark_args('blue', 1)
    s.run(*args[:-1], bad, session=key).rejects('schema_validation')
    assert s.json_file('alpha', 'work/mark-blue.yaml') == {'revision': 1, 'work': None}

    s.begin_mark('blue', key)
    executing = s.run('work', 'show', 'alpha', 'blue-1', '--state', 'mark-blue', session=key).result
    assert executing['input'] == {'path': str(s.markers['blue']), 'marker': 'BLUE'}
    assert executing['value']['step'] == 'write'
    dashboard = s.run('context', 'alpha', '--view', 'dashboard', session=key).result['text']
    assert 'mark-blue@3 — `blue-1` · executing' in dashboard
    assert 'mark-green@1 — свободен' in dashboard
    assert 'План release@2 — blue: active, green: planned, release-gate: planned' in dashboard
    wrong = s.write('requests/blue-wrong-read.yaml', {'path': str(s.markers['blue']),
                                                       'actual': 'BLUE ', 'verified': True})
    s.run(*s.finish_args('blue', 2, wrong), session=key).rejects('guard_failed')
    assert s.json_file('alpha', 'work/mark-blue.yaml')['revision'] == 3
    assert s.markers['blue'].read_bytes() == b'BLUE'
    finished = s.run(*s.finish_args('blue', 2), session=key).result
    assert finished['revision'] == 4 and finished['status'] == 'done'
    plan = s.run('roadmap', 'show', 'alpha', 'release', '--item', 'blue', session=key).result
    assert plan['revision'] == 3 and plan['value']['result'] == finished['result']
    assert s.run('roadmap', 'next', 'alpha', 'release', session=key).result['item'] == 'green'
    observed = s.run('context', 'alpha', '--view', 'dashboard', session=key).result['text']
    assert 'mark-blue@4 — `blue-1` · done' in observed and 'blue: done' in observed
    checkpoint = ('state', 'replace', 'alpha', 'verification-checkpoint', '--revision', 1, '--input-file')
    invalid = s.write('requests/invalid-checkpoint.yaml', {'last_verified': 'purple'})
    s.run(*checkpoint, invalid, session=key).rejects('schema_validation')
    saved = s.run(*checkpoint, 'requests/verified-blue.yaml', session=key).result
    assert saved['value'] == {'revision': 2, 'last_verified': 'blue'}
    s.run(*checkpoint, 'requests/verified-blue.yaml', session=key).rejects('stale_revision')
    assert s.json_file('alpha', 'work/mark-blue.yaml')['revision'] == 4
    assert s.json_file('alpha', 'plans/release.yaml')['revision'] == 3


def test_02_child_uses_pinned_external_work_and_publishes_report(scenario):
    s = scenario
    parent = s.run('session', 'open', 'alpha', '--context').result['session']
    s.begin_mark('blue', parent)
    brief = s.run('skill', 'brief', 'alpha', CHECK, session=parent)
    assert 'ALPHA-HANDOFF' in brief.result['text']
    worker = s.worker(parent, brief.call_id)
    shown = s.run('work', 'show', 'beta-local', 'blue-check', '--state', 'verify-blue', session=worker).result
    assert shown['input']['origin'] == {'project': 'alpha', 'work': 'blue-1', 'occurrence': CHECK}
    assert [shown['skill'][key] for key in ('project', 'owner', 'occurrence', 'package')] == [
        'alpha', 'beta-local', CHECK, 'mock-beta@0.2.0',
    ]
    full = s.run('work', 'instructions', 'beta-local', 'blue-check', '--state', 'verify-blue', session=worker).result
    in_order(full['text'], 'ROOT-SHARED', 'BRANCH-SHARED', 'ALPHA-STYLE', 'BETA-LOCAL-STYLE',
             'BETA-PACKAGE-STYLE', 'ALPHA-HANDOFF')
    assert 'BETA-MIRROR-STYLE' not in full['text']
    s.begin_worker(worker)
    observed = s.markers['blue'].read_bytes()
    assert observed == shown['input']['expected'].encode()
    placement = s.run('placement', 'context', 'beta-local', '--role', 'audits',
                      '--type', 'mock-beta.audit@0.2.0', session=worker).result
    assert placement['map_revision'] == 1 and placement['template']
    finished = s.run(*s.finish_worker_args(publication='requests/blue-audit-publish.yaml'), session=worker).result
    report = finished['result']['report']
    assert report['version'] == 1 and finished['result']['matches'] is True
    assert s.json_file('beta-local', 'map.yaml')['revision'] == 2
    assert s.json_file('beta-local', 'plans/checks.yaml')['items']['blue']['result'] == finished['result']
    ref = f"{report['id']}@1"
    assert s.run('read', 'beta-local', ref, session=parent).result['header']['attributes']['actual'] == 'BLUE'
    assert s.run('work', 'show', 'alpha', 'blue-1', session=parent).result['status'] == 'executing'
    assert s.run(*s.finish_args('blue', 2), session=parent).result['status'] == 'done'

    registry = s.run('instances').result['instances']
    alpha = next(record for record in registry if record['id'] == 'alpha')
    config = s.json_file('alpha', 'instance.yaml')
    config['connections']['verifier'] = 'beta-mirror'
    s.write('instances/alpha/instance.yaml', config)
    s.run('register', 'instances/alpha', '--expected-config', alpha['config_digest']).result
    rejected = s.run('work', 'instructions', 'beta-local', 'blue-check', '--state', 'verify-blue').rejects('selection_changed')
    assert rejected['previous']['owner'] == 'beta-local' and rejected['observed']['owner'] == 'beta-mirror'
    moved = s.run('skill', 'instructions', 'alpha', CHECK).result['text']
    assert 'BETA-MIRROR-STYLE' in moved and 'BETA-LOCAL-STYLE' not in moved


def test_03_grandchild_receives_only_nearest_parent_and_repeated_core_reads(scenario):
    s = scenario
    parent_open = s.run('session', 'open', 'alpha')
    parent = parent_open.result['session']
    s.begin_mark('blue', parent)
    worker = s.worker(parent, parent_open.call_id)
    s.begin_worker(worker)
    children = s.run('skill', 'children', 'alpha', CHECK, session=worker).result['children']
    assert [child['path'] for child in children] == [COMPARE]
    description = s.run('skill', 'describe', 'alpha', COMPARE, session=worker)
    assert 'SINGLE' in description.result['text']
    s.run('session', 'open', 'alpha', '--parent', worker,
          '--parent-call', parent_open.call_id).rejects('session_scope')
    opened = s.run('session', 'open', 'alpha', '--parent', worker, '--parent-call', description.call_id)
    grandchild = opened.result['session']
    full = s.run('skill', 'instructions', 'alpha', COMPARE, session=grandchild).result['text']
    in_order(full, 'ROOT-SHARED', 'ALPHA-STYLE', 'BETA-LOCAL-STYLE', 'SINGLE')
    assert all(v not in full for v in ('MODE-CREATE', 'MODE-REVISE', 'Слоты записи'))
    first = s.run(*CORE_ONTOLOGY, session=grandchild)
    second = s.run(*CORE_ONTOLOGY, session=grandchild)
    assert first.call_id != second.call_id and first.result['text'] == second.result['text']
    for relation in ('based_on', 'part_of', 'requires', 'refines', 'illustrates', 'about'):
        assert f'core.{relation}' in first.result['text']
    assert 'BETA-ONTOLOGY' not in first.result['text']
    wrong = s.write('requests/blue-newline.yaml', {'path': str(s.markers['blue']),
                                                   'actual': 'BLUE\n', 'matches': False})
    args = s.finish_worker_args()
    s.run(*args[:-1], wrong, session=worker).rejects('guard_failed')
    s.run(*args, session=worker).result
    s.run(*s.finish_args('blue', 2), session=parent).result
    sessions, entries = s.recorded(parent)
    assert [(value.id, value.parent) for value in sessions] == [(parent, None), (worker, parent), (grandchild, worker)]
    reads = [entry for entry in entries if entry['id'] in {first.call_id, second.call_id}]
    assert len(reads) == 2
    assert reads[0]['files'] == reads[1]['files']


def test_04_local_occurrences_keep_distinct_modes_and_identical_body(scenario):
    s = scenario
    key = s.run('session', 'open', 'alpha', '--context').result['session']
    single = s.run('skill', 'instructions', 'beta-local', 'verify-marker.compare', session=key)
    double = s.run('skill', 'instructions', 'beta-local', 'verify-copy.compare', session=key)
    assert 'SINGLE' in single.result['text'] and 'DOUBLE' not in single.result['text']
    assert 'DOUBLE' in double.result['text'] and 'SINGLE' not in double.result['text']
    independent = s.run('skill', 'brief', 'beta-local', 'compare', session=key).result['text']
    assert 'expected' in independent and 'matches' in independent
    assert 'SINGLE' not in independent and 'DOUBLE' not in independent
    task = s.run('skill', 'instructions', 'beta-local', 'verify-copy.compare', '--pointer', '/task', session=key).result['text']
    assert 'DOUBLE' in task and 'ROOT-SHARED' not in task
    for top, required, excluded in (
        ('create-marker', 'MODE-CREATE', 'MODE-REVISE'), ('revise-marker', 'MODE-REVISE', 'MODE-CREATE'),
    ):
        text = s.run('skill', 'describe', 'alpha', f'{top}.marker.inspect', session=key).result['text']
        assert required in text and excluded not in text
    s.run('skill', 'instructions', 'beta-local', 'verify-copy.missing', session=key).rejects('unknown_skill_occurrence')
    # The test harness owns comparisons and produces exact observed bytes.
    s.markers['blue'].write_bytes(b'BLUE')
    before = s.markers['blue'].read_bytes()
    s.markers['blue'].write_bytes(b'BLUE ')
    after = s.markers['blue'].read_bytes()
    assert before == b'BLUE' and after != b'BLUE'
    sessions, entries = s.recorded(key)
    assert len(sessions) == 1 and s.json_file('beta-local', 'work/verify-blue.yaml')['work'] is None
    bodies = {}
    for entry in entries:
        if entry['id'] not in {single.call_id, double.call_id}:
            continue
        bodies[entry['id']] = [(frag['source']['digest'], frag['text']) for frag in entry['event']['fragments']
                               if frag.get('source', {}).get('address', '').endswith('skills/compare/SKILL.md#/body')]
    assert len(bodies[single.call_id]) == 1
    assert bodies[single.call_id] == bodies[double.call_id]


def test_05_register_leaf_inherits_exports_and_unbound_routes_are_local(scenario):
    s = scenario
    before = s.run('instances').result['instances']
    existing = {entry['id']: entry for entry in before}
    assert {entry['id'] for entry in before if entry['parent'] == 'mock-branch'} == {
        'alpha', 'beta-local', 'beta-mirror',
    }
    root = s.run('session', 'open', 'mock-root').result['session']
    leaf = 'release-notes'
    leaf_directory = s.cwd / 'instances' / leaf
    shutil.copytree(s.cwd / 'instances/alpha', leaf_directory)
    config = s.json_file('alpha', 'instance.yaml')
    config['id'] = leaf
    views = config['context']['views']
    del views['dashboard']
    views['entry'] = {
        'assembly': ['core', 'ancestors', 'baseline'],
        'core': {'include': 'pkg:core@0.2.0/extension.yaml#/context/views/entry'},
        'ancestors': {'include': 'space:/ancestors'},
        'baseline': {'include': 'instance:/instance.yaml#/context/views/baseline'},
    }
    manifest = s.write(f'instances/{leaf}/instance.yaml', config)
    (leaf_directory / 'project/style.md').write_text('RELEASE-NOTES-STYLE\n')
    assert s.run('instances').result['instances'] == before
    registered = s.run('register', manifest, session=root).result
    assert [registered[key] for key in ('id', 'parent', 'path', 'package')] == [
        leaf, 'mock-branch', str(manifest), existing['alpha']['package'],
    ]

    opened = s.run('session', 'open', leaf, '--context', '--parent', root).result
    key = opened['session']
    assert opened['route'] == ['mock-root', 'mock-branch', leaf]
    in_order(opened['text'], 'ROOT-SHARED', 'BRANCH-SHARED', 'RELEASE-NOTES-STYLE')
    for ancestor in ('mock-root', 'mock-branch'):
        full = s.run('skill', 'instructions', leaf, f'{ancestor}::rules', session=key).result
        token = 'ROOT' if ancestor == 'mock-root' else 'BRANCH'
        assert f'{token}-STYLE' in full['text']
    local = s.run('skill', 'brief', leaf, 'create-marker', session=key).result
    assert 'marker' in local['text']
    inspection = CHECK.removesuffix('.check')
    children = s.run('skill', 'children', leaf, inspection, session=key).result['children']
    assert [child['path'] for child in children] == [CHECK, CHECK + '-copy']
    missing = f'{inspection}.mirror-check'
    assert s.run('skill', 'brief', leaf, missing, session=key).rejects('connection_unbound')['alias'] == 'second-verifier'
    s.run('context', 'alpha', '--view', 'baseline', session=key).rejects('session_scope')
    rival = s.base / 'different-root'
    shutil.copytree(leaf_directory, rival)
    s.run('register', rival).rejects('instance_conflict')
    after = {entry['id']: entry for entry in s.run('instances').result['instances']}
    assert after[leaf] == registered and {key: after[key] for key in existing} == existing

    alpha = s.run('session', 'open', 'alpha', '--context').result
    assert alpha['route'] == ['mock-root', 'mock-branch', 'alpha']
    assert s.run('session', 'open', 'beta-local').result['route'] == ['mock-root', 'mock-branch', 'beta-local']
    check = s.run('skill', 'instructions', 'alpha', CHECK, session=alpha['session']).result['text']
    in_order(check, 'ROOT-SHARED', 'BRANCH-SHARED', 'ALPHA-STYLE', 'BETA-LOCAL-STYLE', 'ALPHA-HANDOFF')
    prototype = s.run('skill', 'instructions', 'alpha', COMPARE, session=alpha['session']).result['text']
    assert 'SINGLE' in prototype and 'RELEASE-NOTES-STYLE' not in prototype
    context = s.run('placement', 'context', 'alpha', '--role', 'incoming', '--type', 'mock-beta.audit@0.2.0',
                    session=alpha['session']).result
    s.markers['blue'].write_bytes(b'BLUE')
    assert s.markers['blue'].read_bytes() == b'BLUE'
    report = s.run('place', 'alpha', 'requests/blue-audit.md', '--to', 'incoming/blue-audit.md',
                   '--role', 'incoming', '--type', 'mock-beta.audit@0.2.0',
                   '--map-revision', context['map_revision'], session=alpha['session']).result
    assert s.run('read', 'alpha', f"{report['id']}@1").result['header']['attributes']['actual'] == 'BLUE'
    s.run('read', 'alpha', f"{report['id']}@2").rejects('material_missing')


def test_06_parallel_cli_writers_reconcile_cas_and_replay_once(scenario):
    s = scenario
    colors = ('blue', 'green')
    keys = {color: s.run('session', 'open', 'alpha', '--context').result['session'] for color in colors}
    for key in keys.values():
        assert s.run('roadmap', 'show', 'alpha', 'release', session=key).result['revision'] == 1
    created = dict(zip(colors, s.race(*((s.mark_args(color, 1), keys[color]) for color in colors))))
    assert sorted(answer.process.returncode for answer in created.values()) == [0, 1]
    loser = next(color for color in colors if created[color].process.returncode)
    winner = next(color for color in colors if color != loser)
    assert created[winner].result['status'] == 'ready'
    stale = created[loser].rejects('stale_revision')
    assert (stale['expected_revision'], stale['actual_revision']) == (1, 2)
    empty = s.run('state', 'alpha', '--state', f'mark-{loser}', session=keys[loser]).result
    assert empty['value'] == {'revision': 1, 'work': None}
    pending = s.run('roadmap', 'show', 'alpha', 'release', '--item', loser, session=keys[loser]).result
    assert pending['value']['status'] == 'planned' and not pending['value'].get('work')
    assert s.run(*s.mark_args(loser, 2), session=keys[loser]).result['plan_revision'] == 3

    for color in colors:
        assert not s.markers[color].exists()
        begun = s.run('work', 'begin', 'alpha', f'{color}-1', '--state', f'mark-{color}',
                      '--revision', 2, session=keys[color]).result
        assert (begun['status'], begun['revision']) == ('executing', 3)
        instructions = s.run('work', 'instructions', 'alpha', f'{color}-1', session=keys[color]).result
        assert 'Получи work по точному ID' in instructions['text']
        shown = s.run('work', 'show', 'alpha', f'{color}-1', session=keys[color]).result
        with s.markers[color].open('xb') as marker:
            marker.write(shown['input']['marker'].encode())
        assert s.markers[color].read_bytes() == color.upper().encode()
    before = s.run('roadmap', 'next', 'alpha', 'release').result
    assert before['revision'] == 3 and before['blocked'] == [{'id': 'release-gate', 'depends_on': list(colors)}]
    finished = dict(zip(colors, s.race(*((s.finish_args(color, 3), keys[color]) for color in colors))))
    assert sorted(answer.process.returncode for answer in finished.values()) == [0, 1]
    loser = next(color for color in colors if finished[color].process.returncode)
    winner = next(color for color in colors if color != loser)
    stale = finished[loser].rejects('stale_revision')
    assert (stale['expected_revision'], stale['actual_revision']) == (3, 4)
    assert s.run('work', 'show', 'alpha', f'{loser}-1').result['status'] == 'executing'
    stale_state = list(s.finish_args(loser, 4))
    stale_state[stale_state.index('--revision') + 1] = 2
    rejected = s.run(*stale_state, session=keys[loser]).rejects('stale_revision')
    assert (rejected['expected_revision'], rejected['actual_revision']) == (2, 3)
    assert s.json_file('alpha', 'plans/release.yaml')['revision'] == 4
    assert s.json_file('alpha', f'work/mark-{loser}.yaml')['revision'] == 3
    retry = (*s.finish_args(loser, 4), '--request-id', 'finish-after-cas')
    first, second = s.race((retry, keys[loser]), (retry, keys[loser]))
    assert first.call_id != second.call_id and first.result == second.result
    assert first.result['revision'] == 4 and first.result['plan_revision'] == 5

    plan = s.run('roadmap', 'show', 'alpha', 'release').result
    assert plan['revision'] == 5
    for color in colors:
        item = plan['items'][color]
        assert item['status'] == 'done' and item['result'] == {
            'path': str(s.markers[color]), 'actual': color.upper(), 'verified': True,
        }
        assert s.json_file('alpha', f'work/mark-{color}.yaml')['revision'] == 4
    assert s.run('roadmap', 'next', 'alpha', 'release').result['item'] == 'release-gate'
    assert len(s.run('work', 'list', 'alpha').result['works']) == 2
    _, losing_history = s.recorded(keys[loser])
    retries = [entry for entry in losing_history if entry['id'] in {first.call_id, second.call_id}]
    assert len(retries) == 2 and retries[0]['event']['replay_of'] is None
    assert retries[1]['event']['replay_of'] == retries[0]['id']
    _, winning_history = s.recorded(keys[winner])
    accepted = next(entry for entry in winning_history if entry['id'] == finished[winner].call_id)
    prior_plan = yaml.safe_load(accepted['files']['alpha']['roadmaps/release'])
    assert prior_plan['revision'] == 4 and prior_plan['items'][winner]['result'] == plan['items'][winner]['result']


@pytest.mark.parametrize('fault', ['crash', 'pending'])
def test_07_composed_finish_recovers_with_one_report_and_preserves_manual_edit(scenario, fault):
    s = scenario
    opened = s.run('session', 'open', 'alpha')
    parent = opened.result['session']
    s.begin_mark('blue', parent)
    worker = s.worker(parent, opened.call_id)
    s.begin_worker(worker)
    base = s.cwd / 'instances/beta-local'
    plan_path = base / 'plans/checks.yaml'
    work_path = base / 'work/verify-blue.yaml'
    map_path = base / 'map.yaml'
    material_path = base / 'materials/blue-audit.md'
    expected = {path: path.read_bytes() for path in (plan_path, work_path, map_path)}
    stale = s.run(*s.finish_worker_args(publication='requests/blue-audit-stale-publish.yaml'),
                  session=worker).rejects('stale_revision')
    assert (stale['resource'], stale['expected_revision'], stale['actual_revision']) == ('material_map', 2, 1)
    assert {path: path.read_bytes() for path in expected} == expected
    assert not material_path.exists() and not (base / 'archive').exists()

    request_id = 'finish-blue-observed'
    args = s.finish_worker_args(publication='requests/blue-audit-publish.yaml', request_id=request_id)
    lost = s.fault_at_projection(fault, *args, session=worker)
    if fault == 'crash':
        assert lost.returncode == 73 and lost.stdout == lost.stderr == b''
        assert {path: path.read_bytes() for path in expected} == expected
        assert not material_path.exists()
    else:
        interrupted = s.outcome(lost)
        err = interrupted.rejects('publication_pending')
        assert interrupted.envelope['committed'] is True
        assert str(plan_path) in err['paths']
        assert map_path.read_bytes() != expected[map_path] and material_path.exists()

    hand_edit = yaml.safe_load(expected[plan_path])
    new_title = 'Проверить зелёную метку после чтения'
    hand_edit['items']['green']['title'] = new_title
    plan_path.write_text(yaml.safe_dump(hand_edit, allow_unicode=True))
    changed = plan_path.read_bytes()
    backup = s.base / 'hand-edit.yaml'
    backup.write_bytes(changed)
    conflict = s.run('workspace', 'sync').rejects('publication_pending')
    assert conflict['committed'] is True
    assert conflict['conflicts'] == [{
        'path': str(plan_path), 'expected_digest': sha256(expected[plan_path]).hexdigest(),
        'actual_digest': sha256(changed).hexdigest(),
    }]
    renamed = s.write('requests/renamed-green.yaml', {'title': new_title})
    blocked = s.run('roadmap', 'update', 'beta-local', 'checks', 'green', '--revision', 3,
                    '--input-file', renamed, session=worker).rejects('publication_pending')
    assert blocked['prior_commit'] is True
    assert plan_path.read_bytes() == changed

    diagnostic_path = s.base / 'pending.md'
    s.run('diagnostic', 'report', worker, '--output', diagnostic_path).result
    diagnostic = diagnostic_path.read_text()
    _, entries = s.recorded(worker)
    recorded = [item for item in entries if item['prepared']['request_id'] == request_id]
    assert len(recorded) == 1
    committed = recorded[0]
    reference = committed['event']['result']['result']['report']
    documents = committed['files']['beta-local']
    work = yaml.safe_load(documents['states/verify-blue'])
    plan = yaml.safe_load(documents['roadmaps/checks'])
    material_map = yaml.safe_load(documents['material_map'])
    assert (work['revision'], plan['revision'], material_map['revision']) == (4, 3, 2)
    assert work['work']['status'] == 'done' and plan['items']['blue']['status'] == 'done'
    assert work['work']['result']['report'] == plan['items']['blue']['result']['report'] == reference
    assert reference['version'] == 1
    assert documents['material_map'].count(b'materials/blue-audit.md') == 1
    assert all(raw in diagnostic_path.read_bytes() for raw in documents.values())
    if fault == 'crash':
        assert committed['exit_code'] is None
        assert 'The final response was not recorded' in diagnostic
    else:
        assert 'File writes · pending' in diagnostic
        assert interrupted.envelope['result']['result']['report'] == reference

    plan_path.write_bytes(expected[plan_path])
    assert s.run('workspace', 'sync').result['recovered'] > 0
    assert s.run('workspace', 'sync').result['recovered'] == 0
    for path, resource in ((work_path, 'states/verify-blue'), (plan_path, 'roadmaps/checks'),
                           (map_path, 'material_map')):
        assert path.read_bytes() == documents[resource]
    replay = s.run(*args, session=worker)
    assert replay.result == committed['event']['result']
    for name in ('blue-audit-result.yaml', 'blue-audit-publish.yaml', 'blue-audit.md'):
        request = s.cwd / 'requests' / name
        original = request.read_bytes()
        request.write_bytes(original + b'\n')
        s.run(*args, session=worker).rejects('request_id_conflict')
        request.write_bytes(original)
    ref = f"{reference['id']}@1"
    assert s.run('read', 'beta-local', ref, session=worker).result['header']['attributes']['actual'] == 'BLUE'
    s.run('read', 'beta-local', f"{reference['id']}@2").rejects('material_missing')
    updated = s.run('roadmap', 'update', 'beta-local', 'checks', 'green', '--revision', 3,
                    '--input-file', renamed, session=worker).result
    assert updated['revision'] == 4 and updated['value']['title'] == new_title
    final = s.json_file('beta-local', 'plans/checks.yaml')
    assert final['items']['blue']['result']['report'] == reference
    assert yaml.safe_load(backup.read_bytes())['items']['green']['title'] == new_title
    assert map_path.read_bytes() == documents['material_map']
    _, entries = s.recorded(worker)
    assert next(item for item in entries if item['id'] == replay.call_id)['event']['replay_of'] == committed['id']


def _call_blocks(report):
    markers = list(re.finditer(rb'<a id="call-([0-9]+(?:\.[0-9]+)*)"></a>\n', report))
    return {match[1].decode(): report[match.end(): markers[index + 1].start() if index + 1 < len(markers) else None]
            for index, match in enumerate(markers)}


def _stream(block, name):
    start = f'<summary>Verbatim {name}</summary>\n\n'.encode()
    fence, contents = block.split(start, 1)[1].split(b'\n', 1)
    fenced, _ = contents.split(b'\n' + re.match(rb'`+', fence)[0] + b'\n\n</details>', 1)
    return fenced + b'\n' if fenced else b''


def test_08_report_replays_historical_cli_evidence_after_source_removal(scenario):
    s = scenario
    inputs = {path: path.read_bytes() for path in (s.cwd / 'requests').iterdir()}
    owners = ('alpha', 'beta-local', 'beta-mirror', 'mock-root', 'mock-branch')
    resources = {}
    for owner in owners:
        declarations = s.json_file(owner, 'instance.yaml').get('resources', {})
        paths = {f'{family}/{name}': value['path'] for family in ('states', 'roadmaps')
                 for name, value in declarations.get(family, {}).items()}
        for resource in ('material_map', 'state_index'):
            if resource in declarations:
                paths[resource] = declarations[resource]
        resources[owner] = {key: s.cwd / 'instances' / owner / path for key, path in paths.items()}
    observation = {}

    def observe(key):
        observation[key] = {owner: {name: path.read_bytes() for name, path in paths.items() if path.exists()}
                            for owner, paths in resources.items()}

    s.observe = observe
    call = s.run
    opening = call('session', 'open', 'alpha', '--context')
    parent = opening.result['session']
    s.begin_mark('blue', parent)
    brief = call('skill', 'brief', 'alpha', CHECK, session=parent)
    worker = s.worker(parent, brief.call_id)
    shown = call('work', 'show', 'beta-local', 'blue-check', session=worker).result
    assert shown['input']['expected'] == s.markers['blue'].read_bytes().decode()
    full = call('work', 'instructions', 'beta-local', 'blue-check', '--state', 'verify-blue', session=worker)
    s.begin_worker(worker)
    described = call('skill', 'describe', 'alpha', COMPARE, session=worker)
    third = call('session', 'open', 'alpha', '--parent', worker, '--parent-call', described.call_id)
    grandchild = third.result['session']
    compare = call('skill', 'instructions', 'alpha', COMPARE, session=grandchild)
    once, twice = [call(*CORE_ONTOLOGY, session=grandchild) for _ in range(2)]
    check = call(*s.finish_worker_args(publication='requests/blue-audit-publish.yaml'), session=worker)
    call(*s.finish_args('blue', 2), session=parent).result
    s.observe = None
    session_keys = [parent, worker, grandchild]
    output = s.base / 'historical-report.md'
    assert not output.exists()

    package_origin = s.cwd / 'mock-beta'
    old_skill = package_origin / 'skills/verify-marker/SKILL.md'
    old_skill_data = old_skill.read_bytes()
    skill_body = old_skill_data.split(b'---\n', 2)[2]
    style = s.cwd / 'instances/alpha/project/style.md'
    old_style_data = style.read_bytes()
    old_skill.write_bytes(old_skill_data + b'AFTER-SESSION\n')
    style.rename(s.base / 'alpha-style-backup.md')
    s.run('context', 'alpha', '--view', 'baseline').rejects('source_unavailable')
    for path in inputs:
        path.unlink()
    diagnostic = s.run('diagnostic', 'report', parent, '--output', output)
    assert diagnostic.result == {'path': str(output), 'sessions': 3, 'calls': len(observation)}
    report = output.read_bytes()
    from flowkit.runtime.report import _call_numbers, _nodes

    sessions, entries = s.recorded(parent)
    numbers = _call_numbers(sessions[0], _nodes(sessions, entries))
    report_blocks = _call_blocks(report)
    assert set(report_blocks) == set(numbers.values())
    blocks = {call_id: report_blocks[number] for call_id, number in numbers.items()}
    assert set(blocks) == observation.keys()
    assert b'diagnostic.report' not in report and b'AFTER-SESSION' not in report
    for key in session_keys:
        assert report.count(f'<summary>Session {key} (alpha)</summary>'.encode()) == 1
    outline = report.split(b'```text\n', 1)[1].split(b'\n```', 1)[0]
    assert f'Session {worker} (alpha)'.encode() in outline
    assert f'Session {grandchild} (alpha)'.encode() in outline
    assert '├──'.encode() in outline and '└──'.encode() in outline
    assert b'flowkit ' in outline and b'--session' not in outline and b'--parent-call' not in outline
    assert all(call_id.encode() not in outline for call_id in numbers)
    assert f'[Initiating command {numbers[brief.call_id]}](#call-{numbers[brief.call_id]})'.encode() in blocks[brief.call_id]
    assert f'[Initiating command {numbers[described.call_id]}](#call-{numbers[described.call_id]})'.encode() in blocks[described.call_id]
    assert skill_body not in blocks[brief.call_id] and skill_body in blocks[full.call_id]
    assert b'ALPHA-HANDOFF' in blocks[brief.call_id]
    assert b'SINGLE' in blocks[compare.call_id]
    assert '**Assembly declarations**'.encode() in blocks[full.call_id]
    assert '**Selected source fields**'.encode() in blocks[full.call_id]
    assert b'templates/skill-catalog.md' in blocks[full.call_id]
    assert str(old_skill).encode() in blocks[full.call_id]
    assert 'Installed copy path at the time of the call'.encode() in blocks[full.call_id]
    assert b'skills/verify-marker/SKILL.md#/body' in blocks[full.call_id]
    assert old_style_data in blocks[full.call_id]
    assert b'historical-report.md' not in report

    assert [value.id for value in sessions] == session_keys
    assert next(item for item in entries if item['id'] == once.call_id)['files'] == next(
        item for item in entries if item['id'] == twice.call_id)['files']
    for entry in entries:
        key = entry['id']
        answer = s.observed[key]
        block = blocks[key]
        assert tuple(entry['prepared']['argv'][1:]) == tuple(answer.process.args[3:])
        assert entry['delivery'] == {'status': 'written'}
        assert entry['exit_code'] == answer.process.returncode
        assert entry['stdout'] == _stream(block, 'stdout') == answer.process.stdout
        assert entry['stderr'] == _stream(block, 'stderr') == answer.process.stderr
        assert resources['alpha'].keys() - {'material_map', 'state_index'} <= entry['files']['alpha'].keys()
        for owner, files in entry['files'].items():
            names = resources[owner].keys() - {'material_map', 'state_index'}
            assert names <= files.keys()
            for name, data in files.items():
                if name in observation[key][owner]:
                    assert data == observation[key][owner][name]
                assert data in block
        for source in entry['prepared']['input_files']:
            data = inputs[Path(source['path'])]
            assert source['digest'] == sha256(data).hexdigest()
            assert data in block
    assert b'**material_map**' in blocks[check.call_id]
    assert '#### Instance `beta-local`'.encode() in blocks[full.call_id]
    assert '#### Instance `beta-mirror`'.encode() in blocks[opening.call_id]
    exported = re.findall(rb'\]\((/[^\n]*?/snapshots/[0-9a-f]{64})\)', report)
    historical = {Path(unquote(path.decode())).read_bytes() for path in exported}
    assert {old_skill_data, old_style_data} <= historical

    shutil.rmtree(package_origin)
    again = s.base / 'historical-report-again.md'
    s.run('diagnostic', 'report', parent, '--output', again).result
    assert again.read_bytes() == report

    # Remove one stored object, leaving its former export and the current files available.
    digest = sha256(inputs[s.cwd / 'requests/blue-audit-publish.yaml']).hexdigest()
    database = Database(s.workspace)
    try:
        with database.transaction(write=True, recover=False):
            database.db.execute('DELETE FROM snapshots WHERE digest = ?', (digest,))
    finally:
        database.close()
    missing = s.run('diagnostic', 'report', parent, '--output', again).rejects('snapshot_missing')
    assert missing['digest'] == digest and missing['call_id'] == check.call_id
    assert again.read_bytes() == report


def test_brief_records_route_declarations_separately_from_delivered_text(scenario):
    opened = scenario.run('session', 'open', 'alpha')
    key = opened.result['session']
    brief = scenario.run('skill', 'brief', 'alpha', COMPARE, session=key)
    _, calls = scenario.recorded(key)
    event = next(item['event'] for item in calls if item['id'] == brief.call_id)
    addresses = {source['address'] for source in event['definitions']}
    assert 'instance:alpha/instance.yaml#/extension' in addresses
    assert 'instance:alpha/instance.yaml#/connections/verifier' in addresses
    assert 'instance:beta-local/instance.yaml#/extension' in addresses
    assert 'pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/use/compare' in addresses
    assert 'pkg:mock-beta@0.2.0/process.yaml#/skills/compare' in addresses
    assert event['text'] == brief.result['text']
    fragments = event['fragments']
    for fragment in fragments:
        assert event['text'][fragment['start']:fragment['end']] == fragment['text']
    assert [fragment['text'] for fragment in fragments][-1] == 'Проверь одно чтение в режиме SINGLE.'
    assert 'SKILL.md' not in event['text']
    from flowkit.runtime.report import _annotated_instruction

    annotated = _annotated_instruction(event)[1]
    assert 'Template and data · pkg:core@0.2.0/templates/skill-catalog.md' in annotated
    assert 'skills/verify-marker/SKILL.md#/frontmatter/description' in annotated
    assert 'mode/text -->\nПроверь одно чтение в режиме SINGLE.' in annotated
    assert '<!-- Source' not in brief.result['text']
