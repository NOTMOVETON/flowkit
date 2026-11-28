"""Process execution records, lazy context and configurable extension connections."""

from datetime import datetime, timezone
from contextlib import ExitStack
from pathlib import Path
import shlex
import sys
import uuid

from . import guidance, materials, packages, placement, roadmaps, state_files, catalog_runtime as catalog
from . import instance_create
from .storage import Store, digest, encode, normalize_run
from .storage_error import FlowError
from .yamlio import load, dump


# Required and optional fields are also exposed by `flowkit operations`.
OPERATIONS = {
    "guide.get": ([], ["topic"]),
    "extension.install": (["path"], []),
    "extension.list": ([], []),
    "extension.describe": (["extension"], ["parameters", "skill"]),
    "instance.register": (["path"], []),
    "instance.list": ([], []),
    "instance.create": (["extension", "id", "path"], ["project"]),
    "instance.context": (["instance"], ["section", "source"]),
    "placement.context": (["instance"], ["role", "type"]),
    "state.read": (["instance"], ["roles"]),
    "state.save": (["instance", "documents"], []),
    "roadmap.context": (["instance", "entry"], ["work", "mode"]),
    "connection.describe": (["connection"], ["instance", "run", "skill", "caller_skill"]),
    "run.start": ([], ["instance", "extension", "parameters", "input", "input_file", "materials", "skill", "connection", "caller_skill"]),
    "run.list": ([], ["instance"]),
    "run.get": (["run"], []),
    "run.context": (["run"], []),
    "run.call": (["run", "revision"], ["connection", "input", "input_file", "materials", "skill", "wait"]),
    "run.advance": (["run", "revision", "action"], ["result", "result_file", "materials"]),
    "run.checkpoint": (["run", "revision", "note"], ["skill"]),
    "run.finish": (["run", "revision"], ["result", "result_file", "materials"]),
    "skill.context": (["skill"], ["run", "instance", "connection", "extension", "parameters", "input", "input_file", "materials", "caller_skill"]),
    "run.pause": (["run", "revision", "question"], []),
    "run.resume": (["run", "revision", "answer"], []),
    "run.cancel": (["run", "revision", "reason"], []),
    "material.add": (["path"], ["instance", "run"]),
    "material.place": (["instance", "path", "to"], ["role", "type", "metadata"]),
    "material.get": (["id", "revision"], ["instance"]),
    "material.describe": (["type"], ["instance", "extension", "run", "relations"]),
    "material.list": ([], ["instance", "run"]),
    "graph": (["id", "revision"], ["direction", "relation", "instance"]),
    "workspace.sync": ([], []),
}
READS = {"guide.get", "instance.list", "state.read", "placement.context", "roadmap.context", "extension.list", "extension.describe", "instance.context", "connection.describe",
         "run.list", "run.get", "run.context", "skill.context", "material.get", "material.describe", "material.list", "graph"}


def now():
    return datetime.now(timezone.utc).isoformat()


def nonempty(value, name):
    if not isinstance(value, str) or not value.strip():
        raise FlowError(f"{name} must be nonempty text")
    return value


def run_summary(run):
    summary = {key: run[key] for key in ("id", "instance", "package", "state", "status", "revision", "checkpoint", "parent")}
    if "origin" in run:
        summary["origin"] = run["origin"]
    return summary


def public_run(run):
    return {key: value for key, value in run.items()
            if key not in ("settings", "history", "input_snapshot", "result_snapshot")}


def worker_instructions(package, settings, stage=None):
    manifest = package["manifest"]
    paths = []
    modern = "exports" in manifest
    if not modern and "skill" in manifest and (stage is None or "caller_instructions" in manifest):
        paths.append(manifest["skill"])
    paths.extend(manifest.get("instructions", []))
    if stage is not None:
        if modern:
            paths.extend(package["skills"][name]["path"] for name in stage.get("skills", []))
        else:
            paths.append(stage)
    layers = [{"source": f"{package['id']}/{path}", "text": package["files"][path]}
              for path in dict.fromkeys(paths)]
    seen = set()
    for snapshot in settings["instructions"].get("worker", []):
        if snapshot["path"] not in seen:
            seen.add(snapshot["path"])
            layers.append({"source": snapshot["path"], "digest": snapshot["digest"], "text": snapshot["content"]})
    return layers


