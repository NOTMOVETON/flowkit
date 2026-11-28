"""Read immutable extension packages and validate their public contracts."""

from functools import lru_cache
from pathlib import Path, PurePosixPath
import re

from jsonschema import Draft202012Validator, ValidationError, SchemaError
from referencing.exceptions import Unresolvable

from .catalog import compile_process
from .storage import digest, encode
from .storage_error import FlowError
from .yamlio import load


def schema(name):
    path = Path(__file__).parent / "schemas" / f"{name}.yaml"
    if not path.is_file():
        raise FlowError(f"Unknown schema: {name}")
    return load(path.read_text(encoding="utf-8"))


def validate(value, definition, label):
    try:
        Draft202012Validator(definition).validate(value)
    except ValidationError as exc:
        location = ".".join(map(str, exc.absolute_path)) or "root"
        raise FlowError(f"{label} at {location}: {exc.message}") from exc
    except Unresolvable as exc:
        raise FlowError(f"{label} contains an unresolved schema reference: {exc}") from exc


def safe_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", value):
        raise FlowError("Identifiers must contain letters, digits, hyphens or underscores")
    return value


def check_schema(definition):
    try:
        Draft202012Validator.check_schema(definition)
    except SchemaError as exc:
        raise FlowError(f"Invalid contract schema: {exc.message}") from exc
    if isinstance(definition, dict):
        for key, value in definition.items():
            if key in ("$ref", "$dynamicRef") and isinstance(value, str) and not value.startswith("#"):
                raise FlowError("Contract schemas must use local references")
            if isinstance(value, (dict, list)):
                check_references(value)


