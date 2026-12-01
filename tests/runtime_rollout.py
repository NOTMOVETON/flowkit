"""Rehearse release replacement with exact wheel installations outside every checkout.

Usage from any environment with PyYAML:
    python tests/runtime_rollout.py OLD_WHEEL NEW_WHEEL OLD_EXTENSION NEW_EXTENSION
"""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from time import perf_counter

import yaml


def invoke(arguments, *, cwd, env=None):
    env = dict(os.environ if env is None else env)
    env.pop('PYTHONPATH', None)
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    return subprocess.run(list(map(str, arguments)), cwd=cwd, env=env, capture_output=True, timeout=90)


def cli(binary, workspace, *args, cwd, error=None):
    process = invoke([binary, '--workspace', workspace, '--format', 'yaml', *args], cwd=cwd)
    response = yaml.safe_load(process.stdout)
    assert response is not None, (args, process.stderr.decode())
    if error is not None:
        assert process.returncode == 1 and response['error']['code'] == error, response
        return response['error']
    assert process.returncode == 0 and response['ok'], (args, response, process.stderr.decode())
    return response['result']


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def install_tool(home, wheel, cwd):
    env = {**os.environ, 'UV_TOOL_DIR': str(home / 'tools'), 'UV_TOOL_BIN_DIR': str(home / 'bin')}
    process = invoke(['uv', 'tool', 'install', '--offline', wheel], cwd=cwd, env=env)
    assert process.returncode == 0, process.stderr.decode()
    binary = home / 'bin/flowkit'
    python = binary.resolve().with_name('python')
    source = invoke([python, '-c', '''
import importlib.metadata
import json
import pathlib
import flowkit
import sys
d = importlib.metadata.distribution("flowkit")
assert pathlib.Path(flowkit.__file__).is_relative_to(pathlib.Path(sys.prefix))
assert flowkit.__version__ == d.version
print(json.dumps({"version": d.version, "archive": json.loads(d.read_text("direct_url.json"))}))
'''], cwd=cwd)
    assert source.returncode == 0, source.stderr.decode()
    release = json.loads(source.stdout)
    assert release['archive']['url'] == wheel.as_uri() and 'archive_info' in release['archive']
    assert invoke([binary, '--version'], cwd=cwd).stdout.decode().strip() == f"FlowKit {release['version']}"
    return binary, release['version']


def set_project(binary, workspace, extension, instance, cwd, *, initialize=False):
    if initialize:
        cli(binary, workspace, 'init', workspace, cwd=cwd)
        cli(binary, workspace, 'install', extension, cwd=cwd)
    project = workspace / instance
    shutil.copytree(extension / 'instance', project)
    manifest = project / 'instance.yaml'
    with manifest.open(encoding='utf-8') as stream:
        text = stream.read()
    manifest.write_text(text.replace('id: my-project', f'id: {instance}', 1), encoding='utf-8')
    registered = cli(binary, workspace, 'register', manifest, cwd=cwd)
    assert registered['id'] == instance
    return project


def project_files(project):
    return {path.relative_to(project).as_posix(): path.read_bytes()
            for path in project.rglob('*') if path.is_file()}


def discussion(binary, workspace, instance, cwd, work_id):
    assignment = cwd / f'{work_id}.yaml'
    assignment.write_text(yaml.safe_dump({
        'question': 'Which tool invocation preserved the local workspace?',
        'requester': 'release verification fixture',
        'scope': 'Isolated rollout workspace',
        'basis': [],
    }))
    return cli(binary, workspace, 'work', 'create', instance, '--id', work_id,
               '--workflow', 'discussion-standalone', '--skill', 'discuss', '--state', 'discussion',
               '--revision', 1, '--input-file', assignment, cwd=cwd)


def db_path(workspace):
    return workspace / '.flowkit/v2/workspace.sqlite3'


def published_note(binary, workspace, instance, cwd):
    draft = cwd / 'evidence.md'
    draft.write_text('# Historic upgrade evidence\n\nRetain this exact edition.\n', encoding='utf-8')
    result = cli(binary, workspace, 'place', instance, draft, '--to', 'knowledge/concepts/evidence.md',
                 '--role', 'concepts', '--type', 'code-process.concept@0.2.0', '--map-revision', 1, cwd=cwd)
    return f"{result['id']}@{result['version']}"


