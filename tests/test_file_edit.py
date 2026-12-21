"""CLI contract for editing plain Markdown with a format-2 material map."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import shutil

import pytest
import yaml

from flowkit.runtime.cli import execute


INSTANCE = 'cards'
NOTE = 'core.note@0.3.3'
CARD = 'notes/card.md'
PEER = 'notes/peer.md'


def write_yaml(path, value):
    path.write_text(yaml.safe_dump(value, sort_keys=False), encoding='utf-8')
    return path


def exact(record):
    return f"{record['id']}@{record['version']}"


@dataclass(frozen=True)
class Workspace:
    root: Path

    @property
    def project(self):
        return self.root / INSTANCE

    @property
    def map_path(self):
        return self.project / 'map.yaml'

    @property
    def archive(self):
        return self.root / 'archive'

    def cli(self, *args, refused=False):
        run = execute('flowkit', ('--workspace', str(self.root), *map(str, args)), format='yaml')
        if refused:
            assert run.exit_code != 0 and not run.envelope['ok'], run.envelope
            return
        assert run.exit_code == 0 and run.envelope['ok'], (run.envelope, run.stderr)
        return run.envelope['result']

    def session(self):
        return self.cli('session', 'open', INSTANCE)['session']

    def edit(self, command, path, session, *options, **kwargs):
        return self.cli('material', command, INSTANCE, path, '--session', session, *options, **kwargs)

    def write(self, path, body):
        (self.project / path).write_bytes(body)

    def read(self, record):
        return self.cli('read', INSTANCE, exact(record))

    def catalog(self):
        return yaml.safe_load(self.map_path.read_bytes())

    def saved_files(self):
        return self.map_path.read_bytes(), {p: p.read_bytes() for p in self.archive.rglob('*.md')}


@pytest.fixture
def workspace(tmp_path):
    ws = Workspace(tmp_path)
    assert ws.cli('init', ws.root)['core'] == 'core@0.3.8'
    (ws.project / 'notes').mkdir(parents=True)
    write_yaml(ws.project / 'instance.yaml', {
        'id': INSTANCE,
        'extension': 'core@0.3.3',
        'resources': {
            'material_map': 'map.yaml',
            'roles': {'notes': {'directory': 'notes', 'types': {NOTE: {}}}},
        },
    })
    write_yaml(ws.map_path, {'format_version': 2, 'revision': 1, 'files': []})
    ws.cli('register', ws.project)
    return ws


def publish(ws, session, path, body, *options):
    ws.edit('open', path, session)
    ws.write(path, body)
    return ws.edit('save', path, session, *options)


def assert_edition(ws, record, body):
    result = ws.read(record)
    assert exact(result) == exact(record) and result['type'] == NOTE
    archive = Path(result['archive']).read_bytes()
    assert result['markdown'].encode('utf-8') == archive
    assert result['digest'] == sha256(archive).hexdigest()
    opening, *lines = archive.splitlines(keepends=True)
    assert opening.rstrip(b'\r\n') == b'---'
    closing = next(i for i, line in enumerate(lines) if line.rstrip(b'\r\n') == b'---')
    assert yaml.safe_load(b''.join(lines[:closing])) == result['header']
    assert b''.join(lines[closing + 1:]) == body
    return result


def test_save_preserves_exact_bytes_and_noop_keeps_the_same_edition(workspace):
    ws = workspace
    session = ws.session()
    body = '# Cafe\u0301\r\n\r\n[Другой файл](peer.md)  \r\n\r\nБез перевода строки'.encode()
    first = publish(ws, session, CARD, body)
    assert (first['status'], first['version']) == ('saved', 1)
    assert (ws.project / CARD).read_bytes() == body
    catalog = ws.catalog()
    assert catalog['format_version'] == 2
    row, = catalog['files']
    assert (row['path'], row['role']) == (CARD, 'notes')
    assert row['note'] == {'id': first['id'], 'version': 1, 'type': NOTE}
    assert row['digest'] == sha256(body).hexdigest()
    assert row['metadata']['relations'] == []
    assert assert_edition(ws, first, body)['digest'] != row['digest']

    before = ws.saved_files()
    unchanged = ws.edit('save', CARD, session)
    assert unchanged['status'] == 'unchanged' and exact(unchanged) == exact(first)
    assert ws.saved_files() == before
    assert (ws.project / CARD).read_bytes() == body


def test_external_acceptance_is_limited_to_the_snapshot_shown_by_open(workspace):
    ws = workspace
    original = b'# Original\n'
    first = publish(ws, ws.session(), CARD, original)
    observer = ws.session()
    before = ws.saved_files()
    shown, later = b'# External one\n', b'# External two\n'
    ws.write(CARD, shown)
    diff = ws.edit('open', CARD, observer)['diff']
    assert diff
    ws.edit('save', CARD, observer, refused=True)
    assert ws.saved_files() == before
    assert (ws.project / CARD).read_bytes() == shown

    ws.write(CARD, later)
    ws.edit('save', CARD, observer, '--accept-external', refused=True)
    assert ws.saved_files() == before
    assert (ws.project / CARD).read_bytes() == later
    found = ws.cli('material', 'find', INSTANCE, 'External two')
    assert found['matches'] == []
    change, = found['changes']
    assert change['path'] == CARD and exact(change) == exact(first)
    assert change['digest'] == sha256(later).hexdigest() and change['diff']

    later_diff = ws.edit('open', CARD, observer)['diff']
    assert later_diff and later_diff != diff
    accepted = ws.edit('save', CARD, observer, '--accept-external')
    assert (accepted['status'], accepted['id'], accepted['version']) == ('saved', first['id'], 2)
    assert (ws.project / CARD).read_bytes() == later
    assert_edition(ws, accepted, later)
    assert_edition(ws, first, original)


def test_two_sessions_cannot_save_over_the_same_opened_edition(workspace):
    ws = workspace
    left, right = ws.session(), ws.session()
    base = publish(ws, left, CARD, b'# Base\n')
    ws.edit('open', CARD, left)
    ws.edit('open', CARD, right)
    winner, candidate = b'# First editor\n', b'# Second editor\n'
    ws.write(CARD, winner)
    saved = ws.edit('save', CARD, left)
    assert (saved['status'], saved['id'], saved['version']) == ('saved', base['id'], 2)
    before = ws.saved_files()

    ws.write(CARD, candidate)
    ws.edit('save', CARD, right, refused=True)
    assert ws.saved_files() == before
    assert (ws.project / CARD).read_bytes() == candidate
    assert_edition(ws, base, b'# Base\n')


def test_open_bases_are_independent_across_paths_and_sessions(workspace):
    ws = workspace
    left, right = ws.session(), ws.session()
    ws.edit('open', CARD, left)
    ws.edit('open', PEER, left)
    ws.edit('open', PEER, right)
    ws.write(CARD, b'# Card\n')
    ws.write(PEER, b'# Peer\n')
    ws.edit('save', CARD, right, refused=True)
    card = ws.edit('save', CARD, left)
    peer = ws.edit('save', PEER, right)
    assert (card['status'], peer['status'], card['version'], peer['version']) == ('saved', 'saved', 1, 1)
    assert card['id'] != peer['id']
    assert {row['path']: row['note']['id'] for row in ws.catalog()['files']} == {
        CARD: card['id'], PEER: peer['id'],
    }


def test_open_checks_placement_and_legacy_place_refuses_format_two(workspace):
    ws = workspace
    session = ws.session()
    before = ws.saved_files()
    ws.edit('open', CARD, session, '--role', 'missing', refused=True)
    ws.edit('open', CARD, session, '--role', 'notes', '--type', 'core.note@0.3.0', refused=True)
    ws.edit('open', 'outside.md', session, '--role', 'notes', refused=True)
    draft = ws.root / 'draft.md'
    draft.write_bytes(f'---\ntype: {NOTE}\nrelations: []\n---\n# Legacy draft\n'.encode())
    ws.cli('place', INSTANCE, draft, '--to', CARD, '--role', 'notes', '--type', NOTE,
           '--map-revision', ws.catalog()['revision'], refused=True)
    assert ws.saved_files() == before
    assert not (ws.project / CARD).exists()

    ws.edit('open', CARD, session, '--role', 'notes', '--type', NOTE)
    ws.write(CARD, b'# Explicit placement\n')
    assert ws.edit('save', CARD, session)['status'] == 'saved'


def test_save_validates_metadata_and_does_not_inherit_human_acceptance(workspace):
    ws = workspace
    session = ws.session()
    peer = publish(ws, session, PEER, b'# Reference\n')
    metadata_path = ws.root / 'metadata.yaml'
    body = b'# Decision\n'
    relation = {'relation': 'core.requires@0.3.0', 'target': {
        'kind': 'note', 'id': peer['id'], 'version': peer['version'],
    }}
    write_yaml(metadata_path, {'human_accepted': True, 'relations': [relation]})
    first = publish(ws, session, CARD, body, '--metadata-file', metadata_path)
    assert assert_edition(ws, first, body)['header']['human_accepted'] is True
    row = next(row for row in ws.catalog()['files'] if row['path'] == CARD)
    assert row['metadata']['human_accepted'] is True and row['metadata']['relations'] == [relation]

    before = ws.saved_files()
    missing = {**relation, 'target': {**relation['target'], 'version': peer['version'] + 1}}
    for invalid in ({'human_accepted': 'true'}, {'id': first['id']}, {'version': 2}, {'relations': [missing]}):
        write_yaml(metadata_path, invalid)
        ws.edit('save', CARD, session, '--metadata-file', metadata_path, refused=True)
        assert ws.saved_files() == before

    revised = b'# Revised decision\n'
    ws.write(CARD, revised)
    second = ws.edit('save', CARD, session)
    assert (second['status'], second['id'], second['version']) == ('saved', first['id'], 2)
    header = assert_edition(ws, second, revised)['header']
    assert header['relations'] == [relation] and header.get('human_accepted') is not True

    write_yaml(metadata_path, {'human_accepted': True})
    third = ws.edit('save', CARD, session, '--metadata-file', metadata_path)
    assert (third['status'], third['id'], third['version']) == ('saved', first['id'], 3)
    header = assert_edition(ws, third, revised)['header']
    assert header['relations'] == [relation] and header['human_accepted'] is True

    write_yaml(metadata_path, {'relations': []})
    fourth = ws.edit('save', CARD, session, '--metadata-file', metadata_path)
    assert (fourth['status'], fourth['id'], fourth['version']) == ('saved', first['id'], 4)
    header = assert_edition(ws, fourth, revised)['header']
    assert header['relations'] == [] and header.get('human_accepted') is not True


def test_restore_rebuilds_current_and_historical_reads_in_a_clean_workspace(workspace, tmp_path):
    source = workspace
    session = source.session()
    original, revised = b'# History\r\n\r\nFirst  ', b'# Current\n\nSecond\r\n'
    first = publish(source, session, CARD, original)
    source.write(CARD, revised)
    second = source.edit('save', CARD, session)

    restored = Workspace(tmp_path / 'restored')
    restored.root.mkdir()
    shutil.copytree(source.project, restored.project)
    archive_input = restored.root / 'published-archive'
    shutil.copytree(source.archive, archive_input)
    restored.cli('init', restored.root)
    restored.cli('register', restored.project)
    restored.cli('read', INSTANCE, exact(second), refused=True)
    before = restored.map_path.read_bytes()
    restored.cli('material', 'restore', INSTANCE, '--archive', archive_input,
                 '--map-revision', restored.catalog()['revision'], '--include-ref', exact(first))
    assert restored.map_path.read_bytes() == before
    assert (restored.project / CARD).read_bytes() == revised
    for record, body in ((first, original), (second, revised)):
        read = assert_edition(restored, record, body)
        expected = source.read(record)
        assert read['digest'] == expected['digest'] and read['header'] == expected['header']
