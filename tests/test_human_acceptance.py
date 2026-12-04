"""Exact-edition human acceptance uses ordinary material publication, not authentication."""
from pathlib import Path
import shutil

import pytest
import yaml

from flowkit.runtime.cli import execute
from flowkit.runtime.database import Database
from flowkit.runtime.materials import import_materials
from flowkit.runtime.registry import Registry
from flowkit.runtime.state import Snapshot


FIXTURE = Path(__file__).parent / 'fixtures' / 'human-acceptance'
NOTE = 'core.note@0.3.3'
OLD = 'core.note@0.3.0'
MISSING = object()


def exact(record):
    return f"{record['id']}@{record['version']}"


def write_yaml(path, value):
    path.write_text(yaml.safe_dump(value, sort_keys=False), encoding='utf-8')


class Workspace:
    def __init__(self, root):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        assert self.result('init', root)['core'] == 'core@0.3.3'
        self.projects = {}

    def run(self, *args):
        return execute('flowkit', ('--workspace', str(self.root), *map(str, args)), format='yaml')

    def result(self, *args):
        execution = self.run(*args)
        assert execution.exit_code == 0, execution.envelope
        return execution.envelope['result']

    def project(self, name='example', *, extra_type=None):
        path = self.root / f'project-{name}'
        shutil.copytree(FIXTURE, path)
        config = yaml.safe_load((path / 'instance.yaml').read_text())
        config['id'] = name
        if extra_type:
            config['dependencies'] = ['acceptance-domain@1.0.0']
            config['resources']['roles']['notes']['types'][extra_type] = {}
        write_yaml(path / 'instance.yaml', config)
        self.result('register', path)
        self.projects[name] = path
        return path

    def revision(self, project='example'):
        return yaml.safe_load((self.projects[project] / 'map.yaml').read_text())['revision']

    def draft_args(self, flag=MISSING, *, prior=None, type=NOTE, path='notes/note.md',
                   project='example', extra=None, body='A complete statement.'):
        header = {'type': type, 'relations': []}
        if flag is not MISSING:
            header['human_accepted'] = flag
        if prior:
            header.update(id=prior['id'], based_on=prior['version'])
        header.update(extra or {})
        draft = self.root / 'draft.md'
        draft.write_text(f'---\n{yaml.safe_dump(header)}---\n\n# Evidence\n\n{body}\n')
        return ('place', project, draft, '--to', path, '--role', 'notes', '--type', type,
                '--map-revision', self.revision(project))

    def publish(self, flag=MISSING, **kwargs):
        return self.result(*self.draft_args(flag, **kwargs))

    def read(self, record, project='example'):
        return self.result('read', project, exact(record))


@pytest.fixture
def workspace(tmp_path):
    workspace = Workspace(tmp_path / 'workspace')
    workspace.project()
    return workspace


def test_flag_is_explicit_and_never_automatically_inherited(workspace):
    original = workspace.publish(False)
    original_read = workspace.read(original)
    assert original_read['header']['human_accepted'] is False
    accepted = workspace.publish(True, prior=original)
    accepted_read = workspace.read(accepted)
    assert accepted_read['header']['human_accepted'] is True
    revised = workspace.publish(prior=accepted, body='A changed statement.')
    assert revised['version'] == 3 and revised['id'] == original['id']
    assert 'human_accepted' not in workspace.read(revised)['header']
    for record, previous in ((original, original_read), (accepted, accepted_read)):
        current = workspace.read(record)
        assert current['markdown'] == previous['markdown']
        assert current['digest'] == previous['digest']

    # Stale edits cannot silently replace the accepted or current edition.
    before = (workspace.projects['example'] / 'map.yaml').read_bytes()
    execution = workspace.run(*workspace.draft_args(False, prior=accepted))
    assert execution.exit_code == 1
    assert execution.envelope['error']['code'] == 'stale_revision'
    assert (workspace.projects['example'] / 'map.yaml').read_bytes() == before


@pytest.mark.parametrize('bad', ['true', 'false', 0, 1, None, [], {}])
def test_invalid_boolean_is_rejected_without_writes(workspace, bad):
    original = workspace.publish(True)
    project = workspace.projects['example']
    before = {path: path.read_bytes() for path in project.rglob('*') if path.is_file()}
    archive_before = {path: path.read_bytes() for path in (workspace.root / 'archive').rglob('*.md')}
    execution = workspace.run(*workspace.draft_args(bad, prior=original))
    assert execution.exit_code == 1, execution.envelope
    assert execution.envelope['error']['code'] == 'invalid_material'
    assert before == {path: path.read_bytes() for path in project.rglob('*') if path.is_file()}
    assert {path: path.read_bytes() for path in (workspace.root / 'archive').rglob('*.md')} == archive_before