def adopt(binary, workspace, cwd):
    old_database = db_path(workspace)
    old_bytes = old_database.read_bytes()
    inspection = cli(binary, workspace, 'workspace', 'inspect', cwd=cwd)
    assert inspection['status'] == 'legacy' and inspection['runtime_version'] == '0.2.1'
    schema = inspection['schema_digest']
    cli(binary, workspace, 'workspace', 'adopt', '--expected-schema', '0' * 64, cwd=cwd,
        error='stale_workspace_schema')
    assert old_database.read_bytes() == old_bytes
    assert not (old_database.parent / 'backups').exists()
    applied = cli(binary, workspace, 'workspace', 'adopt', '--expected-schema', schema, cwd=cwd)
    backup = Path(applied['backup_path'])
    assert applied['adopted'] and backup.parent == old_database.parent / 'backups'
    assert digest(backup) == applied['backup_digest']
    repeated = cli(binary, workspace, 'workspace', 'adopt', '--expected-schema', schema, cwd=cwd)
    assert not repeated['adopted'] and repeated['backup_path'] == str(backup)
    assert repeated['backup_digest'] == applied['backup_digest']
    assert set(backup.parent.iterdir()) == {backup}
    with closing(sqlite3.connect(backup.as_uri() + '?mode=ro', uri=True)) as snapshot:
        assert snapshot.execute('PRAGMA integrity_check').fetchone() == ('ok',)
        assert snapshot.execute('PRAGMA user_version').fetchone() == (0,)
        assert snapshot.execute('SELECT COUNT(*) FROM instances').fetchone()[0] >= 1
    assert cli(binary, workspace, 'workspace', 'inspect', cwd=cwd)['status'] == 'current'
    return backup


def select_runtime(entry, candidate, workspace, cwd):
    observed = cli(candidate, workspace, 'workspace', 'inspect', cwd=cwd)
    if observed['status'] in {'current', 'legacy'}:
        staged = entry.with_name('flowkit-next')
        staged.symlink_to(candidate)
        staged.replace(entry)
    return observed


def check_failed_health(old, current, entry, work, cwd, *, expected_runtime):
    # Rehearse a failed health check on a copy reporting a future, unsupported format.
    incompatible = work / 'future'
    cli(current, incompatible, 'init', incompatible, cwd=cwd)
    with closing(sqlite3.connect(db_path(incompatible))) as db:
        db.execute('PRAGMA user_version=65535')
    before = db_path(incompatible).read_bytes()
    observed = select_runtime(entry, current, incompatible, cwd)
    assert observed['status'] == 'future'
    cli(current, incompatible, 'workspace', 'sync', cwd=cwd, error='unsupported_workspace_format')
    assert db_path(incompatible).read_bytes() == before
    assert entry.readlink() == old
    prior_path = os.pathsep.join((str(entry.parent), os.environ['PATH']))
    probe = invoke(['flowkit', '--version'], cwd=cwd, env={**os.environ, 'PATH': prior_path})
    assert probe.returncode == 0 and probe.stdout.decode().strip() == f'FlowKit {expected_runtime}'