def check_references(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ("$ref", "$dynamicRef") and isinstance(item, str) and not item.startswith("#"):
                raise FlowError("Contract schemas must use local references")
            check_references(item)
    elif isinstance(value, list):
        for item in value:
            check_references(item)


def compile_ontology(document, source, files, definition, owner):
    """Compile structured ontology resources without changing legacy declarations."""
    if not isinstance(document, dict) or set(document) - {"types", "relations"}:
        raise FlowError("Ontology requires only types and relations sections")
    types = document.get("types", {})
    relations = document.get("relations", {})
    if not isinstance(types, dict) or not isinstance(relations, dict):
        raise FlowError("Ontology types and relations must be mappings")
    def resource(value):
        if not isinstance(value, str) or not value:
            raise FlowError("Ontology description must be a Markdown resource path")
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts or "\\" in value or ":" in value:
            raise FlowError(f"Unsafe ontology resource: {value}")
        resolved = (PurePosixPath(source).parent / path).as_posix()
        if path.suffix.lower() != ".md" or resolved not in files or not files[resolved].strip():
            raise FlowError(f"Missing Markdown ontology resource: {value}")
        return resolved
    compiled_types = {}
    for name, declaration in types.items():
        validate(name, definition["$defs"]["material_type_name"], "Ontology type name")
        if not name.startswith(owner + "."):
            raise FlowError("Material type names must be owned by their extension namespace")
        if not isinstance(declaration, dict) or "description" not in declaration or set(declaration) - {"description", "instructions", "attributes", "relations"}:
            raise FlowError(f"Invalid ontology type definition: {name}")
        compiled_types[name] = dict(declaration)
        if "instructions" in declaration:
            compiled_types[name]["instructions"] = resource(declaration["instructions"])
    validate(compiled_types, {"$defs": definition["$defs"], "$ref": "#/$defs/material_types"}, "Ontology types")
    compiled_relations = {}
    for name, declaration in relations.items():
        validate(name, definition["$defs"]["material_type_name"], "Ontology relation name")
        if not name.startswith(owner + "."):
            raise FlowError("Relation type names must be owned by their extension namespace")
        if not isinstance(declaration, dict) or "description" not in declaration or set(declaration) - {"description", "from", "to"}:
            raise FlowError(f"Invalid ontology relation definition: {name}")
        compiled = {"description": resource(declaration["description"])}
        for side in ("from", "to"):
            if side in declaration:
                endpoint_schema = {"type": "array", "uniqueItems": True, "items": {"anyOf": [
                    {"$ref": "#/$defs/material_type_name"}, *([{"const": "instance"}] if side == "to" else [])]}, "$defs": definition["$defs"]}
                validate(declaration[side], endpoint_schema, "Ontology relation endpoints")
                compiled[side] = declaration[side]
        compiled_relations[name] = compiled
    return compiled_types, compiled_relations


def read_package(directory):
    root = Path(directory).resolve()
    if not root.is_dir():
        raise FlowError(f"Extension directory does not exist: {root}")
    files = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise FlowError(f"Package symlinks are unsupported: {path}")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8")
    if "extension.yaml" not in files:
        raise FlowError("Package must contain extension.yaml")
    manifest = load(files["extension.yaml"])
    definition = schema("extension")
    validate(manifest, definition, "Extension")
    if "instance_template" in manifest:
        path = PurePosixPath(manifest["instance_template"])
        if (path.is_absolute() or not path.parts or ".." in path.parts
                or not any(name.startswith(path.as_posix() + "/") for name in files)):
            raise FlowError(f"Missing or unsafe instance template directory: {manifest['instance_template']}")
        manifest["instance_template"] = path.as_posix()
    for field, default in (("process", None), ("material_types", {})):
        value = manifest.get(field, default)
        if isinstance(value, str):
            path = PurePosixPath(value)
            if path.is_absolute() or ".." in path.parts or value not in files:
                raise FlowError(f"Missing or unsafe package resource: {value}")
            if field == "process" and path.suffix.lower() == ".md":
                if "exports" not in manifest:
                    raise FlowError("Markdown processes require exported skills")
                parts = re.split(r"(?m)^---[ \t]*\r?$", files[value], maxsplit=2)
                if len(parts) != 3 or parts[0].strip() or not parts[2].strip():
                    raise FlowError("Process needs YAML frontmatter and nonempty Markdown instructions")
                metadata = load(parts[1])
                if (not isinstance(metadata, dict) or set(metadata) != {"entry"}
                        or not isinstance(metadata["entry"], str)
                        or metadata["entry"] not in manifest["exports"]):
                    raise FlowError("Process frontmatter requires a single known exported entry")
                manifest[field] = {"entry": metadata["entry"], "instructions": value}
                continue
            value = load(files[value])
            if field == "process" and isinstance(value, dict) and "skills" in value:
                manifest[field] = compile_process(value, lambda name: files[name.removeprefix("package:")])
                manifest["process_source"] = str(path)
                continue
            if field == "material_types" and isinstance(value, dict) and ({"types", "relations"} & value.keys()):
                manifest[field], manifest["relation_types"] = compile_ontology(value, str(path), files, definition, manifest["id"])
                continue
            contract = {"$defs": definition["$defs"], "$ref": f"#/$defs/{field}"}
            if field == "process":
                contract = {"$defs": definition["$defs"], "oneOf": [
                    {"type": "null"}, {"$ref": "#/$defs/process"}]}
            validate(value, contract, f"Extension {field}")
        manifest[field] = value
    if "layout" in manifest:
        layout_path = manifest["layout"]
        from .catalog_runtime import compile_layout
        manifest["layout"] = compile_layout(layout_path, files)
    parameters = manifest.setdefault("parameters", {})
    for key, default in (("schema", {}), ("defaults", {}), ("files", {}), ("caller", [])):
        parameters.setdefault(key, default)
    interface = manifest.setdefault("interface", {})
    if "definitions" not in (manifest.get("process") or {}):
        interface.setdefault("result_material_types", [])
    for material_type in manifest["material_types"]:
        if not material_type.startswith(manifest["id"] + "."):
            raise FlowError("Material type names must be owned by their extension namespace")
    check_schema(manifest["parameters"]["schema"])
    for side in ("input", "output"):
        if side in manifest["interface"]:
            check_schema(manifest["interface"][side])
        parameter = manifest["interface"].get(f"{side}_schema_parameter")
        if parameter and manifest["parameters"]["files"].get(parameter, {}).get("format") != "yaml":
            raise FlowError("A configurable interface schema must name a declared YAML file parameter")
    for definition in manifest["parameters"]["files"].values():
        if "schema" in definition:
            check_schema(definition["schema"])
    skills = {}
    if "exports" in manifest:
        for path in files:
            parts = PurePosixPath(path).parts
            if len(parts) == 3 and parts[0] == "skills" and parts[2] == "SKILL.md":
                name = safe_id(parts[1])
                skills[name] = {"path": path, "description": skill_metadata(files[path], name)["description"]}
        for name in manifest["exports"]:
            if name not in skills:
                raise FlowError(f"Unknown exported skill: {name}")
        required_paths = list(manifest.get("instructions", []))
    elif "skill" in manifest:
        required_paths = [manifest["skill"], *manifest.get("instructions", [])]
    else:
        required_paths = list(manifest.get("instructions", []))
    for name, material_type in manifest["material_types"].items():
        attributes_schema(material_type)
        if "instructions" in material_type:
            resource = material_type["instructions"]
            if PurePosixPath(resource).suffix.lower() != ".md":
                raise FlowError(f"Material type instructions must be a Markdown path: {name}")
            required_paths.append(resource)
    if "caller_instructions" in manifest:
        required_paths.append(manifest["caller_instructions"])
    process = manifest["process"]
    if process and "entry" not in process and "definitions" not in process:
        states = process["states"]
        if process["initial"] not in states or not states[process["initial"]]["actions"]:
            raise FlowError("Process initial state must exist and have actions")
        for state in states.values():
            if "exports" in manifest:
                if "instructions" in state:
                    raise FlowError("Skill-based process states must use skills")
                if state["actions"] and not state.get("skills"):
                    raise FlowError("Active process states require nonempty skills")
                if not state["actions"] and state.get("skills"):
                    raise FlowError("Terminal process states must have no skills")
                for name in state.get("skills", []):
                    if name not in skills:
                        raise FlowError(f"Unknown process skill: {name}")
            else:
                if "instructions" not in state or "skills" in state:
                    raise FlowError("Legacy process states require instructions")
                required_paths.append(state["instructions"])
            for action in state["actions"].values():
                target = states.get(action["to"])
                if target is None:
                    raise FlowError(f"Unknown transition target: {action['to']}")
                if "complete" in action and action["complete"] != (not target["actions"]):
                    raise FlowError("Completion actions must target terminal states, and only them")
                if not target["actions"]:
                    action.setdefault("complete", True)
    for name in required_paths:
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or name not in files:
            raise FlowError(f"Missing or unsafe package resource: {name}")
    if "exports" in manifest or "skill" not in manifest:
        manifest.setdefault("description", manifest["id"])
    else:
        skill_name = PurePosixPath(manifest["skill"]).parent.name
        safe_id(skill_name)
        metadata = skill_metadata(files[manifest["skill"]], skill_name)
        manifest.setdefault("description", metadata["description"])
    package = {"id": f"{manifest['id']}@{manifest['version']}", "manifest": manifest,
               "files": files, "digest": digest(encode(files))}
    if "exports" in manifest:
        package["skills"] = skills
    return package


def skill_metadata(text, name):
    skill = text.split("---", 2)
    if len(skill) != 3 or skill[0].strip():
        raise FlowError("Skill needs YAML frontmatter")
    metadata = load(skill[1])
    if (not isinstance(metadata, dict) or metadata.get("name") != name
            or not isinstance(metadata.get("description"), str) or not metadata["description"].strip()):
        raise FlowError("Skill name must match its directory and include a nonempty text description")
    return metadata


def public_skills(package):
    manifest = package["manifest"]
    if manifest.get("process") and "definitions" in manifest["process"]:
        process = manifest["process"]
        return {name: process["definitions"][name]["description"] for name in process["skills"]}
    if "exports" in manifest:
        return {name: package["skills"][name]["description"] for name in manifest["exports"]}
    name = PurePosixPath(manifest["skill"]).parent.name
    return {name: skill_metadata(package["files"][manifest["skill"]], name)["description"]}


def select_entry(package, name=None):
    entries = public_skills(package)
    if name is not None:
        if not isinstance(name, str) or name not in entries:
            raise FlowError(f"Unknown public skill: {name}")
        return name
    if len(entries) > 1:
        raise FlowError("Select a public skill from the extension entries")
    return next(iter(entries), None)


def install(store, path):
    package = read_package(path)
    existing = store.find("package", package["id"])
    if existing:
        if existing["digest"] != package["digest"]:
            raise FlowError("This package version already exists with different content. Increase its version.")
        record_origin(store, package, path)
        return {"package": package["id"], "installed": False}
    manifest = package["manifest"]
    names = set(public_skills(package))
    if ("definitions" not in (manifest.get("process") or {})
            and manifest["id"] != bundled_core()["manifest"]["id"] and "flowkit" in names):
        raise FlowError("Skill name already owned by core")
    for other in store.list("package"):
        definition = other["manifest"]
        if ("definitions" not in (manifest.get("process") or {})
                and "definitions" not in (definition.get("process") or {})
                and definition["id"] != manifest["id"] and names.intersection(public_skills(other))):
            raise FlowError(f"Skill name already owned by {definition['id']}")
    store.put("package", package["id"], package)
    record_origin(store, package, path)
    return {"package": package["id"], "installed": True}


def record_origin(store, package, directory):
    """Keep verified installation provenance outside immutable package bytes."""
    value = {"directory": str(Path(directory).resolve()), "digest": package["digest"]}
    encoded = encode(value)
    row = store.db.execute("SELECT data FROM records WHERE kind='package_origin' AND id=?", (package["id"],)).fetchone()
    if row is None or row[0] != encoded:
        store.put("package_origin", package["id"], value)


def source_file(store, package_id, resource):
    """Return a verified original resource, otherwise an explicitly labelled snapshot."""
    from .catalog_runtime import relative_path
    relative_path(resource)
    package = store.get("package", package_id)
    if resource not in package["files"]:
        raise FlowError(f"Unknown package resource: {resource}")
    origin = store.find("package_origin", package_id)
    if origin and origin.get("digest") == package["digest"]:
        root = Path(origin["directory"])
        candidate = root / resource
        try:
            if candidate.resolve().is_relative_to(root.resolve()) and candidate.read_bytes() == package["files"][resource].encode("utf-8"):
                return candidate, "original source"
        except OSError:
            pass
    name, version = package_id.split("@", 1)
    return store.root / ".flowkit/packages" / name / version / resource, "installed snapshot (original unavailable or changed)"


def file_snapshot(path, base):
    resolved = (Path(base) / path).resolve()
    text = resolved.read_text(encoding="utf-8")
    return {"path": str(resolved), "content": text, "digest": digest(text)}


def configure(store, package_id, parameters, base, instructions=None, audience="worker"):
    """Resolve provider-owned settings once, including external file contents."""
    package = store.get("package", package_id)
    manifest = package["manifest"]
    if not isinstance(parameters, dict):
        raise FlowError("Parameters must be a YAML mapping")
    values = {**manifest["parameters"]["defaults"], **parameters}
    validate(values, manifest["parameters"]["schema"], "Extension parameters")
    files = {}
    schema_files = {manifest["interface"].get(f"{side}_schema_parameter") for side in ("input", "output")}
    for key, definition in manifest["parameters"]["files"].items():
        if key not in values:
            continue
        if audience == "caller" and definition["audience"] == "worker" and key not in schema_files:
            continue
        if not isinstance(values[key], str):
            raise FlowError(f"File parameter {key} must contain a path")
        snapshot = file_snapshot(values[key], base)
        snapshot["audience"] = definition["audience"]
        if definition["format"] == "yaml":
            snapshot["value"] = load(snapshot["content"])
            if "schema" in definition:
                validate(snapshot["value"], definition["schema"], f"Parameter file {key}")
        files[key] = snapshot
    interface = dict(manifest["interface"])
    for side in ("input", "output"):
        key = interface.get(f"{side}_schema_parameter")
        if key in files:
            check_schema(files[key]["value"])
            interface[side] = files[key]["value"]
    local = {}
    for recipient, path in (instructions or {}).items():
        if audience == "caller" and recipient != "caller":
            continue
        local[recipient] = [file_snapshot(path, base)]
    return {"package": package_id, "package_digest": package["digest"], "parameters": values,
            "files": files, "interface": interface, "instructions": local}


def caller_card(store, configured, skill=None):
    package = store.get("package", configured["package"])
    manifest = package["manifest"]
    process = configured.get("process", manifest.get("process"))
    if process and "definitions" in process:
        entries = {name: process["definitions"][name]["description"] for name in process["skills"]}
        if skill is None and len(entries) != 1:
            return {"extension": package["id"], "description": manifest["description"],
                    "entries": entries, "has_process": True}
        selected = skill if skill is not None else next(iter(entries))
        if selected not in entries:
            raise FlowError(f"Unknown public skill: {selected}")
        definition = process["definitions"][selected]
        layers = [{"source": item["path"], "digest": item["digest"], "text": item["content"]}
                  for item in configured.get("instructions", {}).get("caller", [])]
        return {"extension": package["id"], "skill": selected, "description": definition["description"],
                "contract": definition["contract"], "instructions": layers, "has_process": True}
    if "exports" in manifest:
        entries = public_skills(package)
        if skill is None and len(entries) != 1:
            return {"extension": package["id"], "description": manifest["description"],
                    "entries": entries, "has_process": manifest["process"] is not None}
        selected = select_entry(package, skill)
        caller_path = package["skills"][selected]["path"]
    else:
        select_entry(package, skill)
        caller_path = manifest.get("caller_instructions", manifest["skill"])
    layers = [{"source": f"{package['id']}/{caller_path}",
               "text": package["files"][caller_path]}]
    for item in configured["instructions"].get("caller", []):
        layers.append({"source": item["path"], "digest": item["digest"], "text": item["content"]})
    card = {"extension": package["id"], "description": manifest["description"],
            "instructions": layers,
            "parameters": {key: configured["parameters"][key]
                           for key in manifest["parameters"]["caller"] if key in configured["parameters"]},
            "files": {key: value for key, value in configured["files"].items() if value["audience"] == "both"},
            "result_material_types": configured["interface"]["result_material_types"],
            "has_process": manifest["process"] is not None}
    process = manifest["process"]
    partial = bool(process and "entry" in process and selected != process["entry"])
    if partial:
        card["result_material_types"] = []
        card["has_process"] = False
    if "when" in manifest:
        card["when"] = manifest["when"]
    for side in ("input", "output"):
        if not partial and side in configured["interface"]:
            card[f"{side}_schema"] = configured["interface"][side]
    return card


def attributes_schema(material_type):
    """Compile concise field declarations into a closed JSON Schema object."""
    properties, required = {}, []
    for name, declaration in material_type.get("attributes", {}).items():
        field = {key: value for key, value in declaration.items() if key != "required"}
        check_schema(field)
        properties[name] = field
        if declaration.get("required", False):
            required.append(name)
    return {"type": "object", "properties": properties,
            "required": required, "additionalProperties": False}


@lru_cache(maxsize=1)
def bundled_core():
    return read_package(Path(__file__).parent / "bundled" / "core")


@lru_cache(maxsize=1)
def bundled_core_records():
    bundled = Path(__file__).with_name("bundled")
    archives = [read_package(path) for path in sorted(bundled.glob("core-*")) if path.is_dir()]
    return tuple((package, encode(package)) for package in (*archives, bundled_core()))


def bootstrap(store):
    """Install core atomically; opening a workspace only compares canonical bytes."""
    def missing():
        absent = []
        for package, expected in bundled_core_records():
            record = store.db.execute(
                "SELECT data FROM records WHERE kind='package' AND id=?", (package["id"],)
            ).fetchone()
            if record is None:
                absent.append(package)
            elif record[0] != expected:
                saved = load(record[0])
                if (not isinstance(saved, dict) or saved.get("files") != package["files"]
                        or saved.get("digest") != package["digest"]):
                    raise FlowError("Bundled core version already exists with different content")
        return absent

    missing()
    for package, _ in bundled_core_records():
        root = Path(__file__).with_name("bundled")
        directory = root / ("core" if package["id"] == bundled_core()["id"] else "core-" + package["manifest"]["version"])
        record_origin(store, package, directory)
    if not missing():
        return False
    store.db.execute("BEGIN IMMEDIATE")
    try:
        absent = missing()
        for package in absent:
            store.put("package", package["id"], package)
        store.db.commit()
        return bool(absent)
    except BaseException:
        store.db.rollback()
        raise
