"""Reopen a published checkout using only the public CLI and its material files."""

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import yaml


NOTE = 'core.note@0.2.0'


@dataclass(frozen=True)
class Checkout:
    root: Path

    def cli(self, *args, error=None, mutation=None):
        command = [sys.executable, '-m', 'flowkit', '--workspace', str(self.root),
                   '--format', 'yaml', *map(str, args)]
        process = subprocess.run(command, cwd=self.root, capture_output=True, timeout=40)
        envelope = yaml.safe_load(process.stdout)
        assert envelope is not None, process.stderr.decode()
        if error is not None:
            assert process.returncode == 1 and not envelope['ok'], envelope
            assert envelope['error']['code'] == error, envelope
            return envelope['error']
        assert process.returncode == 0 and envelope['ok'], envelope
        if mutation is not None:
            assert envelope['mutation']['status'] == mutation
        return envelope['result']


def write_yaml(path, value):
    path.write_text(yaml.safe_dump(value, sort_keys=False), encoding='utf-8')


def configure(project, name):
    project.mkdir()
    write_yaml(project / 'instance.yaml', {
        'id': name,
        'extension': 'core@0.2.0',
        'resources': {
            'material_map': 'map.yaml',
            'roles': {'notes': {'directory': 'notes', 'types': {NOTE: {}}}},
        },
    })
    write_yaml(project / 'map.yaml', {'format_version': 1, 'revision': 1, 'files': []})


def exact(record):
    return f"{record['id']}@{record['version']}"


def version_dir(archive, record):
    return archive / record['id'] / f"v{record['version']}"


def requires(record):
    return {'relation': 'core.requires@0.2.0', 'target': {
        'kind': 'note', 'id': record['id'], 'version': record['version'],
    }}


def publish(checkout, instance, path, title, *, prior=None, relations=()):
    map_path = checkout.root / instance / 'map.yaml'
    map_revision = yaml.safe_load(map_path.read_bytes())['revision']
    header = {'type': NOTE, 'relations': list(relations)}
    if prior is not None:
        header.update(id=prior['id'], based_on=prior['version'])
    draft = checkout.root / 'draft.md'
    draft.write_text(f'---\n{yaml.safe_dump(header)}---\n\n# {title}\n', encoding='utf-8')
    return checkout.cli('place', instance, draft, '--to', path, '--role', 'notes',
                        '--type', NOTE, '--map-revision', map_revision)


@pytest.fixture(scope='module')
def published(tmp_path_factory):
    source = Checkout(tmp_path_factory.mktemp('published-materials'))
    source.cli('init', source.root)
    for name in ('project', 'foreign'):
        configure(source.root / name, name)
        source.cli('register', name)
    foreign = publish(source, 'foreign', 'notes/reference.md', 'Outside reference')
    foreign_now = publish(source, 'foreign', 'notes/reference.md', 'Updated outside reference', prior=foreign)
    background = publish(source, 'project', 'notes/background.md', 'Original background')
    background_now = publish(source, 'project', 'notes/background.md', 'Updated background', prior=background)
    appendix = publish(source, 'project', 'notes/appendix.md', 'Original appendix')
    appendix_now = publish(source, 'project', 'notes/appendix.md', 'Updated appendix', prior=appendix)
    record = publish(source, 'project', 'notes/record.md', 'Historical decision', relations=[requires(appendix)])
    record_now = publish(source, 'project', 'notes/record.md', 'Later decision', prior=record)
    main = publish(source, 'project', 'notes/main.md', 'Decision summary', relations=[requires(background)])
    cross = publish(source, 'project', 'notes/cross.md', 'Cross-project summary',
                    relations=[requires(foreign), requires(foreign_now)])
    return source, dict(background=background, background_now=background_now, appendix=appendix,
                        appendix_now=appendix_now, record=record, record_now=record_now, main=main,
                        cross=cross, foreign=foreign, foreign_now=foreign_now)


