"""Public CLI checks for confirmed upgrades across existing project files."""

import re
import shlex
import sqlite3
import subprocess
import sys

import pytest
import yaml

from test_v2_restore_cli import Checkout, NOTE, exact, publish, write_yaml


OLD = 'recording@1.0.0'
NEW = 'recording@1.1.0'
WRAPPER = '.agents/skills/record/SKILL.md'


@pytest.fixture(scope='module')
def releases(tmp_path_factory):
    base = tmp_path_factory.mktemp('upgrade-releases')
    roots = []
    for version, label in (('1.0.0', 'old'), ('1.1.0', 'new')):
        package = base / label
        package.mkdir()
        roots.append(package)
        write_yaml(package / 'extension.yaml', {
            'id': 'recording', 'version': version, 'process': 'process.yaml',
            'dependencies': ['core@0.2.0'],
            'context': {'views': {'entry': {
                'assembly': ['ancestors', 'guide'],
                'ancestors': {'include': 'space:/ancestors'},
                'guide': {'file': 'Guide.md'},
            }}},
        })
        write_yaml(package / 'process.yaml', {
            'workflows': {'record': 'workflow.yaml'},
            'skills': {'verify': {'source': 'Verify.md', 'views': {
                'header': {'text': 'Verify'}, 'brief': {'text': 'Verify answer.'}, 'full': {'file': 'Guide.md'},
            }}, 'record': {'source': 'Record.md', 'views': {
                'header': {'file': 'skill:/source#/frontmatter/name'},
                'brief': {'text': 'Record an answer to the assigned question.'},
                'full': {'file': 'skill:/source#/body'},
            }}},
        })
        write_yaml(package / 'workflow.yaml', {
            'id': 'record', 'initial': 'ready', 'skills': ['record'],
            'transitions': {
                'begin': {'operation': 'work.begin', 'from': 'ready', 'to': 'running',
                          'effects': {'revision': 'increment'}},
                'finish': {'operation': 'work.finish', 'from': 'running', 'to': 'done',
                           'requires': ['argument.result.answer == state.work.input.question'],
                           'effects': {'work.result': 'argument.result', 'revision': 'increment'}},
            },
        })
        (package / 'Guide.md').write_text(f'{label} version entry\n', encoding='utf-8')
        (package / 'Verify.md').write_text('---\nname: verify\ndescription: Check answer.\n---\n\nCheck.', encoding='utf-8')
        (package / 'Record.md').write_text(
            f'---\nname: record\ndescription: Record a reply in the {label} process.\n---\n\n'
            f'{label} version work instructions\n', encoding='utf-8',
        )
    return roots


def create_workspace(base, releases):
    base.mkdir()
    checkout = Checkout(base)
    assert checkout.cli('init', base)['core'] == 'core@0.4.0'
    for folder in releases:
        checkout.cli('install', folder)
    return checkout


def register(checkout, instance, *, parent=None, own_native=True, **extra):
    project = checkout.root / instance
    project.mkdir()
    (project / 'work').mkdir()
    (project / 'work/answer.yaml').write_bytes(b'revision: 1\r\nwork: null\r\n')
    write_yaml(project / 'questions.yaml', {'revision': 1, 'order': [], 'items': {}})
    write_yaml(project / 'map.yaml', {'format_version': 1, 'revision': 1, 'files': []})
    (project / 'AGENTS.md').write_text('Local rules owned by the project.\n', encoding='utf-8')
    config = {
        'id': instance, 'extension': OLD,
        'context': {'views': {'entry': {'include': f'pkg:{OLD}/extension.yaml#/context/views/entry'}}},
        'resources': {
            'states': {'answer': {'type': 'answer', 'path': 'work/answer.yaml', 'workflows': ['record']}},
            'roadmaps': {'questions': {'path': 'questions.yaml'}},
            'material_map': 'map.yaml',
            'roles': {'notes': {'directory': 'notes', 'types': {NOTE: {}}}},
        },
        **extra,
    }
    if parent:
        config['parent'] = parent
    if own_native:
        config['native_skills'] = {'entries': {'record': {'package': OLD, 'skill': 'record'}}}
    write_yaml(project / 'instance.yaml', config)
    checkout.cli('register', project)
    return project


