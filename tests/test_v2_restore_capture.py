import pytest

from flowkit.runtime import journal
from flowkit.runtime.database import Database, digest
from flowkit.runtime.yamlio import dump

from test_v2_cli_journal import call, error, success, workspace, write


IDENTIFIER = '146cbee0-c194-4d02-8161-f73c7aa05b17'
FOREIGN = '748f8ae6-57f3-4ee9-975b-7ec4174d1fcd'
TYPE = 'core.note@0.2.0'


@pytest.fixture
def restore_inputs(workspace, tmp_path):
    location, project, _ = workspace
    header = {'id': IDENTIFIER, 'version': 1, 'type': TYPE, 'relations': []}
    raw = ('---\n' + dump(header) + '---\n\n# Original snapshot\n').replace('\n', '\r\n').encode()
    current = write(project, 'notes/current.md', raw)
    map_path = write(project, 'map.yaml', {'format_version': 1, 'revision': 7, 'files': [
        {'path': 'notes/current.md', 'role': 'notes', 'note': {k: v for k, v in header.items() if k != 'relations'}},
    ]})
    archive = tmp_path / 'external-archive'
    source = write(archive, f'{IDENTIFIER}/v1/original.md', raw)
    command = ('material', 'restore', 'example', '--archive', str(archive), '--map-revision', '7')
    return location, command, source, current, map_path


def test_restore_rolls_back_if_source_changes_after_preflight(restore_inputs, monkeypatch):
    location, command, source, current, map_path = restore_inputs
    session = success(call(location, 'session', 'open', 'example'))['session']
    raw = source.read_bytes()
    previous_prepare = journal.prepare_call

    def prepare(database, call_id, request, active_session):
        previous_prepare(database, call_id, request, active_session)
        if request.operation.name == 'material.restore':
            source.write_bytes(raw + b'External edit\r\n')

    monkeypatch.setattr(journal, 'prepare_call', prepare)
    result = call(location, *command, '--session', session)
    error(result, 'source_changed')
    error(call(location, 'read', 'example', IDENTIFIER + '@1'), 'material_missing')
    assert not (location / 'archive').exists()
    db = Database(location)
    try:
        _, calls = journal.history(db, session)
        entry = next(item for item in calls if item['id'] == result._call_id)
        manifest = {row['path']: row['digest'] for row in entry['prepared']['input_files']}
        assert manifest == {str(path): digest(path.read_bytes()) for path in (current, map_path)} | {
            str(source): digest(raw),
        }
        assert db.captured(manifest[str(source)]) == raw
    finally:
        db.close()


def test_restore_request_identity_includes_archived_filename(restore_inputs):
    location, command, source, _, _ = restore_inputs
    args = (*command, '--request-id', 'restore-original-filename')
    success(call(location, *args))
    archived = location / 'archive' / IDENTIFIER / 'v1' / source.name
    assert archived.read_bytes() == source.read_bytes()
    source.rename(source.with_name('renamed.md'))
    error(call(location, *args), 'request_id_conflict')
    repeated = success(call(location, *command))
    assert repeated['restored_versions'] == repeated['restored_placements'] == 0
    assert not archived.with_name('renamed.md').exists()


def test_restore_rejects_a_second_local_filename_for_the_same_revision(restore_inputs):
    location, command, source, _, _ = restore_inputs
    occupied = write(location / 'archive', f'{IDENTIFIER}/v1/other.md', source.read_bytes())
    error(call(location, *command), 'archive_conflict')
    assert sorted(occupied.parent.iterdir()) == [occupied]
    error(call(location, 'read', 'example', IDENTIFIER + '@1'), 'material_missing')


def register_peer(location, peer, identifier, version, raw):
    write(peer, 'instance.yaml', {'id': 'peer', 'extension': 'fixture@1.0.0', 'resources': {
        'material_map': 'map.yaml',
        'roles': {'notes': {'directory': 'notes', 'types': {TYPE: {}}}},
    }})
    write(peer, 'map.yaml', {'format_version': 1, 'revision': 1, 'files': [
        {'path': 'notes/live.md', 'role': 'notes', 'note': {'id': identifier, 'version': version, 'type': TYPE}},
    ]})
    write(peer, 'notes/live.md', raw)
    success(call(location, 'register', str(peer)))


def test_restore_infers_owner_of_foreign_historical_version(restore_inputs, tmp_path):
    location, command, source, _, _ = restore_inputs
    header = {'id': FOREIGN, 'version': 1, 'type': TYPE, 'relations': []}
    old = ('---\n' + dump(header) + '---\n\n# Old material\n').encode()
    write(source.parents[2], f'{FOREIGN}/v1/old.md', old)
    current = ('---\n' + dump({**header, 'version': 2}) + '---\n\n# New material\n').encode()
    register_peer(location, tmp_path / 'peer', FOREIGN, 2, current)

    receipt = success(call(location, *command, '--include-ref', FOREIGN + '@1'))
    assert receipt['restored_versions'] == 2 and receipt['restored_placements'] == 1
    material = success(call(location, 'read', 'peer', FOREIGN + '@1'))
    assert material['markdown'].encode() == old
    assert material['placements'] == []
    error(call(location, 'read', 'example', FOREIGN + '@1'), 'material_missing')


def test_restore_rejects_ambiguous_current_ownership(restore_inputs, tmp_path):
    location, command, source, _, _ = restore_inputs
    register_peer(location, tmp_path / 'peer', IDENTIFIER, 1, source.read_bytes())
    rejected = error(call(location, *command), 'material_import_conflict')
    assert rejected['owners'] == ['example', 'peer']
    assert not (location / 'archive').exists()