def fresh_copy(published, path, *, external_archive=False):
    source, records = published
    checkout = Checkout(path)
    path.mkdir()
    for name in ('project', 'foreign'):
        shutil.copytree(source.root / name, path / name)
    archive = path / ('published archive' if external_archive else 'archive')
    shutil.copytree(source.root / 'archive', archive)
    assert not (path / '.flowkit').exists()
    checkout.cli('init', path)
    for name in ('project', 'foreign'):
        checkout.cli('register', name)
    return checkout, archive, records


def restore(checkout, archive, instance='project', *options, error=None, mutation=None):
    value = yaml.safe_load((checkout.root / instance / 'map.yaml').read_bytes())
    return checkout.cli('material', 'restore', instance, '--archive', archive,
                        '--map-revision', value['revision'], *options, error=error, mutation=mutation)


def catalog_files(checkout):
    project = checkout.root / 'project'
    return {path: path.read_bytes() for path in (project / 'map.yaml', *(project / 'notes').glob('*.md'))}


def test_restore_public_checkout_rebuilds_exact_graph_and_allows_next_publication(published, tmp_path):
    checkout, archive, records = fresh_copy(published, tmp_path / 'checkout')
    main = exact(records['main'])
    historical = exact(records['background'])
    explicit = exact(records['record'])
    transitive = exact(records['appendix'])

    # The current map may describe a note without a placement role.
    map_path = checkout.root / 'project/map.yaml'
    value = yaml.safe_load(map_path.read_bytes())
    next(row for row in value['files'] if row['path'] == 'notes/main.md').pop('role')
    write_yaml(map_path, value)
    original = catalog_files(checkout)
    checkout.cli('read', 'project', main, error='material_missing')
    foreign = exact(records['foreign_now'])
    checkout.cli('read', 'foreign', foreign, error='material_missing')

    session = checkout.cli('session', 'open', 'project')['session']
    command = ('--include-ref', explicit, '--request-id', 'restore-project', '--session', session)
    receipt = restore(checkout, archive, 'project', *command, mutation='saved')
    assert receipt['map_revision'] == value['revision']
    assert (receipt['versions'], receipt['restored_versions'], receipt['restored_placements']) == (10, 10, 5)
    foreign_receipt = restore(checkout, archive, 'foreign', mutation='saved')
    assert (foreign_receipt['restored_versions'], foreign_receipt['restored_placements']) == (0, 1)
    detached = checkout.cli('read', 'foreign', foreign)
    assert checkout.cli('read', 'foreign', exact(records['foreign']))['title'] == 'Outside reference'
    assert restore(checkout, archive, 'project', *command, mutation='replayed') == receipt
    repeated = restore(checkout, archive, 'project', '--include-ref', explicit, mutation='unchanged')
    assert repeated['restored_versions'] == repeated['restored_placements'] == 0
    assert catalog_files(checkout) == original

    current = checkout.cli('read', 'project', main)
    assert current['markdown'].encode() == original[checkout.root / 'project/notes/main.md']
    assert len(current['placements']) == 1
    assert checkout.cli('read', 'project', historical)['title'] == 'Original background'
    assert checkout.cli('read', 'project', transitive)['title'] == 'Original appendix'
    graph = checkout.cli('graph', 'project', explicit, '--scope', 'history', '--direction', 'outgoing')
    target = next(edge['target'] for edge in graph['edges'])
    assert exact(target) == transitive
    graph = checkout.cli('graph', 'project', main, '--direction', 'outgoing')
    assert any(node['historical'] and exact(node) == historical for node in graph['nodes'])
    graph = checkout.cli('graph', 'project', exact(records['cross']), '--direction', 'outgoing')
    # Restore preserves both exact references, not permission to inspect the foreign project.
    targets = [node for node in graph['nodes'] if node['id'] == records['foreign']['id']]
    assert {node['version'] for node in targets} == {1, 2}
    assert all(node['unresolved'] and not {'instance', 'title', 'digest', 'path'} & node.keys() for node in targets)
    checkout.cli('graph', 'project', foreign, error='material_missing')
    assert checkout.cli('read', 'foreign', foreign) == detached

    revised = publish(checkout, 'project', 'notes/main.md', 'Revised decision summary',
                      prior=records['main'], relations=[requires(records['background'])])
    assert revised['id'] == records['main']['id'] and revised['version'] == 2
    assert revised['map_revision'] == value['revision'] + 1
    assert checkout.cli('read', 'project', main)['markdown'] == current['markdown']


