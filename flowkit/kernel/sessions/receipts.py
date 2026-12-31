"""Receipts of requests, so that a repeated request returns its first result instead of acting again.

An area names a namespace, normally one per session, and keeps the receipt in the transaction that
carries the request out.
"""

from __future__ import annotations

from hashlib import sha256
import json
import sqlite3
from typing import Any, Mapping

from ..errors import KernelError
from ..io.store import Area
from ..schema import json_text

RECEIPTS = Area("receipts", ((
    """CREATE TABLE receipts (
        namespace TEXT NOT NULL, request_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
        result TEXT NOT NULL, PRIMARY KEY(namespace, request_id))""",
),))


def fingerprint(value: object) -> str:
    """Hash JSON data independently of the order of keys; sets count as sorted lists."""
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"),
                      default=sorted)
    return sha256(text.encode("utf-8")).hexdigest()


def check_request_id(request_id: str) -> None:
    """Require a request ID that can be repeated exactly."""
    if not request_id.strip() or not request_id.isprintable() or len(request_id) > 256:
        raise KernelError("invalid_request_id", "Supply a request_id of 1 to 256 printable characters.")


def replayed(db: sqlite3.Connection, namespace: str, request_id: str, effect: str) -> dict[str, Any] | None:
    """Return the saved result when a request is repeated, marked with ``replayed: true``.

    ``effect`` is the fingerprint of what the request asks for. The same ID with another effect
    is refused.
    """
    row = db.execute("SELECT fingerprint, result FROM receipts WHERE namespace = ? AND request_id = ?",
                     (namespace, request_id)).fetchone()
    if row is None:
        return None
    if row["fingerprint"] != effect:
        raise KernelError("request_id_conflict", "This request_id already belongs to a different request.",
                          request_id=request_id)
    return {**json.loads(row["result"]), "replayed": True}


def save_receipt(db: sqlite3.Connection, namespace: str, request_id: str, effect: str,
                 result: Mapping[str, Any]) -> None:
    """Remember the result of a request in the transaction that carries it out."""
    db.execute("INSERT INTO receipts (namespace, request_id, fingerprint, result) VALUES (?, ?, ?, ?)",
               (namespace, request_id, effect, json_text(dict(result))))