def run_rollout(old_wheel, new_wheel, previous_extension, next_extension):
    work = Path(tempfile.mkdtemp(prefix='flowkit-runtime-rollout-'))
    cwd = work / 'outside all checkouts'
    cwd.mkdir()
    print(f'Evidence directory: {work}', flush=True)
    old, old_version = install_tool(work / 'previous tool', old_wheel, cwd)
    current, new_version = install_tool(work / 'candidate tool', new_wheel, cwd)
    assert (old_version, new_version) == ('0.2.0', '0.2.1')
    for binary, wheel in ((old, old_wheel), (current, new_wheel)):
        print(f'{binary}: {wheel.name} sha256={digest(wheel)}', flush=True)

    authoring = work / 'authoring-workspace'
    project = set_project(old, authoring, previous_extension, 'code-authoring', cwd, initialize=True)
    reference = published_note(old, authoring, 'code-authoring', cwd)
    opening = cli(old, authoring, 'session', 'open', 'code-authoring', '--context', cwd=cwd)
    running = discussion(old, authoring, 'code-authoring', cwd, 'active-before-cli-replacement')
    assert running['status'] == 'open'
    old_work = cli(old, authoring, 'work', 'show', 'code-authoring', running['work'], cwd=cwd)
    old_read = cli(old, authoring, 'read', 'code-authoring', reference, cwd=cwd)
    old_plan = cli(old, authoring, 'roadmap', 'show', 'code-authoring', 'talk', cwd=cwd)
    initial = project_files(project)

    entry = work / 'selected bin/flowkit'
    entry.parent.mkdir()
    entry.symlink_to(old)
    check_failed_health(old, current, entry, work, cwd, expected_runtime=old_version)
    legacy = cli(current, authoring, 'workspace', 'inspect', cwd=cwd)
    assert legacy['status'] == 'legacy' and not legacy['pending_paths']
    assert cli(current, authoring, 'work', 'show', 'code-authoring', running['work'], cwd=cwd) == old_work
    cli(current, authoring, 'work', 'begin', 'code-authoring', running['work'], '--revision', 2, cwd=cwd,
        error='workspace_adoption_required')

    assert select_runtime(entry, current, authoring, cwd) == legacy
    activated_path = os.pathsep.join((str(entry.parent), os.environ['PATH']))
    assert Path(shutil.which('flowkit', path=activated_path)) == entry and entry.readlink() == current
    activated = invoke(['flowkit', '--version'], cwd=cwd, env={**os.environ, 'PATH': activated_path})
    assert activated.returncode == 0 and activated.stdout.decode().strip() == 'FlowKit 0.2.1'
    backup = adopt(current, authoring, cwd)
    assert project_files(project) == initial
    assert cli(current, authoring, 'read', 'code-authoring', reference, cwd=cwd) == old_read
    assert cli(current, authoring, 'roadmap', 'show', 'code-authoring', 'talk', cwd=cwd) == old_plan
    report = cwd / 'preserved-report.md'
    cli(current, authoring, 'diagnostic', 'report', opening['session'], '--output', report, cwd=cwd)
    assert b'code-authoring' in report.read_bytes()

    # The backup is checked by the real old executable before mutating trial project files.
    recovery = work / 'saved legacy database'
    db_path(recovery).parent.mkdir(parents=True)
    shutil.copy2(backup, db_path(recovery))
    assert cli(old, recovery, 'work', 'show', 'code-authoring', running['work'], cwd=cwd) == old_work
    progressed = cli(current, authoring, 'work', 'begin', 'code-authoring', running['work'],
                     '--revision', 2, cwd=cwd)
    assert progressed['status'] == 'exploring' and progressed['revision'] == 3

    peer = work / 'independent legacy workspace'
    peer_project = set_project(old, peer, previous_extension, 'code-authoring', cwd, initialize=True)
    before_peer = project_files(peer_project)
    assert cli(current, peer, 'workspace', 'inspect', cwd=cwd)['status'] == 'legacy'

    authoring_wrapper = project / '.agents/skills/flowkit/SKILL.md'
    old_wrapper = authoring_wrapper.read_bytes()
    cli(current, authoring, 'install', '--bundled', 'core@0.2.1', cwd=cwd)
    assert authoring_wrapper.read_bytes() == old_wrapper
    cli(current, authoring, 'install', next_extension, cwd=cwd)
    options = ('--from', 'code-process@0.2.0', '--to', 'code-process@0.2.1', '--instance', 'code-authoring')
    blocked = cli(current, authoring, 'upgrade', 'preview', *options, cwd=cwd)
    assert not blocked['applicable']
    assert any(item.get('work') == running['work'] for item in blocked['blockers'])

    rollout = work / 'disposable flowkit workspace'
    target = set_project(current, rollout, previous_extension, 'flowkit-trial', cwd, initialize=True)
    safe_peer = set_project(current, rollout, previous_extension, 'same-workspace-peer', cwd)
    exact = published_note(current, rollout, 'flowkit-trial', cwd)
    peer_before = project_files(safe_peer)

    # The old extension is still the target's primary package. Old core is a transitive
    # dependency, and the explicit native binding is the only one moving to new core.
    wrapper = target / '.agents/skills/flowkit/SKILL.md'
    assert b'pkg:core@0.2.0' in wrapper.read_bytes()
    core_transition = ('--from', 'core@0.2.0', '--to', 'core@0.2.1', '--instance', 'flowkit-trial')
    core_plan = cli(current, rollout, 'upgrade', 'preview', *core_transition, cwd=cwd)
    assert core_plan['applicable'], core_plan
    cli(current, rollout, 'upgrade', 'apply', *core_transition, '--expected-plan', core_plan['plan_digest'], cwd=cwd)
    assert b'pkg:core@0.2.1' in wrapper.read_bytes()
    assert 'code-process@0.2.0' in (target / 'instance.yaml').read_text()
    assert cli(current, rollout, 'read', 'flowkit-trial', exact, cwd=cwd)['title'] == 'Historic upgrade evidence'

    cli(current, rollout, 'install', next_extension, cwd=cwd)
    upgrade = ('--from', 'code-process@0.2.0', '--to', 'code-process@0.2.1', '--instance', 'flowkit-trial')
    start = perf_counter()
    plan = cli(current, rollout, 'upgrade', 'preview', *upgrade, cwd=cwd)
    first_preview = perf_counter() - start
    assert plan['applicable'], plan
    start = perf_counter()
    repeated = cli(current, rollout, 'upgrade', 'preview', *upgrade, cwd=cwd)
    repeated_preview = perf_counter() - start
    assert repeated['plan_digest'] == plan['plan_digest']
    state_before = project_files(target)
    apply = ('upgrade', 'apply', *upgrade, '--expected-plan', plan['plan_digest'],
             '--request-id', 'checked-code-process-release')
    start = perf_counter()
    result = cli(current, rollout, *apply, cwd=cwd)
    first_apply = perf_counter() - start
    start = perf_counter()
    replayed = cli(current, rollout, *apply, cwd=cwd)
    replay_apply = perf_counter() - start
    assert replayed == result
    print(f'Package upgrade CLI elapsed, preview first/repeat: {first_preview:.3f}s/{repeated_preview:.3f}s; '
          f'apply first/replay: {first_apply:.3f}s/{replay_apply:.3f}s', flush=True)
    assert result['receipt_id']
    assert set(project_files(target)) == set(state_before)
    assert cli(current, rollout, 'read', 'flowkit-trial', exact, cwd=cwd)['title'] == 'Historic upgrade evidence'
    registered = {item['id']: item['package'] for item in cli(current, rollout, 'instances', cwd=cwd)['instances']}
    assert registered == {'flowkit-trial': 'code-process@0.2.1', 'same-workspace-peer': 'code-process@0.2.0'}
    assert cli(current, rollout, 'context', 'flowkit-trial', cwd=cwd)['text']
    assert project_files(safe_peer) == peer_before
    assert project_files(peer_project) == before_peer
    assert cli(current, peer, 'workspace', 'inspect', cwd=cwd)['status'] == 'legacy'

    next_current = discussion(current, rollout, 'flowkit-trial', cwd, 'assignment-after-upgrade')
    assert next_current['skill']['package'] == 'code-process@0.2.1'
    suite = invoke([sys.executable, '-m', 'unittest', 'discover', '-s', next_extension.parent / 'tests',
                    '-p', 'test_*.py'], cwd=cwd, env={**os.environ, 'FLOWKIT_BIN': str(current)})
    assert suite.returncode == 0, suite.stdout.decode() + suite.stderr.decode()
    assert 'Ran 0 tests' not in suite.stderr.decode(), suite.stderr.decode()
    print(suite.stderr.decode().strip())
    print(f'PASS: exact tool switch and failed health fallback, legacy backup {backup}, '
          f'independent project routing, new code-process receipt {result["receipt_id"]}')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    for argument in ('old_wheel', 'new_wheel', 'previous_extension', 'next_extension'):
        parser.add_argument(argument, type=lambda value: Path(value).resolve(strict=True))
    paths = parser.parse_args()
    run_rollout(paths.old_wheel, paths.new_wheel, paths.previous_extension, paths.next_extension)
