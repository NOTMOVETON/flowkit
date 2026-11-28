"""Transactional records and reproducible, human-readable workspace views."""

import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile
from .storage_error import FlowError
from .yamlio import load, dump


def encode(value):
    return dump(value, canonical=True)


def pretty(value):
    return dump(value)


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def normalize_run(record):
    if record.get("status") == "needs_input":
        record["status"] = "waiting"
    return record


class Store:
    def __init__(self, workspace, create=False):
        self.root = Path(workspace).resolve()
        database = self.root / ".flowkit" / "state.sqlite3"
        if not create and not database.is_file():
            raise FlowError("Workspace is not initialized. Run flowkit init PATH.")
        database.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(database, timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS meta (version INTEGER NOT NULL);
            INSERT INTO meta SELECT 1 WHERE NOT EXISTS (SELECT 1 FROM meta);
            CREATE TABLE IF NOT EXISTS records (
                kind TEXT NOT NULL, id TEXT NOT NULL, data TEXT NOT NULL,
                PRIMARY KEY (kind, id)
            );
            CREATE TABLE IF NOT EXISTS materials (
                id TEXT NOT NULL, revision INTEGER NOT NULL, instance TEXT NOT NULL,
                data TEXT NOT NULL, PRIMARY KEY (id, revision)
            );
            CREATE TABLE IF NOT EXISTS requests (
                id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, result TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS exports (
                path TEXT PRIMARY KEY, digest TEXT NOT NULL
            );
        """)
        if self.db.execute("SELECT version FROM meta").fetchone()[0] != 1:
            raise FlowError("Unsupported workspace format version")

    def close(self):
        self.db.close()

    def get(self, kind, identifier):
        row = self.db.execute(
            "SELECT data FROM records WHERE kind=? AND id=?", (kind, identifier)
        ).fetchone()
        if row is None:
            raise FlowError(f"Unknown {kind}: {identifier}")
        record = load(row["data"])
        return normalize_run(record) if kind == "run" else record

    def find(self, kind, identifier):
        row = self.db.execute(
            "SELECT data FROM records WHERE kind=? AND id=?", (kind, identifier)
        ).fetchone()
        if row is None:
            return None
        record = load(row["data"])
        return normalize_run(record) if kind == "run" else record

    def list(self, kind):
        records = [load(row[0]) for row in self.db.execute(
            "SELECT data FROM records WHERE kind=? ORDER BY rowid", (kind,)
        )]
        return [normalize_run(record) for record in records] if kind == "run" else records

    def put(self, kind, identifier, data):
        self.db.execute(
            "INSERT INTO records VALUES (?,?,?) ON CONFLICT(kind,id) DO UPDATE SET data=excluded.data",
            (kind, identifier, encode(data)),
        )

    def material(self, identifier, revision=None):
        if revision is None:
            row = self.db.execute(
                "SELECT data FROM materials WHERE id=? ORDER BY revision DESC LIMIT 1",
                (identifier,),
            ).fetchone()
        else:
            row = self.db.execute(
                "SELECT data FROM materials WHERE id=? AND revision=?", (identifier, revision)
            ).fetchone()
        if row is None:
            raise FlowError(f"Unknown material revision: {identifier}@{revision or 'latest'}")
        return load(row[0])

    def materials(self, instance=None):
        query = """SELECT m.data FROM materials m
                   WHERE m.revision=(SELECT MAX(n.revision) FROM materials n WHERE n.id=m.id)"""
        args = ()
        if instance is not None:
            query += " AND m.instance=?"
            args = (instance,)
        return [load(row[0]) for row in self.db.execute(query + " ORDER BY m.id", args)]

    def _write_view(self, relative, content):
        path = self.root / relative
        if not path.resolve().is_relative_to(self.root):
            raise FlowError(f"Export path escapes workspace: {relative}")
        previous = self.db.execute("SELECT digest FROM exports WHERE path=?", (relative,)).fetchone()
        if path.exists():
            actual = path.read_text(encoding="utf-8")
            if actual == content:
                self.db.execute("INSERT OR REPLACE INTO exports VALUES (?,?)", (relative, digest(content)))
                return
            if previous is None or digest(actual) != previous[0]:
                raise FlowError(f"Edited or unmanaged view preserved: {relative}")
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".flowkit-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        self.db.execute("INSERT OR REPLACE INTO exports VALUES (?,?)", (relative, digest(content)))

    def sync(self):
        """Repair derived views after a committed operation or an interrupted export."""
        errors = []
        self.db.execute("BEGIN IMMEDIATE")
        try:
            views = {}
            for kind in ("instance", "run"):
                for record in self.list(kind):
                    views[f".flowkit/views/{kind}s/{record['id']}.yaml"] = pretty(record)
            from .packages import bundled_core
            core = bundled_core()
            installed = self.list("package")
            current = {package["manifest"]["id"]: package["id"] for package in installed}
            for package in installed:
                manifest = package["manifest"]
                prefix = f".flowkit/packages/{manifest['id']}/{manifest['version']}"
                for name, content in package["files"].items():
                    views[f"{prefix}/{name}"] = content
                is_core = package["id"] == core["id"] and package["files"] == core["files"]
                if current[manifest["id"]] != package["id"] and not is_core:
                    continue
                if "definitions" in (manifest.get("process") or {}):
                    if is_core:
                        for name, content in package["files"].items():
                            if name.startswith("skills/flowkit/"):
                                views[f".agents/{name}"] = content
                    continue
                if "exports" in manifest:
                    roots = [(name, f"skills/{name}") for name in manifest["exports"]]
                else:
                    skill_root = str(Path(manifest["skill"]).parent)
                    roots = [(Path(skill_root).name, skill_root)]
                for skill_name, skill_root in roots:
                    if skill_name == "flowkit":
                        errors.append("Skill name already owned by core: flowkit")
                        continue
                    for name, content in package["files"].items():
                        if name.startswith(skill_root + "/"):
                            suffix = name[len(skill_root) + 1:]
                            views[f".agents/skills/{skill_name}/{suffix}"] = content
            for row in self.db.execute("SELECT path,digest FROM exports").fetchall():
                relative = row["path"]
                if not relative.startswith(".agents/skills/") or relative in views:
                    continue
                path = self.root / relative
                try:
                    if not path.resolve().is_relative_to(self.root) or path.is_symlink():
                        raise FlowError(f"Unsafe obsolete view preserved: {relative}")
                    if path.exists():
                        if digest(path.read_text(encoding="utf-8")) != row["digest"]:
                            raise FlowError(f"Edited obsolete view preserved: {relative}")
                        path.unlink()
                        parent = path.parent
                        while parent != self.root / ".agents/skills":
                            try:
                                parent.rmdir()
                            except OSError:
                                break
                            parent = parent.parent
                    self.db.execute("DELETE FROM exports WHERE path=?", (relative,))
                except (OSError, UnicodeError, FlowError) as exc:
                    errors.append(str(exc))
            for row in self.db.execute("SELECT data FROM materials ORDER BY id,revision"):
                material = load(row[0])
                if not material.get("instance_file") and "view_path" not in material:
                    views[material["path"]] = material["markdown"]
            for path, content in views.items():
                try:
                    self._write_view(path, content)
                except (OSError, UnicodeError, FlowError) as exc:
                    errors.append(str(exc))
            from . import placement, state_files
            errors.extend(placement.sync(self))
            errors.extend(state_files.sync(self))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        return errors
