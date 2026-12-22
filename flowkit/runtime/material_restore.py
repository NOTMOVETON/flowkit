"""Rebuild the material index from selected exact archive snapshots."""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass
import os
from pathlib import Path

from .archive_contracts import ArchiveContracts
from .database import digest, encoded
from .errors import FlowError
from .materials import (
    _check_indexed_body, _ensure_archive, _location, _parts, _role, _store_revision, _target_path, _title,
    _validate_header, material_map, parse_ref, read_record,
)
from .paths import read_file
from .registry import definition_version, mapping
from .state import Snapshot, compare_revision


@dataclass(frozen=True)
class Revision:
    path: Path
    raw: bytes
    header: dict
    title: str
    body: bytes


@dataclass(frozen=True)
class CurrentClaim:
    instance: str
    entry: dict
    raw: bytes | None
    format_version: int


def _read_archive_file(archive: Path, identifier: str, version: int) -> tuple[Path, bytes]:
    relative = Path(identifier) / f'v{version}'
    location = archive / relative
    details = {'id': identifier, 'version': version, 'directory': str(location)}
    try:
        with ExitStack() as stack:
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            directory = os.open(archive, flags)
            stack.callback(os.close, directory)
            for part in relative.parts:
                directory = os.open(part, flags, dir_fd=directory)
                stack.callback(os.close, directory)
            filenames = sorted(filename for filename in os.listdir(directory) if filename.endswith('.md'))
        if not filenames:
            raise FlowError('material_missing', f'No Markdown snapshot for {identifier}@{version}', **details)
        if len(filenames) != 1:
            raise FlowError('invalid_archive', f'Multiple Markdown snapshots for {identifier}@{version}', **details)
        relative = relative / filenames[0]
        raw = read_file(archive, relative.as_posix())
    except FileNotFoundError as exc:
        raise FlowError('material_missing', f'Archived material is missing: {identifier}@{version}', **details) from exc
    except (NotADirectoryError, PermissionError) as exc:
        raise FlowError('invalid_archive', f'Cannot read archive directory {location}: {exc}', **details) from exc
    except FlowError as exc:
        if exc.code != 'invalid_path':
            raise
        raise FlowError('invalid_archive', exc.message, **details) from exc

    return archive / relative, raw


def _read_revision(archive: Path, identifier: str, version: int, capture) -> Revision:
    if version >= 2**63:
        raise FlowError('invalid_revision', 'Material version exceeds the supported range',
                        id=identifier, version=version)
    path, raw = _read_archive_file(archive, identifier, version)
    capture(f'archive:{identifier}@{version}:{path.name}', path, raw)
    details = {'id': identifier, 'version': version, 'directory': str(path.parent)}
    header, body = _parts(raw, str(path), published=True)
    if header.get('id') != identifier or type(header.get('version')) is not int or header['version'] != version:
        raise FlowError('invalid_archive', f'Archive snapshot identity does not match {identifier}@{version}',
                        path=str(path), **details)
    if not isinstance(header.get('type'), str) or not isinstance(header.get('relations'), list):
        raise FlowError('invalid_material', f'Archive snapshot must declare its exact type and relations: {path}',
                        path=str(path), **details)
    definition_version(header['type'])
    return Revision(path, raw, header, _title(body, path), body.encode('utf-8'))


def collect(snapshot, instance, *, archive, expected_map_revision, include_refs=(), capture):
    """Capture the selected archive closure and the files that identify its placements."""
    snapshot.resources(instance)
    map_path, current, _, by_id = material_map(snapshot, instance, check_files=False)
    root = Path(snapshot.registry.instance(instance)['root'])
    capture('material_map', root / map_path, snapshot.read(instance, map_path))
    compare_revision(current['revision'], expected_map_revision, 'material_map')

    archive = Path(archive)
    try:
        canonical = archive.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise FlowError('invalid_archive', f'Cannot read archive root {archive}: {exc}', path=str(archive)) from exc
    if canonical != archive or not canonical.is_dir():
        raise FlowError('invalid_archive', f'Expected a directory without symbolic links: {archive}', path=str(archive))

    pending = [(identifier, row['note']['version']) for identifier, row in by_id.items()]
    for exact in include_refs:
        ref = parse_ref(exact)
        pending.append((ref['id'], ref['version']))

    revisions = {}
    while pending:
        key = pending.pop()
        if key in revisions:
            continue
        identifier, version = key
        revision = _read_revision(archive, identifier, version, capture)
        revisions[key] = revision
        for relation in revision.header['relations']:
            target = parse_ref(mapping(relation, 'material relation').get('target'))
            if target['kind'] == 'note':
                pending.append((target['id'], target['version']))
    claims = _current_claims(snapshot, instance, current['format_version'], by_id, revisions, capture)
    return by_id, claims, revisions


def _current_claims(snapshot, instance, format_version, by_id, revisions, capture) -> dict[str, list[CurrentClaim]]:
    claims: dict[str, list[CurrentClaim]] = {identifier: [] for identifier, _ in revisions}
    if not claims:
        return claims
    peers = Snapshot(snapshot.registry)
    for record in snapshot.registry.instances():
        owner = record['id']
        root = Path(record['root'])
        if owner == instance:
            reader = snapshot
            rows = by_id
            owner_format = format_version
        else:
            reader = peers
            if peers.config(owner).get('material_map') is None:
                continue
            map_path, owner_map, _, rows = material_map(peers, owner, check_files=False)
            owner_format = owner_map['format_version']
            if claims.keys() & rows.keys():
                capture(f'material_map:{owner}', root / map_path, reader.read(owner, map_path))
        for identifier in sorted(claims.keys() & rows.keys()):
            row = rows[identifier]
            raw = None
            if (identifier, row['note']['version']) in revisions:
                path = row['path']
                raw = reader.read_optional(owner, path)
                if raw is None:
                    raise FlowError('material_missing', f'Current material file does not exist: {owner}/{path}',
                                    instance=owner, path=path)
                capture(f'current:{owner}:{identifier}', root / path, raw)
            claims[identifier].append(CurrentClaim(owner, row, raw, owner_format))
    return claims


