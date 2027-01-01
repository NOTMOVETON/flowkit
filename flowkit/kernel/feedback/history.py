"""A short command history, isolated by project and session. No result or free text is logged."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import time
from typing import Any, Mapping

from ..io.store import Area, Store, session_key
from ..schema import json_text

_KEEP = 30
_LIFETIME = 7 * 24 * 3600
_TABLES = Area("command_history", ((
    """CREATE TABLE command_history (
        seq INTEGER PRIMARY KEY, session TEXT NOT NULL, recorded REAL NOT NULL, details TEXT NOT NULL)""",
    "CREATE INDEX command_history_session ON command_history(session, seq)",
    "CREATE INDEX command_history_time ON command_history(recorded)",
),))


def _summary(args: Mapping[str, Any], properties: Mapping[str, Any]) -> dict[str, Any]:
    """Keep switches and predefined text choices from the command declaration.

    Reading every secret before every command would make even an ordinary lookup depend on both stores.
    Hide arbitrary text, numbers and containers before they reach SQLite.
    """
    shown: dict[str, Any] = {}
    for key, schema in properties.items():
        if key not in args:
            continue
        value = args[key]
        if schema.get("type") == "boolean" or (isinstance(value, str) and value in schema.get("enum", ())):
            shown[key] = value
        else:
            shown[key] = "[hidden]"
    return shown


def record(store: Store, session: str, command: str, args: Mapping[str, Any], properties: Mapping[str, Any],
           code: str | None, duration_ms: int) -> None:
    """Append one completed command and expire old rows in the same transaction."""
    now = time.time()
    key = session_key(session)
    details = {"time": datetime.fromtimestamp(now, timezone.utc).isoformat(), "command": command,
               "args": _summary(args, properties), "ok": code is None, **({"code": code} if code else {}),
               "duration_ms": duration_ms}
    with store.transaction(_TABLES) as db:
        db.execute("INSERT INTO command_history(session, recorded, details) VALUES (?, ?, ?)",
                   (key, now, json_text(details)))
        db.execute("DELETE FROM command_history WHERE recorded < ?", (now - _LIFETIME,))
        db.execute("""DELETE FROM command_history WHERE seq IN (
                      SELECT seq FROM command_history WHERE session = ? ORDER BY seq DESC LIMIT -1 OFFSET ?)""",
                   (key, _KEEP))


def recent(store: Store, session: str) -> list[dict[str, Any]]:
    """Read the retained commands of one session, oldest first, even before the next cleanup."""
    with store.transaction(_TABLES, write=False) as db:
        rows = db.execute("""SELECT details FROM command_history WHERE session = ? AND recorded >= ?
                             ORDER BY seq DESC LIMIT ?""", (session_key(session), time.time() - _LIFETIME, _KEEP))
        return list(reversed([json.loads(row["details"]) for row in rows]))
