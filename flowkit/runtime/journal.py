"""Append-only command history shared by the dispatcher and explicit reports."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from .contracts import Data
from .errors import FlowError

if TYPE_CHECKING:
    from .database import Database
    from .operations import Request

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS journal_prepared (
        sequence INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE,
        session TEXT, parent_call TEXT, data TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS journal_sessions (
        id TEXT PRIMARY KEY, project TEXT NOT NULL, route TEXT NOT NULL,
        parent TEXT REFERENCES journal_sessions(id),
        parent_call TEXT REFERENCES journal_prepared(id),
        opening_call TEXT NOT NULL REFERENCES journal_prepared(id)
    )""",
    """CREATE TABLE IF NOT EXISTS journal_committed (
        sequence INTEGER PRIMARY KEY, call_id TEXT NOT NULL UNIQUE REFERENCES journal_prepared(id),
        session TEXT REFERENCES journal_sessions(id), data TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS journal_requests (
        id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL,
        call_id TEXT NOT NULL REFERENCES journal_committed(call_id)
    )""",
    """CREATE TABLE IF NOT EXISTS journal_responses (
        call_id TEXT PRIMARY KEY REFERENCES journal_prepared(id), exit_code INTEGER NOT NULL,
        stdout BLOB NOT NULL, stderr BLOB NOT NULL, envelope TEXT NOT NULL, projection TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS journal_delivery (
        call_id TEXT PRIMARY KEY REFERENCES journal_responses(call_id), data TEXT NOT NULL
    )""",
    'CREATE INDEX IF NOT EXISTS journal_session_parents ON journal_sessions(parent)',
    'CREATE INDEX IF NOT EXISTS journal_prepared_session ON journal_prepared(session)',
    'CREATE INDEX IF NOT EXISTS journal_committed_session ON journal_committed(session)',
)


def _json(value: Data) -> str:
    return json.dumps(value, separators=(',', ':'), allow_nan=False)


def identifier() -> str:
    return uuid4().hex


def initialize(database: Database) -> None:
    for statement in _SCHEMA:
        database.db.execute(statement)


@dataclass(frozen=True)
class Session:
    id: str
    project: str
    route: list[str]
    parent: str | None
    parent_call: str | None
    opening_call: str


@dataclass(frozen=True)
class CallEvent:
    result: Data = None
    error: dict[str, Data] | None = None
    text: str | None = None
    fragments: list[dict[str, Data]] = field(default_factory=list)
    post_state: dict[str, Data] = field(default_factory=dict)
    replay_of: str | None = None
    pending_paths: list[str] = field(default_factory=list)
    definitions: list[dict[str, Data]] = field(default_factory=list)

    def data(self) -> dict[str, Data]:
        return {
            'result': self.result, 'error': self.error, 'text': self.text, 'fragments': self.fragments,
            'post_state': self.post_state, 'replay_of': self.replay_of,
            'pending_paths': self.pending_paths, 'definitions': self.definitions,
        }


@dataclass(frozen=True)
class ExecutionResult:
    exit_code: int
    stdout: str
    stderr: str
    envelope: dict[str, Data]
    _call_id: str | None = field(default=None, repr=False, compare=False)
    _workspace: Path | None = field(default=None, repr=False, compare=False)


def session(database: Database, key: str) -> Session:
    row = database.db.execute('SELECT * FROM journal_sessions WHERE id=?', (key,)).fetchone()
    if row is None:
        raise FlowError('unknown_session', f'Unknown session: {key}', session=key)
    return Session(row['id'], row['project'], json.loads(row['route']), row['parent'],
                   row['parent_call'], row['opening_call'])


def start_session(database: Database, value: Session) -> None:
    database.db.execute(
        'INSERT INTO journal_sessions VALUES (?,?,?,?,?,?)',
        (value.id, value.project, _json(value.route), value.parent, value.parent_call, value.opening_call),
    )


def opening_result(database: Database, value: Session) -> dict:
    row = database.db.execute('SELECT data FROM journal_committed WHERE call_id=?',
                              (value.opening_call,)).fetchone()
    result = json.loads(row['data']).get('result') if row is not None else None
    return result if isinstance(result, dict) else {}


def delivered_base(database: Database, value: Session) -> list[dict]:
    """Only reuse base fragments from this session's successfully delivered opening."""
    row = database.db.execute(
        '''SELECT c.data AS event, d.data AS delivery FROM journal_committed c
           JOIN journal_responses r ON r.call_id=c.call_id
           JOIN journal_delivery d ON d.call_id=c.call_id
           WHERE c.call_id=? AND r.exit_code=0''', (value.opening_call,),
    ).fetchone()
    if row is None or json.loads(row['delivery']).get('status') != 'written':
        return []
    return [part for part in json.loads(row['event'])['fragments'] if part.get('session_base')]