def _check_archive_destination(store, relative: str, revision: Revision, identifier: str, version: int) -> None:
    expected = store.root / relative
    if expected == revision.path:
        return
    try:
        occupied, _ = _read_archive_file(store.root / 'archive', identifier, version)
    except FlowError as exc:
        if exc.code == 'material_missing':
            return
        if exc.code != 'invalid_archive':
            raise
        raise FlowError('archive_conflict', f'Cannot project into occupied archive directory {expected.parent}',
                        path=str(expected), id=identifier, version=version) from exc
    if occupied != expected:
        raise FlowError('archive_conflict', f'Archive already has a different filename for {identifier}@{version}',
                        path=str(expected), existing=str(occupied), id=identifier, version=version)


def restore(snapshot, instance, *, archive, expected_map_revision, include_refs=(), files):
    inputs = {file.role: file for file in files}

    def verify(role, path, raw):
        file = inputs.pop(role, None)
        if file is None or file.path != str(path) or file.raw != raw:
            raise FlowError('source_changed', f'Restore input changed after capture: {path}', path=str(path))

    by_id, claims, revisions = collect(
        snapshot, instance, archive=archive, expected_map_revision=expected_map_revision,
        include_refs=include_refs, capture=verify)
    if inputs:
        file = next(iter(inputs.values()))
        raise FlowError('source_changed', f'Restore input was removed after capture: {file.path}', path=file.path)

    for identifier, current_claims in claims.items():
        for claim in current_claims:
            if claim.raw is None:
                continue
            row, owner = claim.entry, claim.instance
            path, note = row['path'], row['note']
            revision = revisions[identifier, note['version']]
            indexed = claim.format_version == 2
            if indexed:
                _check_indexed_body(owner, row, claim.raw)
            expected = revision.body if indexed else revision.raw
            if claim.raw != expected:
                raise FlowError('source_changed', f'Current material differs from its archived snapshot: {owner}/{path}',
                                instance=owner, path=path, archive=str(revision.path),
                                expected_digest=digest(expected), actual_digest=digest(claim.raw))
            if indexed:
                header_matches = encoded({**note, **row['metadata']}) == encoded(revision.header)
            else:
                header_matches = note['type'] == revision.header['type']
            if not header_matches:
                raise FlowError('material_map_mismatch', f'Material header and map differ at {owner}/{path}',
                                instance=owner, path=path)
            if 'role' in row:
                directory, _ = _role(snapshot, owner, row['role'], note['type'])
                _target_path(snapshot, owner, directory, path)

    store = snapshot.registry.store
    restored_versions = 0
    owners = {}
    for key, revision in revisions.items():
        identifier, version = key
        row = by_id.get(identifier)
        current = row is not None and row['note']['version'] == version
        known = read_record(snapshot, identifier, version, required=False)
        if known is None:
            current_claims = claims[identifier]
            if len(current_claims) > 1:
                raise FlowError('material_import_conflict', f'Multiple registered owners claim material {identifier}',
                                id=identifier, version=version, owners=[claim.instance for claim in current_claims])
            owner = instance
            source_path = revision.path.name
            if current_claims:
                claim = current_claims[0]
                owner = claim.instance
                if claim.raw is not None and claim.entry['note']['version'] == version:
                    source_path = claim.entry['path']
            destination = f'archive/{identifier}/v{version}/{revision.path.name}'
            _check_archive_destination(store, destination, revision, identifier, version)
            _store_revision(snapshot, owner, revision.header, revision.raw, source_path, revision.title,
                            {'operation': 'restore', 'archive': str(revision.path)}, archive_name=revision.path.name)
            restored_versions += 1
            owners[key] = owner
            continue
        if known['digest'] != digest(revision.raw) or current and known['instance'] != instance:
            raise FlowError('material_import_conflict', f'Registered material conflicts with {identifier}@{version}',
                            id=identifier, version=version, owner=known['instance'],
                            expected_digest=known['digest'], actual_digest=digest(revision.raw))
        store.captured(known['digest'])
        _check_archive_destination(store, known['archive_path'], revision, identifier, version)
        _ensure_archive(store, known['archive_path'], revision.raw, identifier, version)
        owners[key] = known['instance']

    archives = {}
    for key, revision in revisions.items():
        owner = owners[key]
        if owner not in archives:
            placements = by_id if owner == instance else {
                identifier: claim.entry for identifier, rows in claims.items()
                for claim in rows if claim.instance == owner}
            archives[owner] = ArchiveContracts(snapshot, owner, placements)
        _validate_header(snapshot, owner, revision.header, archive=archives[owner])

    restored_placements = 0
    for identifier, row in by_id.items():
        note, path = row['note'], row['path']
        role = row.get('role', '')
        placements = store.db.execute('''SELECT id,version,path,role FROM material_locations
            WHERE instance=? AND (id=? OR path=?)''', (instance, identifier, path)).fetchall()
        if placements:
            if [tuple(placement) for placement in placements] != [(identifier, note['version'], path, role)]:
                raise FlowError('material_import_conflict', f'Current material placement conflicts at {path}',
                                instance=instance, id=identifier, version=note['version'], path=path)
            continue
        _location(snapshot, instance, note, path, role, 'restore')
        restored_placements += 1
    return {'instance': instance, 'map_revision': expected_map_revision, 'versions': len(revisions),
            'restored_versions': restored_versions, 'restored_placements': restored_placements}
