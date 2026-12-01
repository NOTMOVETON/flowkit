"""One SQLite transaction for command data and durable file intents."""
from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import stat
from uuid import uuid4

from .errors import FlowError
from .paths import local_path, read_file


_SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS snapshots (
        digest TEXT PRIMARY KEY, content BLOB NOT NULL
    )''',
    '''CREATE TABLE IF NOT EXISTS outbox (
        root TEXT NOT NULL, path TEXT NOT NULL, original BLOB, content BLOB,
        PRIMARY KEY (root, path)
    )''',
    '''CREATE TABLE IF NOT EXISTS material_revisions (
        id TEXT NOT NULL, version INTEGER NOT NULL, instance TEXT NOT NULL,
        digest TEXT NOT NULL REFERENCES snapshots(digest), header TEXT NOT NULL,
        title TEXT NOT NULL, source_path TEXT NOT NULL, archive_path TEXT NOT NULL,
        provenance TEXT NOT NULL, PRIMARY KEY (id, version)
    )''',
    '''CREATE TABLE IF NOT EXISTS material_locations (
        instance TEXT NOT NULL, id TEXT NOT NULL, version INTEGER NOT NULL,
        path TEXT NOT NULL, role TEXT NOT NULL, PRIMARY KEY (instance, id),
        UNIQUE (instance, path), FOREIGN KEY (id, version) REFERENCES material_revisions
    )''',
    '''CREATE TABLE IF NOT EXISTS material_placements (
        sequence INTEGER PRIMARY KEY, instance TEXT NOT NULL, id TEXT NOT NULL,
        version INTEGER NOT NULL, path TEXT NOT NULL, role TEXT NOT NULL,
        action TEXT NOT NULL, FOREIGN KEY (id, version) REFERENCES material_revisions
    )''',
    '''CREATE TABLE IF NOT EXISTS material_lineage (
        sequence INTEGER PRIMARY KEY, instance TEXT NOT NULL, action TEXT NOT NULL,
        event TEXT NOT NULL
    )''',
    '''CREATE TABLE IF NOT EXISTS material_imports (
        instance TEXT NOT NULL, id TEXT NOT NULL, version INTEGER NOT NULL, provenance TEXT NOT NULL,
        PRIMARY KEY (instance, id, version), FOREIGN KEY (id, version) REFERENCES material_revisions
    )''',
)


def encoded(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True)


def digest(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def _digest_or_none(raw: bytes | None) -> str | None:
    return None if raw is None else digest(raw)


def _read_optional(base, path) -> bytes | None:
    try:
        return read_file(base, path)
    except FileNotFoundError:
        return None


def _owner_root(base: str | Path) -> str:
    raw = Path(os.path.abspath(base))
    if raw.resolve(strict=True) != raw:
        raise FlowError('invalid_path', f'Owner root no longer resolves to its registered path: {raw}', path=str(raw))
    return str(raw)


@contextmanager
def _directory(root: str | Path, parts):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    handle = os.open(root, flags)
    try:
        for part in parts:
            try:
                child = os.open(part, flags, dir_fd=handle)
            except FileNotFoundError:
                try:
                    os.mkdir(part, dir_fd=handle, mode=0o755)
                except FileExistsError:
                    pass
                os.fsync(handle)
                child = os.open(part, flags, dir_fd=handle)
            os.close(handle)
            handle = child
        yield handle
    finally:
        os.close(handle)


def _read_entry(directory: int, name: str) -> bytes | None:
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise OSError(f'Projection is not a regular file: {name}')
        return stream.read()


def _materialize(base, relative, original, content):
    path = local_path(relative)
    with _directory(base, path.parts[:-1]) as directory:
        current = _read_entry(directory, path.name)
        if current == content:
            return
        if current != original:
            raise OSError(f'File changed during projection: {base}/{relative}')
        if content is None:
            os.unlink(path.name, dir_fd=directory)
        else:
            temporary = f'.flowkit-{uuid4().hex}'
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
            fd = os.open(temporary, flags, 0o666, dir_fd=directory)
            try:
                with os.fdopen(fd, 'wb') as stream:
                    if current is not None:
                        mode = os.stat(path.name, dir_fd=directory, follow_symlinks=False).st_mode
                        os.fchmod(stream.fileno(), stat.S_IMODE(mode) & 0o777)
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                if current is None:
                    os.link(temporary, path.name, src_dir_fd=directory, dst_dir_fd=directory)
                else:
                    if _read_entry(directory, path.name) != original:
                        raise OSError(f'File changed during projection: {base}/{relative}')
                    os.replace(temporary, path.name, src_dir_fd=directory, dst_dir_fd=directory)
            finally:
                try:
                    os.unlink(temporary, dir_fd=directory)
                except FileNotFoundError:
                    pass
        os.fsync(directory)


class Database:
    def __init__(self, workspace: str | Path, *, create: bool = False) -> None:
        from .workspace_format import initialize, require

        self.root = Path(workspace).resolve()
        self.folder = self.root / '.flowkit' / 'v2'
        self.path = self.folder / 'workspace.sqlite3'
        fresh = create and not self.path.exists()
        if fresh:
            self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not create and not self.path.is_file():
            raise FlowError('workspace_missing', f'Initialize a FlowKit workspace first: {self.root}',
                            workspace=str(self.root))
        self.db = sqlite3.connect(self.path, isolation_level=None, timeout=30)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.execute('PRAGMA foreign_keys=ON')
            self.db.execute('PRAGMA synchronous=FULL')
            if fresh:
                # Another initializer may have completed while this connection opened.
                self.db.execute('BEGIN IMMEDIATE')
                if self.db.execute('SELECT 1 FROM sqlite_schema LIMIT 1').fetchone() is None:
                    initialize(self.db)
                else:
                    require(self.db, write=True)
                self.db.commit()
            else:
                require(self.db, write=create)
        except BaseException:
            self.db.close()
            raise

    def close(self) -> None:
        self.db.close()

    def snapshot(self, raw: bytes) -> str:
        key = digest(raw)
        self.db.execute('INSERT OR IGNORE INTO snapshots VALUES (?,?)', (key, raw))
        return key

    def captured(self, key: str) -> bytes:
        row = self.db.execute('SELECT content FROM snapshots WHERE digest=?', (key,)).fetchone()
        if row is None:
            raise FlowError('snapshot_missing', f'Missing historical snapshot: {key}', digest=key)
        raw = row['content']
        if digest(raw) != key:
            raise FlowError('snapshot_corrupt', f'Historical snapshot digest differs: {key}', digest=key)
        return raw

    def snapshot_path(self, key: str) -> Path:
        if len(key) != 64 or any(char not in '0123456789abcdef' for char in key):
            raise FlowError('invalid_digest', f'Invalid snapshot digest: {key}')
        return self.folder / 'snapshots' / key

    def export_snapshot(self, key: str) -> Path:
        path = self.snapshot_path(key)
        relative = path.relative_to(self.folder).as_posix()
        raw = self.captured(key)
        current = _read_optional(self.folder, relative)
        if current == raw:
            return path
        if current is not None:
            raise FlowError('snapshot_corrupt', f'Exported snapshot digest differs: {key}', path=str(path))
        try:
            _materialize(self.folder, relative, None, raw)
        except OSError as exc:
            if _read_optional(self.folder, relative) != raw:
                raise FlowError('snapshot_export_failed', f'Cannot export historical snapshot: {key}',
                                path=str(path)) from exc
        return path

    def stage(self, base: str | Path, path: str, original: bytes | None, content: bytes | None) -> None:
        if not self.db.in_transaction:
            raise RuntimeError('File intents require an open write transaction')
        relative = local_path(path).as_posix()
        base = _owner_root(base)
        existing = self.db.execute('SELECT original, content FROM outbox WHERE root=? AND path=?',
                                   (base, relative)).fetchone()
        if existing is not None:
            if existing['content'] != original:
                raise FlowError('projection_conflict', f'Conflicting file intents: {base}/{relative}')
            original = existing['original']
        current = _read_optional(base, relative)
        if current != original:
            raise FlowError('source_changed', f'File changed before commit: {base}/{relative}',
                            path=str(Path(base) / relative), expected_digest=_digest_or_none(original),
                            actual_digest=_digest_or_none(current))
        if original == content:
            self.db.execute('DELETE FROM outbox WHERE root=? AND path=?', (base, relative))
            return
        self.db.execute('''INSERT INTO outbox VALUES (?,?,?,?) ON CONFLICT(root,path)
                        DO UPDATE SET content=excluded.content''', (base, relative, original, content))

    def pending_paths(self) -> list[str]:
        return [str(Path(row['root']) / row['path']) for row in
                self.db.execute('SELECT root,path FROM outbox ORDER BY root,path')]

    def pending_content(self, base: str | Path, path: str) -> tuple[bool, bytes | None]:
        row = self.db.execute('SELECT content FROM outbox WHERE root=? AND path=?',
                              (os.path.abspath(base), local_path(path).as_posix())).fetchone()
        return (False, None) if row is None else (True, row['content'])

    def verify_intents(self) -> None:
        for row in self.db.execute('SELECT * FROM outbox'):
            base, relative = _owner_root(row['root']), row['path']
            current = _read_optional(base, relative)
            if current != row['original']:
                path = str(Path(base) / relative)
                raise FlowError('source_changed', f'File changed before commit: {path}', path=path,
                                expected_digest=_digest_or_none(row['original']),
                                actual_digest=_digest_or_none(current))

    def synchronize(self) -> None:
        if not self.db.in_transaction:
            raise RuntimeError('Projection recovery requires the workspace writer transaction')
        updates = list(self.db.execute('SELECT * FROM outbox ORDER BY root,path'))
        pending = self.pending_paths()
        conflicts = []
        for row in updates:
            location = str(Path(row['root']) / row['path'])
            try:
                current = _read_optional(_owner_root(row['root']), row['path'])
            except (OSError, FlowError) as exc:
                conflicts.append({'path': location, 'message': str(exc),
                                  'expected_digest': _digest_or_none(row['original'])})
                continue
            if current not in (row['original'], row['content']):
                conflicts.append({'path': location, 'expected_digest': _digest_or_none(row['original']),
                                  'actual_digest': _digest_or_none(current)})
        if conflicts:
            raise FlowError('publication_pending', 'Committed file projection conflicts with local files',
                            paths=pending, conflicts=conflicts, committed=True)
        for row in updates:
            try:
                _materialize(row['root'], row['path'], row['original'], row['content'])
            except (OSError, FlowError) as exc:
                location = str(Path(row['root']) / row['path'])
                raise FlowError('publication_pending', f'Committed file projection could not finish: {location}',
                                paths=pending, conflicts=[{'path': location, 'message': str(exc)}],
                                committed=True) from exc
        self.db.execute('DELETE FROM outbox')

    @contextmanager
    def transaction(self, *, write: bool = True, recover: bool = True):
        from .workspace_format import require

        try:
            self.db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            require(self.db, write=write)
            if recover and self.pending_paths():
                if not write:
                    self.db.rollback()
                    self.db.execute('BEGIN IMMEDIATE')
                    require(self.db, write=True)
                self.synchronize()
            yield self
            if write and recover:
                self.verify_intents()
            self.db.commit()
        except BaseException as exc:
            self.db.rollback()
            if isinstance(exc, sqlite3.OperationalError) and (getattr(exc, 'sqlite_errorcode', 0) in (5, 6)
                                                              or 'database is locked' in str(exc)):
                raise FlowError('busy', 'Workspace could not acquire its SQLite lock within 30 seconds') from exc
            raise
        if write and recover and self.pending_paths():
            try:
                with self.transaction(write=True, recover=False):
                    self.synchronize()
            except FlowError as exc:
                if exc.code != 'busy':
                    raise
                raise FlowError('publication_pending', 'Command committed and projection awaits the workspace lock',
                                paths=self.pending_paths(), committed=True) from exc
