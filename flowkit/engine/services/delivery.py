"""Remember only the instructions an adapter confirmed delivering."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from ..model import EngineError
from .store import deserialize, serialize, transaction, validate_session


class SessionStore:
    """A session controls its own acknowledged fragments within one project."""

    def __init__(self, root: Path):
        self.root = root

    def received(self, session_id: str) -> dict[str, str]:
        validate_session(session_id)
        with transaction(self.root, write=False) as db:
            return dict(
                db.execute(
                    "SELECT scope, digest FROM delivered WHERE session=?", (session_id,)
                )
            )

    def prepare(self, session_id: str, delivered: dict[str, str]) -> dict[str, str]:
        """Associate the exact render with a one-use transport token."""
        validate_session(session_id)
        if not isinstance(delivered, dict) or any(
            not isinstance(key, str) or not key or not isinstance(value, str) or not value
            for key, value in delivered.items()
        ):
            raise EngineError("invalid_delivery", "Expected named context fragments and digests.")
        if not delivered:
            return {}
        token = uuid4().hex
        with transaction(self.root) as db:
            db.execute(
                "INSERT INTO pending (token, session, payload) VALUES (?, ?, ?)",
                (token, session_id, serialize(delivered)),
            )
            # A disconnected adapter may leave tokens behind. Dropping old tokens
            # merely makes the corresponding fragments eligible for delivery again.
            db.execute(
                """DELETE FROM pending WHERE seq IN (
                    SELECT seq FROM pending WHERE session=? ORDER BY seq DESC LIMIT -1 OFFSET 256
                )""",
                (session_id,),
            )
        return {"token": token}

    def acknowledge(self, session_id: str, delivered: dict[str, str]) -> None:
        validate_session(session_id)
        if delivered == {}:
            return
        if (
            not isinstance(delivered, dict)
            or set(delivered) != {"token"}
            or not isinstance(delivered["token"], str)
            or not delivered["token"].isascii()
            or len(delivered["token"]) != 32
        ):
            raise EngineError("invalid_delivery", "Expected an opaque delivery token.")
        with transaction(self.root) as db:
            row = db.execute(
                "SELECT seq, payload FROM pending WHERE session=? AND token=?",
                (session_id, delivered["token"]),
            ).fetchone()
            if row is None:
                return
            # A delayed response may contribute a missing scope, but it cannot
            # supersede a later confirmed render of that same scope.
            db.executemany(
                """INSERT INTO delivered (session, scope, digest, seq) VALUES (?, ?, ?, ?)
                   ON CONFLICT(session, scope) DO UPDATE SET
                   digest=excluded.digest, seq=excluded.seq WHERE excluded.seq > delivered.seq""",
                (
                    (session_id, scope, value, row["seq"])
                    for scope, value in deserialize(row["payload"]).items()
                ),
            )
            db.execute("DELETE FROM pending WHERE seq=?", (row["seq"],))

    def reset(self, session_id: str) -> None:
        validate_session(session_id)
        with transaction(self.root) as db:
            db.execute("DELETE FROM pending WHERE session=?", (session_id,))
            db.execute("DELETE FROM delivered WHERE session=?", (session_id,))