def test_old_types_stay_unchanged_and_unknown_fields_still_fail(workspace):
    old = workspace.publish(type=OLD, path='notes/old.md')
    assert 'human_accepted' not in workspace.read(old)['header']
    before = workspace.revision()
    for flag in (False, True):
        execution = workspace.run(*workspace.draft_args(flag, type=OLD, prior=old, path='notes/old.md'))
        assert execution.exit_code == 1
        assert execution.envelope['error']['code'] == 'schema_validation'
    execution = workspace.run(*workspace.draft_args(extra={'unexpected': False}))
    assert execution.exit_code == 1
    assert execution.envelope['error']['code'] == 'invalid_material'
    assert workspace.revision() == before
    # Merely selecting a new core does not permit silently retyping an old ID.
    execution = workspace.run(*workspace.draft_args(False, prior=old, path='notes/old.md'))
    assert execution.exit_code == 1
    assert execution.envelope['error']['code'] == 'material_type_changed'


def test_move_preserves_acceptance_and_rename_resets_it(workspace):
    accepted = workspace.publish(True)
    before = workspace.read(accepted)
    moved = workspace.result('material', 'move', 'example', exact(accepted), '--to', 'notes/moved.md',
                             '--role', 'notes', '--map-revision', workspace.revision())
    assert moved['version'] == accepted['version']
    assert moved['digest'] == accepted['digest']
    assert workspace.read(moved)['markdown'] == before['markdown']
    renamed = workspace.result('material', 'rename', 'example', exact(moved), '--title', 'Changed title',
                               '--map-revision', workspace.revision())
    assert renamed['version'] == accepted['version'] + 1
    assert workspace.read(renamed)['header']['human_accepted'] is False
    assert workspace.read(accepted)['header']['human_accepted'] is True
    old = workspace.publish(type=OLD, path='notes/old.md')
    old_renamed = workspace.result('material', 'rename', 'example', exact(old), '--title', 'Old type title',
                                   '--map-revision', workspace.revision())
    assert 'human_accepted' not in workspace.read(old_renamed)['header']


def test_restore_preserves_mixed_history_bytes(workspace, tmp_path):
    old = workspace.publish(type=OLD, path='notes/old.md')
    false = workspace.publish(False)
    true = workspace.publish(True, prior=false)
    absent = workspace.publish(prior=true)
    originals = {exact(record): workspace.read(record) for record in (old, false, true, absent)}
    restored = Workspace(tmp_path / 'restored')
    project = restored.root / 'project-example'
    shutil.copytree(workspace.projects['example'], project)
    restored.projects['example'] = project
    restored.result('register', project)
    shutil.copytree(workspace.root / 'archive', restored.root / 'archive')
    before = (project / 'map.yaml').read_bytes()
    restored.result('material', 'restore', 'example', '--archive', restored.root / 'archive',
                    '--map-revision', restored.revision(), '--include-ref', exact(true),
                    '--include-ref', exact(false))
    assert (project / 'map.yaml').read_bytes() == before
    imported = Workspace(tmp_path / 'imported')
    imported.project()
    import_versions(workspace, imported, 'example')
    for recipient in (restored, imported):
        for record in (old, false, true, absent):
            actual = recipient.read(record)
            expected = originals[exact(record)]
            assert actual['header'] == expected['header']
            assert actual['markdown'] == expected['markdown']
            assert actual['digest'] == expected['digest']


def test_new_release_delivers_complete_skills_and_static_example(workspace):
    workspace.project('another-name')
    for project in ('example', 'another-name'):
        entry = workspace.result('session', 'open', project, '--context')
        assert 'human_accepted' in entry['text']
        for skill in ('flowkit', 'create-extension'):
            instruction = workspace.result('skill', 'instructions', project, skill)
            assert 'human_accepted' in instruction['text']
        ctx = workspace.result('placement', 'context', project, '--role', 'notes', '--type', NOTE)
        assert 'human_accepted' in ctx['instructions']
        result = workspace.result('place', project, workspace.projects[project] / 'draft.md',
                                  '--to', 'notes/static.md', '--role', 'notes', '--type', NOTE,
                                  '--map-revision', ctx['map_revision'])
        assert workspace.read(result, project)['header']['human_accepted'] is False