@pytest.fixture
def projects(tmp_path, releases):
    checkout = create_workspace(tmp_path / 'workspace', releases)
    register(checkout, 'root', own_native=False, space={'skills': {'record': 'record'}})
    for name in ('left', 'right', 'quiet'):
        register(checkout, name, parent='root')
    return checkout


def plan_options(*ids, candidate=None):
    selectors = tuple(arg for id in ids for arg in ('--instance', id))
    explicit = ('--candidate', f'{candidate[0]}={candidate[1]}') if candidate else ()
    return ('--from', OLD, '--to', NEW, *selectors, *explicit)


def apply_plan(checkout, plan, options, *session_flags, error=None):
    return checkout.cli('upgrade', 'apply', *options, '--expected-plan', plan['plan_digest'],
                        *session_flags, error=error)


def project_files(checkout):
    return {path: path.read_bytes() for name in ('left', 'right', 'quiet')
            for path in (checkout.root / name).rglob('*') if path.is_file()}


def begin(checkout, target, *, source=None, skill='record'):
    assignment = checkout.root / 'assignment.yaml'
    write_yaml(assignment, {'question': 'Which input was preserved?'})
    options = ('--project', source) if source else ()
    checkout.cli('work', 'create', target, '--workflow', 'record', '--skill', skill, '--id', 'question-1',
                 '--state', 'answer', '--revision', 1, '--input-file', assignment, *options)
    return checkout.cli('work', 'begin', target, 'question-1', '--revision', 2)


def test_upgrade_keeps_the_provider_of_a_pinned_placement_template(tmp_path, releases):
    checkout = create_workspace(tmp_path / 'workspace', releases)
    template = f'pkg:{OLD}/Guide.md'
    project = register(checkout, 'pinned', own_native=False, resources={
        'material_map': 'map.yaml',
        'roles': {'notes': {'directory': 'notes', 'types': {NOTE: {'template': template}}}},
    })
    options = plan_options('pinned')
    preview = checkout.cli('upgrade', 'preview', *options)
    assert preview['applicable'], preview['blockers']
    apply_plan(checkout, preview, options)
    manifest = yaml.safe_load((project / 'instance.yaml').read_text())
    assert manifest['extension'] == NEW
    assert OLD in manifest['dependencies']
    assert manifest['resources']['roles']['notes']['types'][NOTE]['template'] == template


def test_confirmed_upgrade_and_receipt_rollback_preserve_other_workspaces(projects, tmp_path, releases):
    checkout = projects
    peer = create_workspace(tmp_path / 'independent', releases)
    independent = register(peer, 'left')
    (independent / WRAPPER).write_text('Independent local override.\n', encoding='utf-8')
    peer_manifest = (independent / 'instance.yaml').read_bytes()

    note = publish(checkout, 'left', 'notes/evidence.md', 'Exact evidence before the upgrade')
    reference = exact(note)
    old_note = checkout.cli('read', 'left', reference)
    left = checkout.root / 'left'
    right = checkout.root / 'right'
    before = project_files(checkout)
    altered = (right / 'instance.yaml').read_bytes().replace(OLD.encode(), NEW.encode())
    candidate = checkout.root / 'right-candidate.yaml'
    supplied_bytes = b'# Explicitly reviewed candidate for right.\n' + altered
    candidate.write_bytes(supplied_bytes)
    options = plan_options('left', 'right', candidate=('right', candidate))
    session = checkout.cli('session', 'open', 'root')['session']
    assert 'old version entry' in checkout.cli('context', 'left')['text']
    plan = checkout.cli('upgrade', 'preview', *options)
    assert plan['applicable'] and plan['plan_digest'] == checkout.cli('upgrade', 'preview', *options)['plan_digest']
    assert project_files(checkout) == before

    peer_options = plan_options('left')
    peer_plan = peer.cli('upgrade', 'preview', *peer_options)
    assert not peer_plan['applicable'] and WRAPPER in str(peer_plan['blockers'])

    flags = ('--session', session, '--request-id', 'replace-packages')
    receipt = apply_plan(checkout, plan, options, *flags)
    assert receipt['receipt_id']
    assert apply_plan(checkout, plan, options, *flags) == receipt
    assert (right / 'instance.yaml').read_bytes() == supplied_bytes
    assert NEW.encode() in (left / WRAPPER).read_bytes() and 'new version entry' in checkout.cli('context', 'left')['text']
    assert checkout.cli('read', 'left', reference) == old_note
    allowed = {left / 'instance.yaml', left / WRAPPER, right / 'instance.yaml', right / WRAPPER}
    after = project_files(checkout)
    assert {path for path in before if before[path] != after[path]} == allowed
    assert (independent / 'instance.yaml').read_bytes() == peer_manifest
    assert (independent / WRAPPER).read_text() == 'Independent local override.\n'

    rollback = ('--rollback', receipt['receipt_id'])
    inverse = checkout.cli('upgrade', 'preview', *rollback)
    assert inverse['applicable']
    returned = apply_plan(checkout, inverse, rollback, '--session', session)
    assert returned['receipt_id'] != receipt['receipt_id']
    assert project_files(checkout) == before
    assert checkout.cli('read', 'left', reference) == old_note
    report = checkout.root / 'upgrade-report.md'
    checkout.cli('diagnostic', 'report', session, '--output', report)
    history = report.read_bytes()
    outline = history.split(b'```text\n', 1)[1].split(b'\n```', 1)[0]
    assert supplied_bytes in history
    assert outline.count(b'flowkit --format yaml upgrade apply ') == 3
    assert b'[Replay of command 2](#call-2)' in history
    assert all(result['receipt_id'].encode() in history for result in (receipt, returned))