def parent_call(database: Database, call_id: str, keys: set[str]) -> None:
    row = database.db.execute('SELECT session FROM journal_committed WHERE call_id=?', (call_id,)).fetchone()
    if row is None:
        raise FlowError('unknown_call', f'Unknown parent call: {call_id}', call_id=call_id)
    if row['session'] not in keys:
        raise FlowError('session_scope', f'Parent call is outside the selected session scope: {call_id}',
                        call_id=call_id, call_session=row['session'])


def prepare_call(database: Database, call_id: str, request: Request,
                 active_session: str | None) -> None:
    files = [
        {'role': file.role, 'path': file.path, 'digest': database.snapshot(file.raw)}
        for file in request.files
    ]
    data = {
        'argv': list(request.argv), 'cwd': str(request.cwd), 'format': request.format,
        'operation': request.operation.name, 'arguments': request.arguments, 'input_files': files,
        'request_id': request.request_id,
    }
    database.db.execute(
        'INSERT INTO journal_prepared(id,session,parent_call,data) VALUES (?,?,?,?)',
        (call_id, active_session, request.parent_call, _json(data)),
    )


def record_call(database: Database, call_id: str, active_session: str | None, event: CallEvent) -> None:
    database.db.execute(
        'INSERT INTO journal_committed(call_id,session,data) VALUES (?,?,?)',
        (call_id, active_session, _json(event.data())),
    )


def fingerprint(request: Request) -> str:
    """Transport/session fields and the locations of YAML payload files do not set the effect."""
    data = {
        'operation': request.operation.name,
        'arguments': request.arguments,
        'files': sorted((file.role, hashlib.sha256(file.raw).hexdigest()) for file in request.files),
    }
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def replay(database: Database, request_id: str, digest: str) -> tuple[str, str | None, CallEvent] | None:
    row = database.db.execute(
        """SELECT r.call_id, r.fingerprint, c.session, c.data FROM journal_requests r
           JOIN journal_committed c ON c.call_id=r.call_id WHERE r.id=?""",
        (request_id,),
    ).fetchone()
    if row is None:
        return None
    if row['fingerprint'] != digest:
        raise FlowError('request_id_conflict', f'Request ID was already used with different inputs: {request_id}',
                        request_id=request_id, original_call=row['call_id'])
    return row['call_id'], row['session'], CallEvent(**json.loads(row['data']))


def remember(database: Database, request_id: str, digest: str, call_id: str) -> None:
    database.db.execute('INSERT INTO journal_requests VALUES (?,?,?)', (request_id, digest, call_id))


def record_response(database: Database, call_id: str, response: ExecutionResult,
                    projection: str) -> None:
    database.db.execute(
        'INSERT INTO journal_responses VALUES (?,?,?,?,?,?)',
        (call_id, response.exit_code, response.stdout.encode('utf-8'), response.stderr.encode('utf-8'),
         _json(response.envelope), projection),
    )


def record_delivery(database: Database, call_id: str, data: dict[str, Data]) -> None:
    database.db.execute('INSERT INTO journal_delivery VALUES (?,?)', (call_id, _json(data)))


def history(database: Database, key: str) -> tuple[list[Session], list[dict]]:
    root = session(database, key)
    rows = database.db.execute(
        """WITH RECURSIVE tree(id) AS (
               SELECT id FROM journal_sessions WHERE id=?
               UNION ALL SELECT s.id FROM journal_sessions s JOIN tree t ON s.parent=t.id
           )
           SELECT s.* FROM journal_sessions s JOIN tree t ON t.id=s.id
           JOIN journal_prepared p ON p.id=s.opening_call ORDER BY p.sequence""",
        (root.id,),
    )
    sessions = [
        Session(r['id'], r['project'], json.loads(r['route']), r['parent'], r['parent_call'], r['opening_call'])
        for r in rows
    ]
    rows = database.db.execute(
        """WITH RECURSIVE tree(id) AS (
               SELECT id FROM journal_sessions WHERE id=?
               UNION ALL SELECT s.id FROM journal_sessions s JOIN tree t ON s.parent=t.id
           )
           SELECT p.id, p.parent_call, p.sequence AS prepared_sequence, p.data AS prepared,
                  c.sequence, c.data AS event, COALESCE(c.session,p.session) AS session,
                  r.exit_code,r.stdout,r.stderr,r.envelope,r.projection,d.data AS delivery
           FROM journal_prepared p
           LEFT JOIN journal_committed c ON c.call_id=p.id
           LEFT JOIN journal_responses r ON r.call_id=p.id
           LEFT JOIN journal_delivery d ON d.call_id=p.id
           JOIN tree t ON t.id=COALESCE(c.session,p.session)
           ORDER BY c.sequence IS NULL, c.sequence, p.sequence""",
        (root.id,),
    )
    calls = []
    for row in rows:
        call = dict(row)
        for field in ('prepared', 'event', 'envelope', 'delivery'):
            if call[field] is not None:
                call[field] = json.loads(call[field])
        calls.append(call)
    return sessions, calls
