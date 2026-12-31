"""Remember only the texts whose delivery to a session was confirmed."""

from __future__ import annotations

import json
import re
from typing import Mapping
from uuid import uuid4

from ..errors import KernelError
from ..io.store import Area, Store, session_key
from ..schema import json_text

_MAX_PENDING = 256
_TOKEN = re.compile(r"[0-9a-f]{32}")
_TABLES = Area("delivery", ((
    """CREATE TABLE pending (
        seq INTEGER PRIMARY KEY AUTOINCREMENT, token TEXT NOT NULL UNIQUE,
        session TEXT NOT NULL, slots TEXT NOT NULL)""",
    "CREATE INDEX pending_session ON pending(session, seq)",
    """CREATE TABLE delivered (
        session TEXT NOT NULL, slot TEXT NOT NULL, digest TEXT NOT NULL,
        seq INTEGER NOT NULL, PRIMARY KEY(session, slot))""",
),))


class Delivery:
    """What each session of a project has received, as ``slot -> digest of its text``."""

    def __init__(self, store: Store) -> None:
        self._store = store

    def received(self, session: str | None) -> dict[str, str]:
        """Return the confirmed slots of a session."""
        key = session_key(session)
        with self._store.transaction(_TABLES, write=False) as db:
            return dict(db.execute("SELECT slot, digest FROM delivered WHERE session=?", (key,)).fetchall())

    def prepare(self, session: str | None, slots: Mapping[str, str]) -> str | None:
        """Note what an answer contains and return the token that confirms it.

        There is no token when the answer has nothing to remember.
        """
        key = session_key(session)
        if not slots:
            return None
        token = uuid4().hex
        with self._store.transaction(_TABLES) as db:
            db.execute("INSERT INTO pending (token, session, slots) VALUES (?, ?, ?)",
                       (token, key, json_text(dict(slots))))
            # A lost connection leaves tokens behind. Without an old token its texts are only
            # delivered once more.
            db.execute("""DELETE FROM pending WHERE seq IN (
                              SELECT seq FROM pending WHERE session=? ORDER BY seq DESC LIMIT -1 OFFSET ?)""",
                       (key, _MAX_PENDING))
        return token

    def acknowledge(self, session: str | None, token: str) -> bool:
        """Confirm an answer. An unknown, used or forgotten token changes nothing."""
        key = session_key(session)
        if not isinstance(token, str) or not _TOKEN.fullmatch(token):
            raise KernelError("invalid_delivery", "Expected the token returned with a delivered text.")
        with self._store.transaction(_TABLES) as db:
            row = db.execute("SELECT seq, slots FROM pending WHERE session=? AND token=?", (key, token)).fetchone()
            if row is None:
                return False
            # A late confirmation may add a missing slot but never replaces a newer text.
            db.executemany("""INSERT INTO delivered (session, slot, digest, seq) VALUES (?, ?, ?, ?)
                              ON CONFLICT(session, slot) DO UPDATE SET digest=excluded.digest, seq=excluded.seq
                              WHERE excluded.seq > delivered.seq""",
                           [(key, slot, digest, row["seq"]) for slot, digest in json.loads(row["slots"]).items()])
            db.execute("DELETE FROM pending WHERE seq=?", (row["seq"],))
        return True

    def reset(self, session: str | None) -> None:
        """Forget everything about a session, including tokens that were not confirmed yet."""
        key = session_key(session)
        with self._store.transaction(_TABLES) as db:
            db.execute("DELETE FROM pending WHERE session=?", (key,))
            db.execute("DELETE FROM delivered WHERE session=?", (key,))