def test_restore_does_not_index_unselected_history_and_fingerprints_captured_bytes(published, tmp_path):
    checkout, archive, records = fresh_copy(published, tmp_path / 'checkout', external_archive=True)
    restore(checkout, archive, 'foreign')
    record = exact(records['record'])
    appendix = exact(records['appendix'])
    session = checkout.cli('session', 'open', 'project')['session']
    command = ('--request-id', 'restore-current', '--session', session)
    initial = restore(checkout, archive, 'project', *command)
    assert initial['versions'] == 8
    checkout.cli('read', 'project', record, error='material_missing')
    checkout.cli('read', 'project', appendix, error='material_missing')
    restored = restore(checkout, archive, 'project', '--include-ref', record)
    assert restored['restored_versions'] == 2 and restored['restored_placements'] == 0

    snapshot = next(version_dir(archive, records['background']).glob('*.md'))
    original = snapshot.read_bytes()
    restored_snapshot = checkout.root / 'archive' / snapshot.relative_to(archive)
    assert restored_snapshot.read_bytes() == original
    snapshot.write_bytes(original + b'\nPublished snapshot was edited.\n')
    restore(checkout, archive, 'project', *command, error='request_id_conflict')
    restore(checkout, archive, 'project', error='material_import_conflict')
    assert restored_snapshot.read_bytes() == original
    assert checkout.cli('read', 'project', exact(records['background']))['markdown'].encode() == original

    report = checkout.root / 'restore-report.md'
    checkout.cli('diagnostic', 'report', session, '--output', report)
    diagnostic = report.read_bytes()
    assert str(snapshot).encode() in diagnostic and original in diagnostic
    assert b'request_id_conflict' in diagnostic


def test_restore_refuses_untrusted_inputs_without_partial_index_or_projection(published, tmp_path):
    checkout, archive, records = fresh_copy(published, tmp_path / 'checkout', external_archive=True)
    map_revision = records['cross']['map_revision']
    stale = checkout.cli('material', 'restore', 'project', '--archive', archive,
                         '--map-revision', map_revision + 1, error='stale_revision')
    assert stale['resource'] == 'material_map' and stale['actual_revision'] == map_revision

    current = checkout.root / 'project/notes/main.md'
    original = current.read_bytes()
    current.write_bytes(original + b'\nUnsaved editor change.\n')
    project_files = catalog_files(checkout)
    restore(checkout, archive, error='source_changed')
    assert catalog_files(checkout) == project_files
    checkout.cli('read', 'project', exact(records['background_now']), error='material_missing')
    assert not (checkout.root / 'archive').exists()
    current.write_bytes(original)

    peer_current = checkout.root / 'foreign/notes/reference.md'
    peer_original = peer_current.read_bytes()
    peer_current.write_bytes(peer_original + b'\nForeign current file was edited.\n')
    restore(checkout, archive, error='source_changed')
    assert not (checkout.root / 'archive').exists()
    peer_current.write_bytes(peer_original)

    mirror = checkout.root / 'archive alias'
    archive.chmod(0o555)
    mirror.symlink_to(archive, target_is_directory=True)
    try:
        restore(checkout, mirror, error='invalid_archive')
    finally:
        archive.chmod(0o755)
    assert not (checkout.root / 'archive').exists()

    snapshot = next(version_dir(archive, records['main']).glob('*.md'))
    destination = checkout.root / 'archive' / snapshot.relative_to(archive)
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b'Unrelated local archive data.\n')
    restore(checkout, archive, error='archive_conflict')
    assert list((checkout.root / 'archive').glob('*/*/*.md')) == [destination]
    assert destination.read_bytes() == b'Unrelated local archive data.\n'
    checkout.cli('read', 'project', exact(records['background_now']), error='material_missing')
    destination.unlink()

    restore(checkout, archive, 'foreign')
    restore(checkout, archive)
    assert checkout.cli('read', 'project', exact(records['main']))['markdown'].encode() == original
