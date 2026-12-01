"""Workspace format discovery and adoption of the known unmarked layout."""
from __future__ import annotations

from contextlib import closing
from functools import lru_cache
import os
from pathlib import Path
import sqlite3
from types import SimpleNamespace
from uuid import uuid4

from .database import _SCHEMA, digest, encoded
from .errors import FlowError


APPLICATION_ID = 0x464C4B54
FORMAT_VERSION = 1
_ADDITIONS = (
    '''CREATE TABLE IF NOT EXISTS workspace_adoption (
        id INTEGER PRIMARY KEY CHECK(id=1), schema_digest TEXT NOT NULL,
        backup_path TEXT NOT NULL, backup_digest TEXT NOT NULL
    )''',
    '''CREATE TABLE IF NOT EXISTS workspace_upgrades (
        id TEXT PRIMARY KEY, receipt TEXT NOT NULL
    )''',
)


def _legacy_tables(connection: sqlite3.Connection) -> None:
    from .journal import initialize as initialize_journal
    from .registry import Registry

    for sql in _SCHEMA:
        connection.execute(sql)
    store = SimpleNamespace(db=connection)
    Registry.initialize(store)
    initialize_journal(store)


def _stamp(connection: sqlite3.Connection) -> None:
    for sql in _ADDITIONS:
        connection.execute(sql)
    connection.execute(f'PRAGMA application_id={APPLICATION_ID}')
    connection.execute(f'PRAGMA user_version={FORMAT_VERSION}')


def initialize(connection: sqlite3.Connection) -> None:
    _legacy_tables(connection)
    _stamp(connection)


def _schema_digest(connection: sqlite3.Connection) -> str:
    rows = connection.execute('''SELECT type,name,tbl_name,sql FROM sqlite_schema
        WHERE substr(name,1,7) != 'sqlite_' ORDER BY type,name''')
    return digest(encoded([tuple(row) for row in rows]).encode())


@lru_cache(maxsize=None)
def _known_schema(version: int) -> str:
    with closing(sqlite3.connect(':memory:')) as connection:
        {0: _legacy_tables, FORMAT_VERSION: initialize}[version](connection)
        return _schema_digest(connection)


def describe(connection: sqlite3.Connection) -> dict:
    application_id = connection.execute('PRAGMA application_id').fetchone()[0]
    version = connection.execute('PRAGMA user_version').fetchone()[0]
    schema = _schema_digest(connection)
    status = 'unknown'
    if application_id == 0 and version == 0 and schema == _known_schema(0):
        status = 'legacy'
    elif application_id == APPLICATION_ID:
        if version > FORMAT_VERSION:
            status = 'future'
        elif version == FORMAT_VERSION and schema == _known_schema(version):
            status = 'current'
    return {'status': status, 'application_id': application_id, 'format_version': version,
            'schema_digest': schema}


def require(connection: sqlite3.Connection, *, write: bool) -> None:
    info = describe(connection)
    if info['status'] in {'unknown', 'future'}:
        raise FlowError('unsupported_workspace_format', 'Workspace format is unsupported', **info)
    if write and info['status'] == 'legacy':
        raise FlowError('workspace_adoption_required', 'Adopt the legacy workspace before writing', **info,
                        command=f"flowkit workspace adopt --expected-schema {info['schema_digest']}")


def _location(workspace: Path) -> Path:
    path = workspace / '.flowkit' / 'v2' / 'workspace.sqlite3'
    if not path.is_file():
        raise FlowError('workspace_missing', f'Workspace database does not exist: {path}', workspace=str(workspace))
    return path


def _readonly(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, isolation_level=None, timeout=30)


