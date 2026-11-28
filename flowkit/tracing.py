"""Opt-in CLI diagnostics stored outside the user's workspace."""

import os
from pathlib import Path
import sqlite3
import uuid

from .storage_error import FlowError
from .yamlio import dump, load


def database_path():
    directory = Path(os.environ.get("XDG_STATE_HOME") or "~/.local/state").expanduser()
    if not directory.is_absolute():
        directory = Path.home() / ".local/state"
    return directory / "flowkit" / "trace.sqlite3"


class Trace:
    def __init__(self, workspace, *, create):
        self.workspace = str(Path(workspace).resolve())
        path = database_path()
        if path.resolve().is_relative_to(self.workspace):
            raise FlowError("Set XDG_STATE_HOME to a directory outside this workspace for local traces")
        if not create and not path.is_file():
            raise FlowError("No local trace database")
        if create:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fd = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
            os.close(fd)
        self.db = sqlite3.connect(path, timeout=15)
        self.db.row_factory = sqlite3.Row
        if create:
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS calls (
                    id TEXT PRIMARY KEY, parent TEXT, workspace TEXT NOT NULL,
                    actor TEXT, operation TEXT NOT NULL, args TEXT NOT NULL,
                    started TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, response TEXT
                );
                CREATE INDEX IF NOT EXISTS trace_parent ON calls(parent);
            """)

    def start(self, parent, actor, operation, arguments):
        if parent and not self.db.execute(
            "SELECT 1 FROM calls WHERE id=? AND workspace=?", (parent, self.workspace)
        ).fetchone():
            raise FlowError("Unknown trace parent for this workspace")
        identifier = str(uuid.uuid4())
        with self.db:
            self.db.execute(
                "INSERT INTO calls(id,parent,workspace,actor,operation,args) VALUES(?,?,?,?,?,?)",
                (identifier, parent, self.workspace, actor, operation, dump(arguments)),
            )
        return identifier

    def finish(self, identifier, response):
        with self.db:
            self.db.execute("UPDATE calls SET response=? WHERE id=?", (dump(response), identifier))

    def show(self, identifier, details):
        # Keep the tree flat on the wire: parent IDs survive arbitrarily deep delegation.
        rows = self.db.execute("""
            WITH RECURSIVE tree(id,depth) AS (
                SELECT id,0 FROM calls WHERE id=?
                UNION ALL SELECT c.id,t.depth+1 FROM calls c JOIN tree t ON c.parent=t.id
            )
            SELECT c.id,c.parent,c.workspace,c.actor,c.operation,c.started,c.args,c.response,t.depth
            FROM tree t JOIN calls c ON c.id=t.id ORDER BY t.depth,c.rowid
        """, (identifier,))
        calls = []
        for row in rows:
            item = {key: row[key] for key in ("id", "parent", "depth", "actor", "operation", "started")}
            response = load(row["response"]) if row["response"] is not None else None
            item["status"] = ("incomplete" if response is None else "ok" if response["ok"] else "error")
            if details:
                item.update(arguments=load(row["args"]), response=response, workspace=row["workspace"])
            calls.append(item)
        if not calls:
            raise FlowError("Unknown local trace ID")
        return {"calls": calls}
