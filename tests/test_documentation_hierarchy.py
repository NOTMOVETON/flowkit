from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE = Path('process/knowledge')
CANON = KNOWLEDGE / 'concepts/flowkit.md'


def test_current_knowledge_forms_one_tree_with_archived_parent_editions():
    material_map = yaml.safe_load((ROOT / 'process/map.yaml').read_text(encoding='utf-8'))
    placements = {
        Path(row['path']): row['note']
        for row in material_map['files']
        if Path(row['path']).is_relative_to(KNOWLEDGE) and 'note' in row
    }
    files = {path.relative_to(ROOT) for path in (ROOT / KNOWLEDGE).rglob('*.md')}
    assert set(placements) == files, 'Every knowledge note must have a current placement'
    assert CANON in placements
    by_id = {ref['id']: (path, ref['version']) for path, ref in placements.items()}
    assert len(by_id) == len(placements), 'A knowledge material can have only one current placement'

    children = defaultdict(list)
    archives = {}
    assert material_map['format_version'] == 2
    for row in material_map['files']:
        path = Path(row['path'])
        if 'note' not in row:
            continue
        ref = row['note']
        raw = (ROOT / path).read_bytes()
        assert sha256(raw).hexdigest() == row['digest'], path
        directory = ROOT / 'archive' / ref['id'] / f"v{ref['version']}"
        edition, = directory.glob('*.md')
        opening, front_matter, body = edition.read_bytes().split(b'---\n', 2)
        assert not opening and raw == body, path
        header = yaml.safe_load(front_matter)
        assert header == {**ref, **row['metadata']}, path
        if path not in placements:
            continue
        parents = [
            edge['target'] for edge in header['relations']
            if edge['relation'].split('@', 1)[0] == 'core.part_of'
        ]
        if path == CANON:
            assert not parents, 'The product canon must be the root of the knowledge tree'
            continue
        assert len(parents) == 1, f'{path} must have exactly one core.part_of parent'
        parent = parents[0]
        assert parent['kind'] == 'note' and parent['id'] in by_id, f'{path} has no knowledge parent'
        parent_path, parent_version = by_id[parent['id']]
        # Navigation follows identities. The actual edge must still resolve to its original edition.
        version = parent['version']
        assert type(version) is int and 1 <= version <= parent_version, path
        key = parent['id'], version
        if key not in archives:
            directory = ROOT / 'archive' / parent['id'] / f'v{version}'
            editions = list(directory.glob('*.md'))
            assert len(editions) == 1, f'{path} has no unique archived parent in {directory}'
            header = yaml.safe_load(editions[0].read_text(encoding='utf-8').split('---\n', 2)[1])
            archives[key] = (header['id'], header['version'])
        assert archives[key] == key, f'{path} points to the wrong archived edition'
        children[parent_path].append(path)

    seen = set()
    pending = [CANON]
    while pending:
        path = pending.pop()
        assert path not in seen, f'Cycle in the knowledge tree at {path}'
        seen.add(path)
        pending.extend(children[path])
    assert seen == files, f'Knowledge notes outside the product canon: {sorted(files - seen)}'