def test_changed_candidate_or_native_file_rejects_the_whole_selection(projects):
    checkout = projects
    candidate = checkout.root / 'candidate.yaml'
    path = checkout.root / 'right/instance.yaml'
    candidate.write_bytes(path.read_bytes().replace(OLD.encode(), NEW.encode()))
    options = plan_options('left', 'right', candidate=('right', candidate))
    verified = checkout.cli('upgrade', 'preview', *options)
    assert verified['applicable']
    before = project_files(checkout)
    candidate.write_bytes(candidate.read_bytes() + b'# Later review comment.\n')
    apply_plan(checkout, verified, options, error='stale_upgrade_plan')
    assert project_files(checkout) == before
    fresh = checkout.cli('upgrade', 'preview', *options)
    assert fresh['applicable'] and fresh['plan_digest'] != verified['plan_digest']

    native = checkout.root / 'right' / WRAPPER
    native.write_bytes(b'Independent local instructions.\n')
    changed = project_files(checkout)
    apply_plan(checkout, fresh, options, error='stale_upgrade_plan')
    blocked = checkout.cli('upgrade', 'preview', *options)
    assert not blocked['applicable'] and WRAPPER in str(blocked['blockers'])
    assert project_files(checkout) == changed
    native.write_bytes(before[native])

    path.write_bytes(before[path] + b'# Local manifest edit after review.\n')
    changed = project_files(checkout)
    apply_plan(checkout, fresh, options, error='stale_upgrade_plan')
    assert project_files(checkout) == changed
    assert all(item['package'] == OLD for item in checkout.cli('instances')['instances'])
    path.write_bytes(before[path])

    receipt = apply_plan(checkout, fresh, options)
    begin(checkout, 'right')
    after = project_files(checkout)
    rollback = ('--rollback', receipt['receipt_id'])
    inverse = checkout.cli('upgrade', 'preview', *rollback)
    assert not inverse['applicable'] and any(item.get('work') == 'question-1' for item in inverse['blockers'])
    apply_plan(checkout, inverse, rollback, error='upgrade_blocked')
    assert project_files(checkout) == after


def test_scoped_bindings_upgrade_without_reassigning_open_work(tmp_path, releases):
    fk = create_workspace(tmp_path / 'workspace', releases)
    files = {'file': f'pkg:{OLD}/Guide.md'}
    project = register(fk, 'source', own_native=False, resources={'work_tree': 'work/tree.yaml'},
                       occurrences={'record': {'instructions': files, 'use': {'check': {
                           'target': 'verify', 'shared': dict(files), 'views': {'contract': dict(files)},
                       }}}})
    task = tmp_path / 'input.yaml'
    write_yaml(task, {'title': 'Evaluate the old version', 'current_state': 'Assigned', 'assignment': {
        'skill': 'record.check', 'inputs': {}, 'result': 'Verdict', 'return': 'Tell owner',
    }})
    fk.cli('work', 'create', 'source', '--id', 'test', '--input-file', task)
    options = plan_options('source')
    preview = fk.cli('upgrade', 'preview', *options)
    assert not preview['applicable']
    assert any(b.get('work') == 'test' and b['code'] == 'selection_changed' for b in preview['blockers'])
    fk.cli('work', 'cancel', 'source', 'test', '--note', 'Superseded')
    ready = fk.cli('upgrade', 'preview', *options)
    assert ready['applicable'], ready['blockers']
    apply_plan(fk, ready, options)
    assert (project / 'instance.yaml').read_text().count(f'pkg:{NEW}/Guide.md') == 3
    assert 'new version entry' in fk.cli('skill', 'view', 'source', 'record.check', 'contract')['text']


