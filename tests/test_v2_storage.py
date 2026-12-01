from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from flowkit.runtime.database import Database, digest
from flowkit.runtime.errors import FlowError


def test_pending_write_survives_restart_and_manual_conflict(tmp_path):
    first = tmp_path / '1-state.yaml'
    second = tmp_path / '2-plan.yaml'
    first.write_bytes(b'old state')
    second.write_bytes(b'old plan')
    db = Database(tmp_path, create=True)
    with db.transaction(write=True, recover=False):
        blob = db.snapshot(b'old evidence\0\xff')
        db.stage(tmp_path, first.name, b'old state', b'new state')
        db.stage(tmp_path, second.name, b'old plan', b'new plan')
    db.close()
    first.write_bytes(b'new state')
    second.write_bytes(b'manual work')
    repaired = Database(tmp_path)
    try:
        with pytest.raises(FlowError) as pending, repaired.transaction(write=True, recover=False):
            repaired.synchronize()
        assert pending.value.code == 'publication_pending'
        assert pending.value.details['committed'] is True
        assert pending.value.details['conflicts'] == [{
            'path': str(second), 'expected_digest': digest(b'old plan'), 'actual_digest': digest(b'manual work'),
        }]
        assert repaired.pending_content(tmp_path, second.name) == (True, b'new plan')
        assert second.read_bytes() == b'manual work'
        assert repaired.export_snapshot(blob).read_bytes() == b'old evidence\0\xff'
        assert repaired.pending_paths() == [str(first), str(second)]
        second.write_bytes(b'old plan')
        with repaired.transaction(write=True, recover=False):
            repaired.synchronize()
        assert not repaired.pending_paths() and second.read_bytes() == b'new plan'
    finally:
        repaired.close()


def test_folder_creation_deletion_and_precommit_external_changes(tmp_path):
    db = Database(tmp_path, create=True)
    target = tmp_path / 'nested' / 'note.md'
    try:
        with db.transaction(write=True):
            db.stage(tmp_path, 'nested/note.md', None, b'# Note')
            assert not target.exists()
        assert target.read_bytes() == b'# Note'
        with pytest.raises(FlowError) as outdated, db.transaction(write=True):
            db.stage(tmp_path, 'nested/note.md', b'# Note', None)
            target.write_bytes(b'# Manual update')
        assert outdated.value.code == 'source_changed'
        assert target.read_bytes() == b'# Manual update' and not db.pending_paths()
        with db.transaction(write=True):
            db.stage(tmp_path, 'nested/note.md', b'# Manual update', None)
        assert not target.exists()
    finally:
        db.close()


def test_sqlite_serializes_two_writers_without_overwriting(tmp_path):
    target = tmp_path / 'state.yaml'
    target.write_bytes(b'1')
    db = Database(tmp_path, create=True)
    db.close()
    barrier = Barrier(2)

    def write(next_value):
        connection = Database(tmp_path)
        try:
            barrier.wait(timeout=5)
            with connection.transaction(write=True):
                content = target.read_bytes()
                if content != b'1':
                    return 'conflict'
                connection.stage(tmp_path, target.name, content, next_value)
                return 'wrote'
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(write, (b'2', b'3')))
    assert sorted(results) == ['conflict', 'wrote']
    assert target.read_bytes() in (b'2', b'3')