class Engine:
    def __init__(self, workspace, create=False, *, input_files=None):
        self.input_files = input_files
        self.store = Store(workspace, create=create)
        try:
            installed_core = packages.bootstrap(self.store)
            self.bootstrap_view_errors = self.store.sync() if installed_core else []
        except BaseException:
            self.store.close()
            raise

    def close(self):
        self.store.close()

    def call(self, operation, args=None, request_id=None):
        args = {} if args is None else args
        if operation not in OPERATIONS:
            raise FlowError(f"Unknown operation: {operation}")
        if not isinstance(args, dict):
            raise FlowError("Operation arguments must be a YAML mapping")
        required, optional = OPERATIONS[operation]
        if set(required) - args.keys() or args.keys() - set(required + optional):
            raise FlowError(f"{operation} requires {required} and accepts optional fields {optional}")
        text_fields = {"path", "instance", "extension", "connection", "run", "action", "note", "question",
                       "answer", "reason", "id", "input_file", "result_file", "skill", "caller_skill", "role", "to",
                       "type", "project", "topic"}
        for key in args.keys() & text_fields:
            nonempty(args[key], key)
        if "revision" in args and (type(args["revision"]) is not int or not 1 <= args["revision"] <= 2**63 - 1):
            raise FlowError("revision must be a positive 64-bit integer")
        if "relations" in args and type(args["relations"]) is not bool:
            raise FlowError("relations must be a boolean")
        if "metadata" in args and not isinstance(args["metadata"], dict):
            raise FlowError("Placement metadata must be a YAML mapping")
        if "direction" in args and (not isinstance(args["direction"], str) or args["direction"] not in {"incoming", "outgoing", "both"}):
            raise FlowError("direction must be incoming, outgoing or both")
        if "relation" in args:
            nonempty(args["relation"], "relation")
        if operation == "workspace.sync":
            return {"view_errors": self.store.sync()}
        db = self.store.db
        writable = operation not in READS
        db.execute("BEGIN IMMEDIATE" if writable else "BEGIN")
        rollback = ExitStack()
        try:
            fingerprint = digest(encode({"operation": operation, "args": args}))
            saved = None
            if request_id:
                nonempty(request_id, "request_id")
                saved = db.execute("SELECT * FROM requests WHERE id=?", (request_id,)).fetchone()
            if saved:
                if saved["fingerprint"] != fingerprint:
                    raise FlowError("Request ID was already used with different arguments")
                result = load(saved["result"])
                if operation in {"run.pause", "run.checkpoint"}:
                    result = normalize_run(result)
            else:
                if operation == "instance.create":
                    result = instance_create.create(self, args, rollback)
                else:
                    result = self._dispatch(operation, args)
                if operation in {"instance.context", "run.context", "skill.context", "placement.context"}:
                    core = self.store.get("package", packages.bundled_core()["id"])
                    result["core_ontology"] = guidance.core_context(core)
                if operation == "instance.context":
                    result = self._instance_overview(result, args)
                if writable and request_id:
                    db.execute("INSERT INTO requests VALUES (?,?,?)", (request_id, fingerprint, encode(result)))
            db.commit()
            rollback.pop_all()
        except BaseException:
            try:
                rollback.close()
            finally:
                db.rollback()
            raise
        errors = self.bootstrap_view_errors
        self.bootstrap_view_errors = []
        if writable:
            errors = [*errors, *self.store.sync()]
        if errors:
            result = {"committed": True, "result": result, "view_errors": errors}
        return result

    def _register_instance(self, path):
        config = load(path.read_text(encoding="utf-8"))
        packages.validate(config, packages.schema("instance"), "Instance configuration")
        previous = self.store.find("instance", config["id"])
        if previous and previous["config_path"] != str(path):
            raise FlowError("Instance is already registered from another file")
        record = {"id": config["id"], "config_path": str(path)}
        self.store.put("instance", config["id"], record)
        self._instance_settings(config["id"])
        if "layout" in config:
            catalog.instance_layout(self.store.get("package", config["extension"]), config, path.parent)
        self._discovery(config["id"])
        return record

    def _config(self, identifier):
        record = self.store.get("instance", identifier)
        path = Path(record["config_path"])
        content = path.read_text(encoding="utf-8")
        config = load(content)
        packages.validate(config, packages.schema("instance"), "Instance configuration")
        if config["id"] != identifier:
            raise FlowError("Registered instance ID cannot change in its configuration file")
        return config, path.parent, digest(content)

    def _instance_settings(self, identifier, audience="worker"):
        config, base, config_digest = self._config(identifier)
        instructions = {"worker": config["instructions"]} if config.get("instructions") else {}
        settings = packages.configure(self.store, config["extension"], config.get("parameters", {}), base, instructions, audience)
        catalog.pin(self, settings, config, base)
        settings["configuration_digest"] = config_digest
        return settings

    def _connection(self, identifier, alias, audience="worker"):
        config, base, config_digest = self._config(identifier)
        connection = config.get("connections", {}).get(alias)
        if connection is None:
            raise FlowError(f"Connection is not enabled: {alias}")
        if "instance" in connection:
            settings = self._instance_settings(connection["instance"], audience)
            for recipient, path in connection.get("instructions", {}).items():
                if audience == "caller" and recipient != "caller":
                    continue
                settings["instructions"].setdefault(recipient, []).append(packages.file_snapshot(path, base))
        else:
            settings = packages.configure(self.store, connection["extension"], connection.get("parameters", {}),
                                          base, connection.get("instructions", {}), audience)
        settings["caller_configuration_digest"] = config_digest
        return settings, connection.get("instance")

    def _discovery(self, identifier):
        if identifier is None:
            return {}
        try:
            config, base, _ = self._config(identifier)
        except (FlowError, OSError, UnicodeError) as exc:
            return {"_configuration": {"available": False, "error": str(exc)}}
        cards = {}
        for alias, connection in config.get("connections", {}).items():
            try:
                target_instance = connection.get("instance")
                package_id = self._config(target_instance)[0]["extension"] if target_instance else connection["extension"]
                package = self.store.get("package", package_id)
                manifest = package["manifest"]
                local = []
                caller_path = connection.get("instructions", {}).get("caller")
                if caller_path:
                    local.append(packages.file_snapshot(caller_path, base))
                cards[alias] = {
                    "extension": package_id, "instance": target_instance, "available": True,
                    "description": manifest["description"],
                    "local_instructions": local,
                    "describe": {"operation": "connection.describe", "args": {"instance": identifier, "connection": alias}},
                }
                if "exports" in manifest:
                    cards[alias]["entries"] = packages.public_skills(package)
                if "when" in manifest:
                    cards[alias]["when"] = manifest["when"]
            except (FlowError, OSError, UnicodeError) as exc:
                cards[alias] = {"available": False, "error": str(exc)}
        return cards

    def _instance_context(self, identifier):
        settings = self._instance_settings(identifier)
        package = self.store.get("package", settings["package"])
        config, _, config_digest = self._config(identifier)
        context = {"instance": identifier, "instance_directory": self._instance_directory(identifier),
                "configuration": config, "configuration_digest": config_digest,
                "instance_files": self._instance_files(identifier),
                "instructions": worker_instructions(package, settings),
                "material_types": list(package["manifest"]["material_types"]),
                "material_describe": {"operation": "material.describe", "args": {"instance": identifier}, "required": ["type"]},
                "connections": self._discovery(identifier),
                "runs": [run_summary(run) for run in self.store.list("run") if run["instance"] == identifier or run.get("origin", {}).get("instance") == identifier],
                "materials": [materials.summary(item) for item in self.store.materials(identifier)]}
        if "exports" in package["manifest"]:
            context["entries"] = packages.public_skills(package)
        return context

    def _instance_overview(self, context, args):
        """Resolve the public map from declared resources, never guessed file names."""
        sections = {"project", "instructions", "skills", "connections", "work", "plans", "runs", "materials"}
        section, source = args.get("section"), args.get("source")
        if section is not None and (not isinstance(section, str) or section not in sections):
            raise FlowError(f"Unknown context section: {section}. Choose: {', '.join(sorted(sections))}")
        if source is not None and (not isinstance(source, str) or not source.strip()):
            raise FlowError("Context source must be nonempty text")
        if section is not None and source is not None:
            raise FlowError("Select a context section or a source, not both")
        instance = args["instance"]
        settings = self._instance_settings(instance)
        package = self.store.get("package", settings["package"])
        config, base, _ = self._config(instance)
        process = catalog.process(self, settings)
        context["package"] = settings["package"]
        for run in context.get("runs", []):
            run["input"] = self.store.get("run", run["id"]).get("input")
        if "description" in config:
            context["description"] = config["description"]
        context["parameters"] = settings["parameters"]
        context["parameter_files"] = settings["files"]
        context["instructions"] = worker_instructions(package, settings)
        layers = []

        def add(layer, kind, **metadata):
            if not isinstance(layer, dict):
                return
            identifier = layer.get("source", layer.get("path"))
            if not isinstance(identifier, str):
                return
            snapshot = dict(layer, id=identifier, kind=kind, **metadata)
            if "content" in snapshot and "text" not in snapshot:
                snapshot["text"] = snapshot["content"]
            # Several skills can deliberately use the same instruction resource.
            previous = next((item for item in layers if item["id"] == identifier), None)
            if previous is None:
                layers.append(snapshot)
            elif previous.get("text") != snapshot.get("text"):
                raise FlowError(f"Conflicting context source snapshots: {identifier}")

        for layer in context["instructions"]:
            add(layer, "instruction")
        for layer in context.get("instance_files", []):
            add(layer, "project")
        for name, layer in settings.get("files", {}).items():
            add(layer, "parameter", parameter=name)
        core = context.get("core_ontology", {}).get("instructions")
        if core:
            add(core, "instruction")
        connections = {}
        context["plan_entries"] = {}
        if catalog.is_catalog(process):
            for name in process["skills"]:
                item = process["definitions"][name]
                add(catalog.instruction_layer(self, settings, instance, item["instructions"]), "skill", skill=name)
                cards = catalog.cards(self, settings, instance, name)
                if cards:
                    connections[name] = cards
                for call in item.get("calls", {}).values():
                    binding = call.get("bind", {}).get("roadmap", {})
                    if not call.get("source") and isinstance(binding, dict) and "from_layout" in binding:
                        entries = context["plan_entries"].setdefault(binding["from_layout"], [])
                        if call["use"] not in entries:
                            entries.append(call["use"])
        else:
            connections = context.get("connections", {})
        context["connections"] = connections
        context["source_catalog"] = [
            {key: item[key] for key in ("id", "kind", "skill", "parameter", "available", "error") if key in item}
            for item in layers]
        context["project_state"] = []
        context["plans"] = []
        try:
            _, layout, allowed, _ = state_files._catalogue(self, instance)
            for role in sorted(allowed, key=lambda name: (name != "active", name)):
                try:
                    document = state_files.read(self, instance, [role])["documents"][0]
                except (FlowError, OSError, UnicodeError) as exc:
                    document = {"role": role, "error": str(exc)}
                context["project_state" if role == "active" else "plans"].append(document)
            map_role = layout.get("map", {})
            if isinstance(map_role, dict) and isinstance(map_role.get("reference"), str):
                target = catalog.safe_target(base, map_role["reference"])
                if target.exists():
                    mapped = load(target.read_text(encoding="utf-8"))
                    if isinstance(mapped, dict) and isinstance(mapped.get("files"), list):
                        context["mapped_materials"] = mapped["files"]
                    else:
                        context["map_error"] = "Map requires a files list; no material summary inferred"
        except (FlowError, OSError, UnicodeError) as exc:
            context["state_error"] = str(exc)
        context["section"] = section or "overview"
        if source is not None:
            selected = [item for item in layers if item["id"] == source]
            if not selected:
                raise FlowError(f"Unknown context source: {source}. Read context {instance} for permitted source IDs")
            context["section"] = "source"
            context["sources"] = selected
        return context

    def _instance_directory(self, identifier):
        if identifier is None:
            return None
        return str(Path(self.store.get("instance", identifier)["config_path"]).parent)

    def _instance_files(self, identifier):
        if identifier is None:
            return []
        registration = self.store.get("instance", identifier)
        try:
            config, base, _ = self._config(identifier)
        except (FlowError, OSError, UnicodeError) as exc:
            return [{"source": registration["config_path"], "available": False, "error": str(exc)}]
        result = []
        try:
            _, layout, state_roles, _ = state_files._catalogue(self, identifier)
        except (FlowError, OSError, UnicodeError) as exc:
            layout, state_roles = {}, set()
            result.append({"source": registration["config_path"], "available": False,
                           "error": f"Cannot resolve project data roles: {exc}"})
        data_roles = {}
        for role in state_roles | {"map"}:
            definition = layout.get(role)
            if isinstance(definition, dict) and isinstance(definition.get("reference"), str):
                try:
                    target = catalog.safe_target(base, definition["reference"])
                    data_roles.setdefault(target, []).append((role, definition["reference"]))
                except FlowError as exc:
                    result.append({"source": registration["config_path"], "available": False,
                                   "error": f"Cannot resolve project data role {role}: {exc}"})
        names = list(config.get("context_files", []))
        if "project.md" not in names and (base / "project.md").is_file():
            names.insert(0, "project.md")
        for name in names:
            path = base / name
            try:
                if Path(name).is_absolute() or ".." in Path(name).parts:
                    raise FlowError("Context file must be a relative path within the instance directory")
                if not path.parent.resolve().is_relative_to(base.resolve()):
                    raise FlowError("Context file directory resolves outside the instance directory")
                paths = sorted(path.parent.glob(path.name)) if "*" in path.name else [path]
            except (FlowError, OSError, UnicodeError) as exc:
                result.append({"source": str(path), "available": False, "error": str(exc)})
                continue
            for matched in paths:
                item = {"source": str(matched)}
                try:
                    if not matched.resolve().is_relative_to(base.resolve()):
                        raise FlowError("Context file resolves outside the instance directory")
                    item.update(available=True, text=matched.read_text(encoding="utf-8"))
                    associations = data_roles.get(matched.resolve(), [])
                    if associations:
                        role, reference = associations[0]
                        kind = "work" if role == "active" else "map" if role == "map" else "plans"
                        view = {"kind": kind, "instance": identifier, "role": role, "path": reference}
                        item["project_data"] = view
                        try:
                            if len(associations) != 1:
                                raise FlowError("Context source has conflicting layout roles")
                            value = placement._map(item["text"]) if kind == "map" else load(item["text"])
                            if not isinstance(value, dict):
                                raise FlowError("Project state document must be a mapping")
                            if kind != "map":
                                roadmaps._unique(value.get("work" if kind == "work" else "items"), kind)
                            view["value"] = value
                        except FlowError as exc:
                            view["error"] = str(exc)
                except (FlowError, OSError, UnicodeError) as exc:
                    item.update(available=False, error=str(exc))
                result.append(item)
        return result

    def _input_file(self, path):
        snapshot = packages.file_snapshot(path, Path.cwd())
        if self.input_files is not None:
            self.input_files[snapshot["path"]] = snapshot["content"]
        return snapshot

    def _input(self, args, field, schema_defined=True):
        file_key = f"{field}_file"
        supplied = (field in args) + (file_key in args)
        if supplied == 2 or schema_defined and supplied == 0:
            raise FlowError(f"Supply exactly one of {field} and {file_key}")
        if file_key in args:
            snapshot = self._input_file(args[file_key])
            if not schema_defined and Path(args[file_key]).suffix.lower() in {".md", ".markdown"}:
                return snapshot["content"], snapshot
            return load(snapshot["content"]), snapshot
        value = args.get(field)
        content = dump(value)
        return value, {"content": content, "digest": digest(content)}

    def _start(self, settings, instance, args, parent=None, selected_skill=None, internal=False, origin=None):
        package = self.store.get("package", settings["package"])
        process = catalog.process(self, settings)
        if catalog.is_catalog(process):
            return self._catalog_start(settings, instance, args, parent, selected_skill, origin)
        if process is None:
            raise FlowError("This extension supplies materials and operations without a process")
        if internal and "entry" not in process:
            raise FlowError("Local skill calls require a Markdown process")
        if internal:
            entry = selected_skill
            if entry not in package.get("skills", {}):
                raise FlowError(f"Unknown local skill: {entry}")
        else:
            entry = packages.select_entry(package, args.get("skill"))
        if parent is not None and "exports" in package["manifest"] and entry is None:
            raise FlowError("This extension has no exported skills for external calls")
        markdown = "entry" in process
        full = not markdown or entry == process["entry"]
        interface = settings["interface"] if full else {}
        value, snapshot = self._input(args, "input", "input" in interface)
        if "input" in interface:
            packages.validate(value, interface["input"], "Process input")
        refs = args.get("materials", [])
        materials.references(self.store, refs)
        run = {"format_version": 1, "id": str(uuid.uuid4()), "package": package["id"],
               "instance": instance, "revision": 1, "state": entry if markdown else process["initial"], "status": "active",
               "settings": settings, "input": value, "input_snapshot": snapshot, "input_materials": refs,
               "parent": parent, "waiting_for": None, "children": [], "checkpoint": "",
               "question": None, "answer": None, "result": None, "result_snapshot": None,
               "result_materials": [], "history": [{"event": "started", "at": now()}]}
        if "exports" in package["manifest"] and entry is not None:
            run["entry_skill"] = entry
        if origin is not None:
            run["origin"] = origin
        packages.validate(run, packages.schema("run"), "Run record")
        self.store.put("run", run["id"], run)
        return run

    def _current(self, args, statuses=("active",)):
        run = self.store.get("run", args["run"])
        if type(args["revision"]) is not int or args["revision"] != run["revision"]:
            raise FlowError(f"Stale run revision. Read run.context again. Current revision: {run['revision']}")
        if run["status"] not in statuses:
            raise FlowError(f"Run is {run['status']}; operation requires {statuses}")
        return run

    def _save(self, run, event):
        run["revision"] += 1
        run["history"].append({"event": event, "at": now()})
        packages.validate(run, packages.schema("run"), "Run record")
        self.store.put("run", run["id"], run)
        return public_run(run)

    def _active_children(self, run):
        return [child for identifier in run["children"]
                if (child := self.store.get("run", identifier))["status"] not in ("completed", "cancelled")]

    def _check_child_depth(self, parent_id):
        path = self.store.root / "flowkit.yaml"
        config = load(path.read_text(encoding="utf-8")) if path.is_file() else {}
        if not isinstance(config, dict):
            raise FlowError("flowkit.yaml requires a YAML mapping")
        limit = config.get("max_subprocess_depth", 8)
        if type(limit) is not int or limit < 0:
            raise FlowError("max_subprocess_depth must be a nonnegative integer")
        depth = 0
        while parent_id is not None:
            depth += 1
            if depth > limit:
                raise FlowError(f"Child run exceeds max_subprocess_depth ({limit})")
            parent_id = self.store.get("run", parent_id)["parent"]

    def _release_parent(self, child):
        if child["parent"] is None:
            return
        parent = self.store.get("run", child["parent"])
        if child["id"] not in parent["children"]:
            raise FlowError("Parent/child state is inconsistent")
        if parent["waiting_for"] == child["id"]:
            if parent["status"] != "waiting":
                raise FlowError("Parent/child state is inconsistent")
            parent.update(status="active", waiting_for=None)
        # A background result updates the parent's revision without disturbing a
        # pause or its wait for a different child.
        self._save(parent, f"child_{child['status']}:{child['id']}")

    def _worker_command(self, identifier):
        return (shlex.quote(sys.executable) + " -m flowkit --workspace "
                + shlex.quote(str(self.store.root)) + " call run.context --args "
                + shlex.quote(dump({"run": identifier}).strip()))

    def _child_contexts(self, run):
        children = []
        for child_id in run["children"]:
            child = self.store.get("run", child_id)
            children.append({"run": child_id, "status": child["status"],
                             "result": child["result"], "materials": child["result_materials"]})
        return children

    def _context(self, identifier):
        run = self.store.get("run", identifier)
        settings = run["settings"]
        package = self.store.get("package", run["package"])
        manifest = package["manifest"]
        process = catalog.process(self, settings)
        if catalog.is_catalog(process):
            context = catalog.context(self, settings, run["instance"], run["state"])
            for alias, card in context["connections"].items():
                card["describe"] = {"operation": "connection.describe", "args": {"run": identifier, "connection": alias}}
            context.update(
                run=public_run(run), history=run["history"][-10:], actions={},
                input_materials=materials.references(self.store, run["input_materials"]),
                children=self._child_contexts(run))
            return context
        markdown = "entry" in process
        full = markdown and run.get("entry_skill") == process["entry"]
        if markdown:
            step = {"actions": {}}
            selected = run["state"] if not full or run["state"] != process["entry"] else None
            layers = worker_instructions(package, settings, {"skills": [selected] if selected else []})
            if full:
                path = process["instructions"]
                layers.insert(0, {"source": f"{package['id']}/{path}", "text": package["files"][path]})
        else:
            step = process["states"][run["state"]]
            layers = worker_instructions(package, settings, step if "exports" in manifest else step["instructions"])
        children = self._child_contexts(run)
        context = {"run": public_run(run),
                "instance_directory": self._instance_directory(run["instance"]),
                "instance_files": self._instance_files(run["instance"]),
                "material_types": list(manifest["material_types"]),
                "material_describe": {"operation": "material.describe", "args": {"run": identifier}, "required": ["type"]},
                "history": run["history"][-10:], "instructions": layers,
                "parameters": settings["parameters"], "parameter_files": settings["files"],
                "interface": settings["interface"] if not markdown or full else {},
                "actions": step["actions"] if run["status"] == "active" else {},
                "input_materials": materials.references(self.store, run["input_materials"]),
                "children": children, "connections": self._discovery(run["instance"])}
        if full:
            context["skills"] = {name: item["description"] for name, item in package["skills"].items()}
        return context

    def _select_run_skill(self, package, run, skill):
        if skill not in package.get("skills", {}):
            raise FlowError(f"Unknown local skill: {skill}")
        process = package["manifest"]["process"]
        if not process or "entry" not in process:
            raise FlowError("Local skill selection requires a Markdown process")
        if run.get("entry_skill") != process["entry"] and skill != run.get("entry_skill"):
            raise FlowError("A partial run may only continue its selected skill")
        return skill

    def _skill_context(self, args):
        selectors = [key for key in ("run", "extension", "instance") if key in args]
        if len(selectors) != 1 or ("connection" in args and "instance" not in args):
            raise FlowError("Select run, extension, or instance with connection")
        run = None
        instance = None
        if "run" in args:
            if "parameters" in args:
                raise FlowError("Run settings are pinned")
            run = self.store.get("run", args["run"])
            settings, instance = run["settings"], run["instance"]
        elif "instance" in args:
            if "parameters" in args:
                raise FlowError("Instance parameters are defined in its configuration file")
            instance = args["instance"]
            if "connection" in args:
                settings, instance = self._connection(instance, args["connection"])
            else:
                settings = self._instance_settings(instance)
        else:
            settings = packages.configure(self.store, args["extension"], args.get("parameters", {}), Path.cwd())
        package = self.store.get("package", settings["package"])
        skill = args["skill"]
        process = package["manifest"]["process"]
        if process and "entry" in process and skill == process["entry"]:
            raise FlowError("The process entry requires run.start or run.call; select a local skill for short work")
        if run:
            self._select_run_skill(package, run, skill)
        else:
            packages.select_entry(package, skill)
        if "exports" in package["manifest"]:
            layers = worker_instructions(package, settings, {"skills": [skill]})
        else:
            layers = worker_instructions(package, settings)
        if "input" in args or "input_file" in args:
            value, snapshot = self._input(args, "input", False)
        elif run:
            value, snapshot = run["input"], run["input_snapshot"]
        else:
            value, snapshot = self._input(args, "input", False)
        refs = args.get("materials", run["input_materials"] if run else [])
        return {"package": package["id"], "skill": skill, "instructions": layers,
                "parameters": settings["parameters"], "parameter_files": settings["files"],
                "input": value, "input_snapshot": snapshot,
                "input_materials": materials.references(self.store, refs),
                "instance_directory": self._instance_directory(instance),
                "instance_files": self._instance_files(instance)}

    def _finish(self, args):
        run = self._current(args)
        manifest = self.store.get("package", run["package"])["manifest"]
        process = manifest["process"]
        if catalog.is_catalog(catalog.process(self, run["settings"])):
            if self._active_children(run):
                raise FlowError("Finish child runs before finishing their parent")
            item = catalog.definition(self, run["settings"], run["state"])
            value, _ = self._input(args, "result", False)
            catalog.validate_contract(value, item["contract"]["outputs"], "Result")
            self._complete(run, args, {})
            return self._save(run, "finished")
        if not process or "entry" not in process:
            raise FlowError("run.finish requires a Markdown process")
        if self._active_children(run):
            raise FlowError("Finish child runs before finishing their parent")
        full = run.get("entry_skill") == process["entry"]
        interface = run["settings"]["interface"] if full else {}
        self._complete(run, args, interface)
        return self._save(run, "finished")

    def _complete(self, run, args, interface):
        result, snapshot = self._input(args, "result", "output" in interface)
        if "output" in interface:
            packages.validate(result, interface["output"], "Process result")
        refs = args.get("materials", [])
        outputs = materials.references(self.store, refs)
        types = {item["header"]["type"] for item in outputs}
        required = set(interface.get("result_material_types", []))
        if required - types:
            raise FlowError(f"Missing result material types: {sorted(required - types)}")
        run.update(status="completed", result=result, result_snapshot=snapshot, result_materials=refs)
        self._release_parent(run)

    def _advance(self, args):
        run = self._current(args)
        manifest = self.store.get("package", run["package"])["manifest"]
        if "entry" in manifest["process"]:
            raise FlowError("Markdown processes use run.finish; run.advance is unavailable")
        action = manifest["process"]["states"][run["state"]]["actions"].get(args["action"])
        if action is None:
            raise FlowError(f"Action is unavailable in state {run['state']}")
        if action.get("complete", False):
            self._complete(run, args, run["settings"]["interface"])
        elif set(args) & {"result", "result_file", "materials"}:
            raise FlowError("Result fields are only accepted by completion actions")
        run["state"] = action["to"]
        return self._save(run, f"action:{args['action']}")

    def _catalog_start(self, settings, instance, args, parent=None, selected_skill=None, origin=None, binding_scope=None):
        import copy
        settings = copy.deepcopy(settings)
        catalog.pin(self, settings)
        value = catalog.process(self, settings)
        skill = selected_skill or catalog.select(value, args.get("skill"))
        item = catalog.definition(self, settings, skill)
        supplied, snapshot = self._input(args, "input", False)
        if binding_scope:
            supplied = catalog.bound_input(self, *binding_scope, supplied)
            snapshot = {"content": dump(supplied), "digest": digest(dump(supplied))}
        catalog.validate_contract(supplied, item["contract"]["inputs"], "Input")
        refs = args.get("materials", [])
        materials.references(self.store, refs)
        run = {"format_version": 1, "id": str(uuid.uuid4()), "package": settings["package"],
               "instance": instance, "revision": 1, "state": skill, "entry_skill": skill, "status": "active",
               "settings": settings, "input": supplied, "input_snapshot": snapshot, "input_materials": refs,
               "parent": parent, "waiting_for": None, "children": [], "checkpoint": "",
               "question": None, "answer": None, "result": None, "result_snapshot": None,
               "result_materials": [], "history": [{"event": "started", "at": now()}]}
        if origin:
            run["origin"] = origin
        packages.validate(run, packages.schema("run"), "Run record")
        self.store.put("run", run["id"], run)
        return run

    def _catalog_dispatch(self, operation, args):
        settings, instance, run = None, args.get("instance"), None
        if "caller_skill" in args and "connection" not in args:
            raise FlowError("caller_skill requires a connection")
        if operation == "connection.describe" and (("instance" in args) == ("run" in args)):
            raise FlowError("Select exactly one of instance and run")
        if operation == "run.start":
            if ("instance" in args) == ("extension" in args):
                raise FlowError("Start requires exactly one of instance and extension")
            if "connection" in args and "instance" not in args:
                raise FlowError("A connection requires an instance")
        if operation == "skill.context":
            selectors = [key for key in ("run", "extension", "instance") if key in args]
            if len(selectors) != 1 or ("connection" in args and "instance" not in args):
                raise FlowError("Select run, extension, or instance with connection")
        run_operations = {"run.call", "run.checkpoint", "run.advance", "run.cancel"}
        contextual_run = operation in {"skill.context", "connection.describe"} and "run" in args
        if operation in run_operations or contextual_run:
            run = self.store.get("run", args["run"])
            settings, instance = run["settings"], run["instance"]
        elif operation in {"extension.describe", "run.start", "skill.context"} and "extension" in args:
            audience = "caller" if operation == "extension.describe" else "worker"
            settings = packages.configure(
                self.store, args["extension"], args.get("parameters", {}), Path.cwd(), audience=audience)
        elif operation in {"instance.context", "connection.describe", "run.start", "skill.context"} and instance:
            settings = self._instance_settings(instance)
        if settings is None or not catalog.is_catalog(catalog.process(self, settings)):
            return False, None
        catalog.pin(self, settings)
        value = catalog.process(self, settings)
        if operation == "run.advance":
            raise FlowError("Catalogue processes use run.finish")
        if operation == "run.cancel":
            if self._active_children(run):
                raise FlowError("Finish or cancel child runs before cancelling their parent")
            return False, None
        if operation in {"instance.context", "extension.describe"}:
            entries = {name: catalog.public_definition(value["definitions"][name], detail=False)
                       for name in value["skills"]}
        if operation == "instance.context":
            package = self.store.get("package", settings["package"])
            runs = [run_summary(item) for item in self.store.list("run")
                    if item["instance"] == instance
                    or item.get("origin", {}).get("instance") == instance]
            return True, {
                "instance": instance, "instance_directory": self._instance_directory(instance),
                "entries": entries, "skills": entries,
                "instance_files": self._instance_files(instance),
                "configuration": self._config(instance)[0],
                "configuration_digest": settings["configuration_digest"], "runs": runs,
                "materials": [materials.summary(item) for item in self.store.materials(instance)],
                "material_describe": {"operation": "material.describe",
                                      "args": {"instance": instance}, "required": ["type"]},
                "material_types": list(package["manifest"]["material_types"])}
        if operation == "extension.describe":
            if "skill" in args:
                name = catalog.select(value, args["skill"])
                return True, dict(catalog.public_definition(value["definitions"][name], detail=True),
                                  skill=name, extension=settings["package"])
            return True, {"extension": settings["package"], "entries": entries}
        if operation == "connection.describe":
            if ("instance" in args) == ("run" in args):
                raise FlowError("Select exactly one of instance and run")
            name = run["state"] if run else catalog.select(value, args.get("caller_skill"))
            result = catalog.card(self, settings, instance, name, args["connection"])
            if "skill" in args and result["skill"] != args["skill"]:
                raise FlowError("Connection does not grant the requested skill")
            return True, result
        if operation == "run.checkpoint":
            run = self._current(args, ("active", "waiting"))
            if "skill" in args and args["skill"] != run["state"]:
                raise FlowError("A catalogue run may only continue its selected skill; use run.call")
            run["checkpoint"] = args["note"]
            return True, self._save(run, "checkpoint")
        if operation == "run.call":
            run = self._current(args)
            alias = args.get("connection", args.get("skill"))
            calls = catalog.definition(self, settings, run["state"]).get("calls", {})
            if alias not in calls and "connection" not in args:
                matches = [key for key, item in calls.items() if item["use"] == alias]
                if len(matches) == 1:
                    alias = matches[0]
            target, target_instance, name, item = catalog.edge(self, settings, instance, run["state"], alias)
            if "connection" in args and "skill" in args and args["skill"] != name:
                raise FlowError("Connection does not grant the requested skill")
            wait = args.get("wait", True)
            if type(wait) is not bool:
                raise FlowError("wait must be a boolean")
            child = self._catalog_start(target, target_instance, args, run["id"], name, binding_scope=(settings, instance, item))
            run["children"].append(child["id"])
            if wait:
                run.update(status="waiting", waiting_for=child["id"])
            self._save(run, f"called:{child['id']}")
            return True, {
                "parent": run_summary(run), "child": run_summary(child),
                "caller": catalog.card(self, settings, instance, run["state"], alias),
                "worker_command": self._worker_command(child["id"]),
                "worker_context": {"operation": "run.context", "args": {"run": child["id"]}}}
        binding_scope = None
        if "connection" in args:
            source_skill = catalog.select(value, args.get("caller_skill"))
            caller_settings, caller_instance = settings, instance
            settings, instance, name, edge_item = catalog.edge(self, settings, instance, source_skill, args["connection"])
            binding_scope = (caller_settings, caller_instance, edge_item)
            if "skill" in args and args["skill"] != name:
                raise FlowError("Connection does not grant the requested skill")
        else:
            name = run["state"] if run else catalog.select(value, args.get("skill"))
            if run and args["skill"] != name:
                calls = catalog.definition(self, settings, name).get("calls", {})
                aliases = [alias for alias, call in calls.items()
                           if call["use"] == args["skill"] and "source" not in call]
                if len(aliases) != 1:
                    raise FlowError("Skill is not granted in the current scope")
                binding_scope = (settings, instance, calls[aliases[0]])
                name = args["skill"]
        if operation == "run.start":
            if ("instance" in args) == ("extension" in args):
                raise FlowError("Start requires exactly one of instance and extension")
            if args.get("instance") and "parameters" in args:
                raise FlowError("Instance parameters are defined in its configuration file")
            origin = {"instance": args["instance"], "connection": args["connection"]} if "connection" in args else None
            started = self._catalog_start(settings, instance, args, selected_skill=name, origin=origin, binding_scope=binding_scope)
            return True, run_summary(started) if binding_scope and binding_scope[2].get("bind") else public_run(started)
        if operation == "skill.context":
            if run and "parameters" in args:
                raise FlowError("Run settings are pinned")
            context = catalog.context(self, settings, instance, name)
            if "input" in args or "input_file" in args or not run:
                supplied, snapshot = self._input(args, "input", False)
            else:
                supplied, snapshot = run["input"], run["input_snapshot"]
                if binding_scope and isinstance(supplied, dict):
                    supplied = {key: value for key, value in supplied.items() if key not in binding_scope[2].get("bind", {})}
            if binding_scope:
                supplied = catalog.bound_input(self, *binding_scope, supplied)
                snapshot = {"content": dump(supplied), "digest": digest(dump(supplied))}
            catalog.validate_contract(supplied, catalog.definition(self, settings, name)["contract"]["inputs"], "Input")
            refs = args.get("materials", run["input_materials"] if run else [])
            context.update(input=supplied, input_snapshot=snapshot,
                           input_materials=materials.references(self.store, refs))
            return True, context
        return False, None

    def _dispatch(self, operation, args):
        if operation == "guide.get":
            return guidance.guide(args.get("topic"))
        if operation == "instance.list":
            instances = []
            for record in self.store.list("instance"):
                config, base, _ = self._config(record["id"])
                card = {"id": record["id"], "extension": config["extension"], "directory": str(base)}
                if "description" in config:
                    card["description"] = config["description"]
                instances.append(card)
            return {"instances": instances}
        if operation == "run.call":
            self._check_child_depth(args["run"])
        if operation == "roadmap.context":
            instance = args["instance"]
            with state_files.read_lock(self.store, self._instance_directory(instance), instance, required=False):
                return roadmaps.context(self, **args)
        if operation == "placement.context":
            return placement.context(self, **args)
        if operation == "material.place":
            return placement.place(self, args["instance"], args["path"], args["to"], args.get("role"),
                                   material_type=args.get("type"), metadata=args.get("metadata"))
        if operation == "state.read":
            return state_files.read(self, **args)
        if operation == "state.save":
            return state_files.save(self, **args)
        store = self.store
        handled, result = self._catalog_dispatch(operation, args)
        if handled:
            return result
        if operation == "extension.install":
            return packages.install(store, args["path"])
        if operation == "extension.list":
            return {"extensions": [{"id": item["id"], "description": item["manifest"]["description"]}
                                   for item in store.list("package")]}
        if operation == "extension.describe":
            return packages.caller_card(store, packages.configure(store, args["extension"], args.get("parameters", {}), Path.cwd(), audience="caller"), args.get("skill"))
        if operation == "instance.register":
            return self._register_instance(Path(args["path"]).resolve())
        if operation == "instance.context":
            return self._instance_context(args["instance"])
        if operation == "connection.describe":
            if "instance" not in args or "run" in args:
                raise FlowError("Legacy connection description requires an instance")
            settings, instance = self._connection(args["instance"], args["connection"], audience="caller")
            card = packages.caller_card(store, settings, args.get("skill"))
            card["instance"] = instance
            return card
        if operation == "run.start":
            if ("instance" in args) == ("extension" in args):
                raise FlowError("Start requires exactly one of instance and extension")
            instance = args.get("instance")
            if instance:
                if "parameters" in args:
                    raise FlowError("Instance parameters are defined in its configuration file")
                if "connection" in args:
                    settings, instance = self._connection(instance, args["connection"])
                else:
                    settings = self._instance_settings(instance)
            else:
                if "connection" in args:
                    raise FlowError("A connection requires an instance")
                settings = packages.configure(store, args["extension"], args.get("parameters", {}), Path.cwd())
            origin = {"instance": args["instance"], "connection": args["connection"]} if "connection" in args else None
            return public_run(self._start(settings, instance, args, origin=origin))
        if operation == "run.list":
            return {"runs": [run_summary(item) for item in store.list("run")
                             if "instance" not in args or item["instance"] == args["instance"]
                             or item.get("origin", {}).get("instance") == args["instance"]]}
        if operation == "run.get":
            return store.get("run", args["run"])
        if operation == "run.context":
            return self._context(args["run"])
        if operation == "run.call":
            parent = self._current(args)
            wait = args.get("wait", True)
            if type(wait) is not bool:
                raise FlowError("wait must be a boolean")
            local = "connection" not in args
            if local:
                if "skill" not in args:
                    raise FlowError("Local calls require a skill")
                settings, instance = parent["settings"], parent["instance"]
                self._select_run_skill(store.get("package", parent["package"]), parent, args["skill"])
                child = self._start(settings, instance, args, parent["id"],
                                    selected_skill=args["skill"], internal=True)
            else:
                if parent["instance"] is None:
                    raise FlowError("Configured connections belong to an instance")
                settings, instance = self._connection(parent["instance"], args["connection"])
                child = self._start(settings, instance, args, parent["id"])
            parent["children"].append(child["id"])
            if wait:
                parent.update(status="waiting", waiting_for=child["id"])
            self._save(parent, f"called:{child['id']}")
            command = self._worker_command(child["id"])
            response = {"parent": run_summary(parent), "child": run_summary(child), "worker_command": command}
            if local:
                response["worker_context"] = {"operation": "run.context", "args": {"run": child["id"]}}
            else:
                response["caller"] = packages.caller_card(store, settings, child.get("entry_skill", args.get("skill")))
            return response
        if operation == "skill.context":
            return self._skill_context(args)
        if operation == "run.finish":
            return self._finish(args)
        if operation == "run.advance":
            return self._advance(args)
        if operation == "run.checkpoint":
            run = self._current(args, ("active", "waiting"))
            if "skill" in args:
                package = store.get("package", run["package"])
                process = package["manifest"]["process"]
                if not process or "entry" not in process:
                    raise FlowError("Skill checkpoints require a Markdown process")
                self._select_run_skill(package, run, args["skill"])
                run["state"] = args["skill"]
            run["checkpoint"] = nonempty(args["note"], "note")
            return self._save(run, "checkpoint")
        if operation == "run.pause":
            run = self._current(args)
            run.update(status="waiting", question=nonempty(args["question"], "question"), answer=None)
            return self._save(run, "paused")
        if operation == "run.resume":
            run = self._current(args, ("waiting",))
            if run["waiting_for"] is not None or run["question"] is None or run["answer"] is not None:
                raise FlowError("Run is not waiting for an answer")
            run.update(status="active", answer=nonempty(args["answer"], "answer"))
            return self._save(run, "resumed")
        if operation == "run.cancel":
            run = self._current(args, ("active", "waiting"))
            if run["waiting_for"] is not None:
                raise FlowError("Run is waiting for a child")
            process = store.get("package", run["package"])["manifest"]["process"]
            if process and "entry" in process and self._active_children(run):
                raise FlowError("Finish or cancel child runs before cancelling their parent")
            run.update(status="cancelled", checkpoint=nonempty(args["reason"], "reason"))
            self._release_parent(run)
            return self._save(run, "cancelled")
        if operation == "material.add":
            if ("instance" in args) == ("run" in args):
                raise FlowError("Specify exactly one material owner, instance or run")
            allow_new = True
            if "instance" in args:
                settings = self._instance_settings(args["instance"])
                owner = args["instance"]
            else:
                run = store.get("run", args["run"])
                allow_new = run["status"] not in ("completed", "cancelled")
                settings = run["settings"]
                owner = run["instance"] or run["id"]
            source = self._input_file(args["path"])["content"]
            return materials.add(store, owner, settings["package"], args["path"], allow_new, source=source)
        if operation == "material.describe":
            selectors = [key for key in ("instance", "extension", "run") if key in args]
            if len(selectors) != 1:
                raise FlowError("Specify exactly one package selector: instance, extension or run")
            selector = selectors[0]
            if selector == "instance":
                package_id = self._instance_settings(args[selector])["package"]
            elif selector == "run":
                package_id = store.get("run", args[selector])["package"]
            else:
                package_id = args[selector]
            return materials.describe(store.get("package", package_id), args["type"],
                                      core_package=materials.core_for_type(store, args["type"]),
                                      include_relations=args.get("relations", False))
        if operation == "material.get":
            if "instance" in args:
                return placement.InstanceMaterials(self, args["instance"]).get(args["id"], args["revision"])
            return materials.references(store, [{"id": args["id"], "revision": args["revision"]}])[0]
        if operation == "material.list":
            if "run" in args and "instance" in args:
                raise FlowError("Specify at most one material owner")
            owner = args.get("instance")
            if "run" in args:
                run = store.get("run", args["run"])
                owner = run["instance"] or run["id"]
            return {"materials": [materials.summary(item) for item in store.materials(owner)]}
        if operation == "graph":
            packages.safe_id(args["id"])
            index = placement.InstanceMaterials(self, args["instance"]) if "instance" in args else None
            return materials.graph(store, args["id"], args["revision"],
                                   direction=args.get("direction", "outgoing"), relation=args.get("relation"), index=index)
        raise FlowError(f"Unimplemented operation: {operation}")
