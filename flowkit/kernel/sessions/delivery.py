"""Remember only the texts whose delivery to a session was confirmed."""

from __future__ import annotations

import json
import re
from typing import Mapping, Sequence
from uuid import uuid4

from ..context.document import Opening, TextDiagnostic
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
), (
    "ALTER TABLE pending ADD COLUMN texts TEXT NOT NULL DEFAULT '[]'",
    "ALTER TABLE pending ADD COLUMN opening TEXT",
    """CREATE TABLE text_diagnostics (
        session TEXT NOT NULL, identity TEXT NOT NULL, texts TEXT NOT NULL,
        seq INTEGER NOT NULL, PRIMARY KEY(session, identity))""",
    """CREATE TABLE openings (
        session TEXT PRIMARY KEY, opening TEXT NOT NULL, seq INTEGER NOT NULL)""",
)))


class Diagnostics(Opening):
    """Metadata for the texts confirmed by a session and its latest confirmed opening."""

    texts: list[TextDiagnostic]


class Delivery:
    """What each session of a project has confirmed receiving."""

    def __init__(self, store: Store) -> None:
        self._store = store

    def received(self, session: str | None) -> dict[str, str]:
        """Return the confirmed slots of a session."""
        key = session_key(session)
        with self._store.transaction(_TABLES, write=False) as db:
            return dict(db.execute("SELECT slot, digest FROM delivered WHERE session=?", (key,)).fetchall())

    def diagnostics(self, session: str | None) -> Diagnostics:
        """Return the latest confirmed version of each text and what the session last opened."""
        key = session_key(session)
        with self._store.transaction(_TABLES, write=False) as db:
            rows = db.execute("SELECT texts FROM text_diagnostics WHERE session=? ORDER BY seq, identity", (key,))
            texts = [text for row in rows for text in json.loads(row["texts"])]
            opening = db.execute("SELECT opening FROM openings WHERE session=?", (key,)).fetchone()
        return Diagnostics(texts=texts, **(json.loads(opening["opening"]) if opening else {}))

    def prepare(self, session: str | None, slots: Mapping[str, str], *, texts: Sequence[TextDiagnostic] = (),
                opening: Opening | None = None) -> str | None:
        """Note what an answer contains and return the token that confirms it.

        There is no token when the answer has nothing to remember.
        """
        key = session_key(session)
        if not slots and not texts and opening is None:
            return None
        token = uuid4().hex
        with self._store.transaction(_TABLES) as db:
            db.execute("INSERT INTO pending (token, session, slots, texts, opening) VALUES (?, ?, ?, ?, ?)",
                       (token, key, json_text(dict(slots)), json_text(list(texts)),
                        json_text(opening) if opening is not None else None))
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
            row = db.execute("SELECT seq, slots, texts, opening FROM pending WHERE session=? AND token=?",
                             (key, token)).fetchone()
            if row is None:
                return False
            # A late confirmation may add a missing slot but never replaces a newer text.
            db.executemany("""INSERT INTO delivered (session, slot, digest, seq) VALUES (?, ?, ?, ?)
                              ON CONFLICT(session, slot) DO UPDATE SET digest=excluded.digest, seq=excluded.seq
                              WHERE excluded.seq > delivered.seq""",
                           [(key, slot, digest, row["seq"]) for slot, digest in json.loads(row["slots"]).items()])
            groups: dict[str, list[TextDiagnostic]] = {}
            for item in json.loads(row["texts"]):
                identity = json_text([item["name"], item["extension"].partition("@")[0],
                                      item["instance"], item["skill"]])
                groups.setdefault(identity, []).append(item)
            db.executemany("""INSERT INTO text_diagnostics (session, identity, texts, seq) VALUES (?, ?, ?, ?)
                              ON CONFLICT(session, identity) DO UPDATE SET texts=excluded.texts, seq=excluded.seq
                              WHERE excluded.seq > text_diagnostics.seq""",
                           [(key, identity, json_text(items), row["seq"]) for identity, items in groups.items()])
            if row["opening"] is not None:
                db.execute("""INSERT INTO openings (session, opening, seq) VALUES (?, ?, ?)
                              ON CONFLICT(session) DO UPDATE SET opening=excluded.opening, seq=excluded.seq
                              WHERE excluded.seq > openings.seq""", (key, row["opening"], row["seq"]))
            db.execute("DELETE FROM pending WHERE seq=?", (row["seq"],))
        return True

    def reset(self, session: str | None) -> None:
        """Forget everything about a session, including tokens that were not confirmed yet."""
        key = session_key(session)
        with self._store.transaction(_TABLES) as db:
            db.execute("DELETE FROM pending WHERE session=?", (key,))
            db.execute("DELETE FROM delivered WHERE session=?", (key,))
            db.execute("DELETE FROM text_diagnostics WHERE session=?", (key,))
            db.execute("DELETE FROM openings WHERE session=?", (key,))
