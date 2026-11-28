"""The published Portal snapshot is readable through the actual material API."""
from pathlib import Path
import shutil

from flowkit.engine import Engine
from flowkit.yamlio import load


def test_live_portal_snapshot_publishes_and_resolves_exact_references(tmp_path):
    root = tmp_path / 'portal'
    shutil.copytree(Path(__file__).parents[1] / 'examples/portal', root)
    files = load((root / 'map.yaml').read_text())['files']
    notes = {}
    documents = set()
    for entry in files:
        path = root / entry['path']
        assert path.is_file(), entry['path']
        if 'note' in entry:
            header = load(path.read_text().split('---', 2)[1])
            assert {key: header[key] for key in ('id', 'version', 'type')} == entry['note']
            key = (header['id'], header['version'])
            assert key not in notes, key
            notes[key] = (path, header)
        elif path.suffix == '.yaml':
            documents.add(path)

    engine = Engine(tmp_path / 'workspace', create=True)
    try:
        engine.call('extension.install', {'path': str(root / 'extension')})
        engine.call('instance.register', {'path': str(root / 'instance.yaml')})
        pending, published = dict(notes), set()
        while pending:
            ready = []
            for key, (path, header) in pending.items():
                dependencies = set()
                for relation in header.get('relations', []):
                    target = relation['target']
                    dependencies.add((target['id'], target['version']) if isinstance(target, dict)
                                     else (target, relation['revision']))
                if dependencies <= published:
                    ready.append(key)
            assert ready, f'Unresolved or cyclic note relations: {list(pending)}'
            for key in ready:
                path, header = pending.pop(key)
                result = engine.call('material.add', {'instance': 'portal', 'path': str(path)})
                material = engine.call('material.get', {'id': key[0], 'revision': key[1]})
                assert (result['id'], result['revision']) == key
                assert (material['header']['id'], material['header']['version']) == key
                assert material['header']['type'] == header['type']
                assert material['title'] == path.stem
                assert material['header'].get('relations', []) == header.get('relations', [])
                published.add(key)

        def resolve(value):
            if isinstance(value, list):
                for item in value:
                    resolve(item)
            elif isinstance(value, dict):
                if set(value) in ({'id', 'version'}, {'kind', 'id', 'version'}):
                    material = engine.call('material.get', {'id': value['id'], 'revision': value['version']})
                    assert material['header']['version'] == value['version']
                if 'state_file' in value:
                    child = root / value['state_file']
                    assert child.is_file(), value['state_file']
                    documents.add(child)
                for item in value.values():
                    resolve(item)

        checked = set()
        while documents - checked:
            for path in list(documents - checked):
                resolve(load(path.read_text()))
                checked.add(path)
    finally:
        engine.close()