def test_upgrade_previews_the_handoff_even_when_the_selected_role_is_unchanged(tmp_path, releases):
    fk = create_workspace(tmp_path / 'workspace', releases)
    register(fk, 'lab', own_native=False)
    project = register(fk, 'source', own_native=False, resources={'work_tree': 'work/tree.yaml'},
                       connections={'external': 'lab'}, context={'views': {'handoff': {'text': 'In isolation'}}},
                       occurrences={'record': {'use': {'verify': {
                           'target': 'connection:external/verify', 'shared': {'include': 'context:project/handoff'},
                       }}}})
    task = tmp_path / 'assignment.yaml'
    write_yaml(task, {'title': 'Evaluate', 'current_state': 'Assigned', 'assignment': {
        'skill': 'record.verify', 'inputs': {}, 'result': 'Verdict', 'return': 'Tell owner',
    }})
    fk.cli('work', 'create', 'source', '--id', 'test', '--input-file', task)
    assert 'In isolation' in fk.cli('work', 'instructions', 'source', 'test')['text']
    assert fk.cli('upgrade', 'preview', *plan_options('source'))['applicable']
    manifest = yaml.safe_load((project / 'instance.yaml').read_bytes())
    del manifest['context']
    candidate = tmp_path / 'broken.yaml'
    write_yaml(candidate, {**manifest, 'extension': NEW})
    plan = fk.cli('upgrade', 'preview', *plan_options('source', candidate=('source', candidate)))
    assert not plan['applicable']
    assert any(b.get('work') == 'test' and 'handoff' in str(b) for b in plan['blockers'])


def test_nonterminal_work_blocks_only_when_its_effective_instructions_change(projects):
    checkout = projects
    begin(checkout, 'left')
    before = project_files(checkout)
    options = plan_options('left', 'right')
    blocked = checkout.cli('upgrade', 'preview', *options)
    assert not blocked['applicable']
    active = next(item for item in blocked['blockers'] if item.get('work') == 'question-1')
    assert active['instance'] == 'left' and active['status'] == 'running' and 'work show' in active['command']
    apply_plan(checkout, blocked, options, error='upgrade_blocked')
    assert project_files(checkout) == before

    # A work formed from right still uses the ancestor's exact package and unchanged instructions.
    begin(checkout, 'root', source='right', skill='root::record')
    instructions = checkout.cli('work', 'instructions', 'root', 'question-1')
    saved = checkout.cli('work', 'show', 'root', 'question-1')
    positive = plan_options('right')
    plan = checkout.cli('upgrade', 'preview', *positive)
    assert plan['applicable'], plan
    apply_plan(checkout, plan, positive)
    assert checkout.cli('work', 'instructions', 'root', 'question-1') == instructions
    assert checkout.cli('work', 'show', 'root', 'question-1') == saved
    assert 'old version work instructions' in checkout.cli('work', 'instructions', 'left', 'question-1')['text']
    result = checkout.root / 'result.yaml'
    write_yaml(result, {'answer': 'Which input was preserved?'})
    done = checkout.cli('work', 'finish', 'root', 'question-1', '--revision', 3, '--result-file', result)
    assert done['status'] == 'done' and done['revision'] == 4