def inspect(workspace: Path) -> dict:
    from flowkit import __version__

    path = _location(workspace)
    try:
        with closing(_readonly(path)) as connection:
            connection.execute('BEGIN')
            info = describe(connection)
            if info['status'] in {'legacy', 'current'}:
                info['pending_paths'] = [str(Path(root) / relative) for root, relative in connection.execute(
                    'SELECT root,path FROM outbox ORDER BY root,path')]
    except sqlite3.DatabaseError as exc:
        info = {'status': 'unknown', 'application_id': None, 'format_version': None,
                'schema_digest': None, 'reason': str(exc)}
    return {'workspace': str(workspace), 'runtime_version': __version__, **info}


def _file_digest(path: Path) -> str:
    # Stream the file to keep adoption independent of workspace size.
    from hashlib import sha256

    checksum = sha256()
    with path.open('rb') as stream:
        while raw := stream.read(1024 * 1024):
            checksum.update(raw)
    return checksum.hexdigest()


def _backup(path: Path, expected_schema: str) -> tuple[Path, str]:
    directory = path.parent / 'backups'
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.resolve() != directory:
        raise FlowError('workspace_backup_failed', 'Backup directory must be physically inside the workspace',
                        path=str(directory))
    identifier = uuid4().hex
    temporary = directory / f'.adopt-{identifier}.sqlite3'
    destination = directory / f'before-adopt-{identifier}.sqlite3'
    try:
        with closing(_readonly(path)) as source, closing(sqlite3.connect(temporary)) as target:
            source.backup(target)
            if describe(target)['schema_digest'] != expected_schema:
                raise FlowError('workspace_backup_failed', 'Backup schema does not match the pre-adoption workspace')
        checksum = _file_digest(temporary)
        with temporary.open('rb') as stream:
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
        for parent in (directory, directory.parent):
            descriptor = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        return destination, checksum
    finally:
        temporary.unlink(missing_ok=True)


def adopt(workspace: Path, expected_schema: str) -> dict:
    path = _location(workspace)
    with closing(sqlite3.connect(path.as_uri() + '?mode=rw', uri=True, isolation_level=None, timeout=30)) as writer:
        writer.execute('BEGIN IMMEDIATE')
        info = describe(writer)
        if info['status'] == 'current':
            previous = writer.execute('SELECT schema_digest,backup_path,backup_digest FROM workspace_adoption').fetchone()
            if previous is None:
                raise FlowError('workspace_not_legacy', 'Workspace is already initialized in the current format', **info)
            schema, backup, checksum = previous
            if expected_schema != schema:
                raise FlowError('stale_workspace_schema', 'Expected legacy schema fingerprint differs',
                                expected_schema=expected_schema, schema_digest=schema)
            if not Path(backup).is_file() or _file_digest(Path(backup)) != checksum:
                raise FlowError('workspace_backup_failed', 'The recorded adoption backup is missing or changed',
                                backup_path=backup, backup_digest=checksum)
            writer.commit()
            return {'adopted': False, 'format_version': FORMAT_VERSION, 'schema_digest': schema,
                    'backup_path': backup, 'backup_digest': checksum}
        if info['status'] != 'legacy':
            require(writer, write=True)
        schema = info['schema_digest']
        if schema != expected_schema:
            raise FlowError('stale_workspace_schema', 'Expected legacy schema fingerprint differs',
                            expected_schema=expected_schema, schema_digest=schema)
        if writer.execute('SELECT 1 FROM outbox LIMIT 1').fetchone() is not None:
            raise FlowError('workspace_projection_pending', 'Finish file projection using the previous FlowKit first',
                            command='flowkit workspace sync')
        if writer.execute('PRAGMA journal_mode').fetchone()[0] != 'delete':
            raise FlowError('unsupported_workspace_format', 'Legacy adoption requires the original DELETE journal mode')
        backup, checksum = _backup(path, schema)
        _stamp(writer)
        writer.execute('INSERT INTO workspace_adoption VALUES (1,?,?,?)', (schema, str(backup), checksum))
        writer.commit()
    return {'adopted': True, 'format_version': FORMAT_VERSION, 'schema_digest': schema,
            'backup_path': str(backup), 'backup_digest': checksum}
