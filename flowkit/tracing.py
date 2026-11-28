"""CLI diagnostics stored outside the user's workspace."""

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
                CREATE INDEX IF NOT EXISTS trace_workspace ON calls(workspace);
                CREATE TABLE IF NOT EXISTS cli_requests (
                    call TEXT PRIMARY KEY, command TEXT NOT NULL, files TEXT
                );
                CREATE TABLE IF NOT EXISTS run_origins (
                    workspace TEXT NOT NULL, run TEXT NOT NULL, call TEXT NOT NULL,
                    PRIMARY KEY (workspace, run)
                );
            """)

    def start(self, parent, actor, operation, arguments, *, command, infer_parent=False):
        if infer_parent and not parent and isinstance(arguments, dict) and isinstance(arguments.get("run"), str):
            origin = self.db.execute(
                "SELECT call FROM run_origins WHERE workspace=? AND run=?",
                (self.workspace, arguments["run"]),
            ).fetchone()
            if origin:
                parent = origin["call"]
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
            self.db.execute("INSERT INTO cli_requests(call,command) VALUES(?,?)", (identifier, command))
        return identifier

    def finish(self, identifier, response, *, operation, files):
        with self.db:
            self.db.execute("UPDATE calls SET response=? WHERE id=?", (dump(response), identifier))
            if files:
                self.db.execute("UPDATE cli_requests SET files=? WHERE call=?", (dump(files), identifier))
            if not response["ok"] or operation not in {"run.start", "run.call", "run.context"}:
                return
            result = payload(response)
            if operation == "run.context" and "run" not in result:
                call = self.db.execute("SELECT args FROM calls WHERE id=?", (identifier,)).fetchone()
                run_id = load(call["args"])["run"]
            else:
                run = {"run.call": "child", "run.context": "run"}.get(operation)
                run_id = (result[run] if run else result)["id"]
            self.db.execute(
                "INSERT OR IGNORE INTO run_origins(workspace,run,call) VALUES(?,?,?)",
                (self.workspace, run_id, identifier),
            )

    def write_report(self, path):
        from .instruction_report import write

        # Serialize the export with trace writes in other CLI processes.
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            calls = self.db.execute(
                """SELECT c.id,c.parent,c.actor,c.operation,c.args,c.response,q.command,q.files
                   FROM calls c LEFT JOIN cli_requests q ON q.call=c.id
                   WHERE c.workspace=? ORDER BY c.rowid""",
                (self.workspace,),
            ).fetchall()
            write(path, Path(self.workspace), calls)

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


def payload(response):
    result = response["result"]
    return result["result"] if result.get("committed") is True and "result" in result else result