def test_upgrade_only_retires_a_legacy_slot_after_exact_work_migration(projects):
    checkout = projects
    begin(checkout, 'left')
    project = checkout.root / 'left'
    manifest = project / 'instance.yaml'
    config = yaml.safe_load(manifest.read_bytes())
    config['resources']['work_tree'] = 'work/tree.yaml'
    registered = next(row for row in checkout.cli('instances')['instances'] if row['id'] == 'left')
    write_yaml(manifest, config)
    checkout.cli('register', project, '--expected-config', registered['config_digest'])
    candidate = checkout.root / 'left-candidate.yaml'
    replacement = yaml.safe_load(manifest.read_text().replace(OLD, NEW))
    del replacement['resources']['states']
    write_yaml(candidate, replacement)
    options = plan_options('left', candidate=('left', candidate))
    blocked = checkout.cli('upgrade', 'preview', *options)
    assert not blocked['applicable']
    assert any(blocker.get('work') == 'question-1' for blocker in blocked['blockers'])

    assert checkout.cli('work', 'migrate', 'left')['imported'] == ['question-1']
    legacy = project / 'work' / 'answer.yaml'
    exact_source = legacy.read_bytes()
    legacy.write_bytes(exact_source + b'\n# Source changed after import.\n')
    blocked = checkout.cli('upgrade', 'preview', *options)
    assert not blocked['applicable']
    assert any(blocker.get('work') == 'question-1' for blocker in blocked['blockers'])
    legacy.write_bytes(exact_source)

    replacement['resources']['work_tree'] = 'work/another-tree.yaml'
    write_yaml(candidate, replacement)
    blocked = checkout.cli('upgrade', 'preview', *options)
    assert not blocked['applicable']
    assert any(blocker.get('work') == 'question-1' for blocker in blocked['blockers'])
    replacement['resources']['work_tree'] = 'work/tree.yaml'
    write_yaml(candidate, replacement)

    plan = checkout.cli('upgrade', 'preview', *options)
    assert plan['applicable'], plan
    apply_plan(checkout, plan, options)
    assert checkout.cli('work', 'show', 'left', 'question-1')['status'] == 'in_progress'
    assert legacy.read_bytes() == exact_source


def test_inherited_native_projection_updates_enabled_descendant_only(tmp_path, releases):
    checkout = create_workspace(tmp_path / 'workspace', releases)
    root = register(checkout, 'root', own_native=False,
                    space={'native_skills': {'entries': {'record': {'package': OLD, 'skill': 'record'}}}})
    leaf = register(checkout, 'leaf', parent='root', own_native=False, dependencies=[NEW])
    excluded = register(checkout, 'excluded', parent='root', own_native=False,
                        native_skills={'entries': {'record': {'enabled': False}}})
    leaf_config = (leaf / 'instance.yaml').read_bytes()
    excluded_config = (excluded / 'instance.yaml').read_bytes()
    assert OLD.encode() in (leaf / WRAPPER).read_bytes() and not (excluded / WRAPPER).exists()
    options = plan_options('root')
    result = checkout.cli('upgrade', 'preview', *options)
    assert result['applicable']
    leaf_session = checkout.cli('session', 'open', 'leaf')['session']
    session = ('--session', leaf_session)
    refused = checkout.cli('upgrade', 'preview', *options, *session, error='session_scope')
    assert refused['instance'] == 'excluded'
    apply_plan(checkout, result, options, *session, error='session_scope')
    assert OLD.encode() in (leaf / WRAPPER).read_bytes() and not (excluded / WRAPPER).exists()
    apply_plan(checkout, result, options)
    assert NEW.encode() in (root / 'instance.yaml').read_bytes()
    assert NEW.encode() in (leaf / WRAPPER).read_bytes() and not (excluded / WRAPPER).exists()
    assert (leaf / 'instance.yaml').read_bytes() == leaf_config
    assert (excluded / 'instance.yaml').read_bytes() == excluded_config
    assert 'old version entry' in checkout.cli('context', 'leaf')['text']