def install_domain(workspace, *, open_schema=False):
    package = workspace.root / 'domain-package'
    package.mkdir()
    write_yaml(package / 'extension.yaml', {
        'id': 'acceptance-domain', 'version': '1.0.0',
        'dependencies': ['core@0.3.0' if open_schema else 'core@0.3.3'],
        'ontology': 'ontology.yaml',
    })
    type = 'acceptance-domain.contract@1.0.0'
    write_yaml(package / 'ontology.yaml', {'types': {type: {
        'description': 'Contract with optional human acceptance.', 'format': 'markdown-frontmatter',
        'instructions': {'text': 'State the obligation and use explicit human acceptance only.'},
        'schema': {'type': 'object'} if open_schema else {'allOf': [
            {'$ref': 'pkg:core@0.3.3/ontology/definitions.yaml#/schemas/material_envelope'},
            {'properties': {'type': {'const': type}}},
        ]},
    }}})
    workspace.result('install', package)
    workspace.project('domain', extra_type=type)
    return type


def import_versions(source, recipient, project):
    source_db, destination_db = Database(source.root), Database(recipient.root)
    try:
        with source_db.transaction(write=False), destination_db.transaction(write=True):
            import_materials(Snapshot(Registry(destination_db)), project,
                             Snapshot(Registry(source_db)), project,
                             expected_map_revision=recipient.revision(project))
    finally:
        source_db.close()
        destination_db.close()


def test_domain_type_can_reuse_new_envelope(workspace):
    type = install_domain(workspace)
    result = workspace.publish(True, type=type, project='domain')
    assert workspace.read(result, 'domain')['header']['human_accepted'] is True
    execution = workspace.run(*workspace.draft_args('true', type=type, project='domain', prior=result))
    assert execution.exit_code == 1
    assert execution.envelope['error']['code'] == 'invalid_material'


def test_open_schema_cannot_bypass_new_publication_boolean_check(workspace):
    type = install_domain(workspace, open_schema=True)
    for bad in ('true', 'false', 0, 1, None, [], {}):
        before = workspace.revision('domain')
        execution = workspace.run(*workspace.draft_args(bad, type=type, project='domain'))
        assert execution.exit_code == 1
        assert execution.envelope['error']['code'] == 'invalid_material'
        assert workspace.revision('domain') == before
        assert not (workspace.projects['domain'] / 'notes/note.md').exists()
    false = workspace.publish(False, type=type, project='domain')
    true = workspace.publish(True, type=type, project='domain', prior=false)
    assert workspace.read(true, 'domain')['header']['human_accepted'] is True


def test_historical_open_schema_values_remain_readable_restorable_and_importable(workspace, tmp_path):
    type = install_domain(workspace, open_schema=True)
    project = workspace.projects['domain']
    # Simulate a historical published snapshot, not a new draft publication.
    header = {'id': 'ce1e526a-e203-4379-8c39-084675b83cc4', 'version': 1,
              'type': type, 'relations': [], 'human_accepted': 'historical domain value'}
    raw = f'---\n{yaml.safe_dump(header)}---\n\n# Historical open-schema snapshot\n'
    current = project / 'notes/legacy.md'
    current.parent.mkdir()
    current.write_text(raw)
    archive = workspace.root / 'historical-archive'
    archived = archive / header['id'] / 'v1/legacy.md'
    archived.parent.mkdir(parents=True)
    archived.write_text(raw)
    write_yaml(project / 'map.yaml', {'format_version': 1, 'revision': 1, 'files': [
        {'path': 'notes/legacy.md', 'role': 'notes',
         'note': {key: header[key] for key in ('id', 'version', 'type')}},
    ]})
    workspace.result('material', 'restore', 'domain', '--archive', archive, '--map-revision', '1')
    restored = workspace.read(header, 'domain')
    assert restored['markdown'] == raw
    imported = Workspace(tmp_path / 'imported-open-schema')
    install_domain(imported, open_schema=True)
    import_versions(workspace, imported, 'domain')
    actual = imported.read(header, 'domain')
    assert actual['header'] == header
    assert actual['markdown'] == raw
    assert actual['digest'] == restored['digest']
    execution = workspace.run(*workspace.draft_args(header['human_accepted'], type=type,
                               project='domain', path='notes/legacy.md', prior=header))
    assert execution.exit_code == 1
    assert execution.envelope['error']['code'] == 'invalid_material'
