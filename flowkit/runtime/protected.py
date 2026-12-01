"""Find registered workspace files that auxiliary projections must preserve."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from .ownership import overlaps
from .paths import local_path
from .registry import mapping
from .yamlio import load

if TYPE_CHECKING:
    from .state import Snapshot


def protected_paths(snapshot: Snapshot, targets: Sequence[Path], *, include_native: bool = True) -> set[Path]:
    registry = snapshot.registry
    database = registry.store
    protected = {database.root / '.flowkit'}
    protected.update(database.root / local_path(row['archive_path'])
                     for row in database.db.execute('SELECT DISTINCT archive_path FROM material_revisions'))
    if include_native and database.db.execute(
        "SELECT 1 FROM sqlite_schema WHERE name='native_skill_files'"
    ).fetchone() is not None:
        protected.update(Path(row['location']) for row in database.db.execute('SELECT location FROM native_skill_files'))

    placements: dict[str, list[str]] = defaultdict(list)
    for row in database.db.execute('SELECT instance,path FROM material_locations'):
        placements[row['instance']].append(row['path'])
    for record in registry.instances():
        owner = Path(record['root'])
        if not any(overlaps(target, owner) for target in targets):
            continue
        instance = record['id']
        config = mapping(record['config'].get('resources', {}), 'resources')
        protected.update(claim.path for claim in snapshot.write_claims(instance))
        source_map = config.get('material_map')
        paths = list(placements[instance])
        if source_map is not None:
            raw = snapshot.read_optional(instance, source_map)
            if raw is not None:
                index = mapping(load(raw, source=source_map), 'material map')
                paths.extend(mapping(row, 'material entry')['path'] for row in index.get('files', []))
        protected.update(owner / local_path(path) for path in paths if path is not None)
    return protected