def test_lost_upgrade_response_replays_same_receipt_after_projection_recovery(projects):
    checkout = projects
    options = plan_options('left', 'right')
    preview = checkout.cli('upgrade', 'preview', *options)
    assert preview['applicable']
    before = project_files(checkout)
    # Kill only the subprocess running apply, after its SQL transaction commits.
    entry = '''
import importlib
import os
import sys

from flowkit.runtime import cli
dispatch = importlib.import_module("flowkit.runtime.dispatch")
dispatch._materialize = lambda database, event: os._exit(73)
sys.exit(cli.main())
'''
    args = ('upgrade', 'apply', *options, '--expected-plan', preview['plan_digest'],
            '--request-id', 'recover-upgrade')
    process = subprocess.run([sys.executable, '-c', entry, '--workspace', str(checkout.root),
                              '--format', 'yaml', *args], cwd=checkout.root, capture_output=True, timeout=40)
    assert process.returncode == 73 and process.stdout == process.stderr == b''
    assert project_files(checkout) == before
    assert checkout.cli('workspace', 'inspect')['pending_paths']

    path = checkout.root / 'right/instance.yaml'
    local = before[path] + b'# External edit while awaiting projection.\n'
    path.write_bytes(local)
    checkout.cli('workspace', 'sync', error='publication_pending')
    assert path.read_bytes() == local
    path.write_bytes(before[path])
    assert checkout.cli('workspace', 'sync')['recovered'] > 0
    receipt = checkout.cli(*args)
    assert checkout.cli(*args)['receipt_id'] == receipt['receipt_id']
    assert checkout.cli('workspace', 'sync')['recovered'] == 0
    assert 'new version entry' in checkout.cli('context', 'left')['text']
    assert 'new version entry' in checkout.cli('context', 'right')['text']


def test_future_format_inspection_and_mutation_gate_are_read_only(tmp_path):
    checkout = Checkout(tmp_path)
    checkout.cli('init', tmp_path)
    info = checkout.cli('workspace', 'inspect')
    assert info['status'] == 'current'
    database = tmp_path / '.flowkit/v2/workspace.sqlite3'
    with sqlite3.connect(database) as db:
        db.execute(f"PRAGMA user_version={info['format_version'] + 100}")
    before = database.read_bytes()
    future = checkout.cli('workspace', 'inspect')
    assert future['status'] == 'future' and future['format_version'] == info['format_version'] + 100
    checkout.cli('workspace', 'adopt', '--expected-schema', future['schema_digest'], error='unsupported_workspace_format')
    checkout.cli('workspace', 'sync', error='unsupported_workspace_format')
    checkout.cli('init', tmp_path, error='unsupported_workspace_format')
    assert database.read_bytes() == before
    assert not (database.parent / 'backups').exists()


def test_default_markdown_uses_runnable_commands_for_native_update_and_rollback(tmp_path, releases):
    checkout = create_workspace(tmp_path / 'workspace with spaces', releases)
    project = register(checkout, 'one')
    native = project / WRAPPER
    options = plan_options('one')

    def snapshot():
        return {path.relative_to(project).as_posix(): path.read_bytes()
                for path in project.rglob('*') if path.is_file()}

    original = snapshot()

    def run(*arguments):
        response = subprocess.run([sys.executable, '-m', 'flowkit', *map(str, arguments)],
                                  cwd=tmp_path, capture_output=True, text=True, timeout=40)
        assert response.returncode == 0 and not response.stderr, (response.stdout, response.stderr)
        return response.stdout

    def follow(response, command):
        for token in re.findall(r'`([^`\n]+)`', response):
            if token.startswith('flowkit ') and f' upgrade {command} ' in token:
                executable, *arguments = shlex.split(token)
                assert executable == 'flowkit'
                return run(*arguments)
        pytest.fail(f'Response has no runnable upgrade {command} command')

    command = ('--workspace', checkout.root, 'upgrade', 'preview', *options)
    native.write_text('Locally edited instructions.\n', encoding='utf-8')
    refused = run(*command)
    assert '### Blockers' in refused and WRAPPER in refused
    assert ' upgrade apply ' not in refused
    assert native.read_text() == 'Locally edited instructions.\n'
    native.write_bytes(original[WRAPPER])

    preview = run(*command)
    assert 'Preview package update' in preview and f'update `one` · `{WRAPPER}`' in preview
    assert 'Changes saved' not in preview
    applied = follow(preview, 'apply')
    assert applied.startswith('Changes saved.\n')
    assert 'Applied package update' in applied and 'Receipt `' in applied and WRAPPER in applied
    assert NEW.encode() in native.read_bytes()

    inverse = follow(applied, 'preview')
    assert ' --rollback ' in inverse and WRAPPER in inverse
    reverted = follow(inverse, 'apply')
    assert 'Receipt `' in reverted and WRAPPER in reverted
    assert snapshot() == original
