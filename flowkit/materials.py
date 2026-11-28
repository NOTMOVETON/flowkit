"""Immutable Markdown revisions and exact graph references."""

from pathlib import Path
import uuid

from .packages import schema, validate, safe_id, attributes_schema, bundled_core
from .storage import encode, digest
from .storage_error import FlowError
from .yamlio import load, dump


def references(store, values):
    if not isinstance(values, list):
        raise FlowError("Materials must be a list of {id, revision} references")
    result = []
    seen = set()
    for ref in values:
        if not isinstance(ref, dict) or set(ref) not in ({"id", "revision"}, {"id", "version"}):
            raise FlowError("Every material reference must contain exactly id and revision or version")
        safe_id(ref["id"])
        revision = ref.get("revision", ref.get("version"))
        if type(revision) is not int or not 1 <= revision <= 2**63 - 1:
            raise FlowError("Material revision must be a positive 64-bit integer")
        key = (ref["id"], revision)
        if key in seen:
            raise FlowError("Duplicate material reference")
        seen.add(key)
        result.append(store.material(*key))
    return result


def summary(material):
    return {"id": material["id"], "revision": material["revision"],
            "instance": material["instance"], "type": material["header"]["type"],
            "title": material.get("title", material["header"].get("title", material["id"])), "path": material["path"],
            "digest": material["digest"]}


def draft(text, *, plain=False):
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        if plain:
            return {}, text
        raise FlowError("Material requires YAML frontmatter")
    end = next((index for index, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if end is None:
        raise FlowError("Unclosed material frontmatter")
    header = load("".join(lines[1:end]))
    if not isinstance(header, dict):
        raise FlowError("Material header must be a mapping")
    return header, "".join(lines[end + 1:]).lstrip("\n")


def add(store, owner, package_id, path, allow_new=True, *, source=None):
    text = Path(path).read_text(encoding="utf-8") if source is None else source
    header, body = draft(text)
    return save(store, owner, package_id, Path(path).stem, header, body, allow_new)


def core_for_type(store, name):
    """Use the requested core release for a pinned name, or the bundled default."""
    if isinstance(name, str) and name.startswith("core.") and "@" in name:
        return store.get("package", "core@" + name.split("@", 1)[1])
    return store.get("package", bundled_core()["id"])


def save(store, owner, package_id, filename_title, header, body, allow_new=True,
         *, placed_path=None, mapped_target=None):
    package = store.get("package", package_id)
    if "revision" in header:
        raise FlowError("New revisions use based_on in the draft. The engine assigns revision.")
    kind = header.get("type", "core.note")
    if not isinstance(kind, str):
        raise FlowError("Material type must be a string")
    core = core_for_type(store, kind)
    core_version = core["manifest"]["version"]
    header.setdefault("type", kind)
    own_suffix = "@" + package["manifest"]["version"]
    own_pinned = kind.endswith(own_suffix) and kind.removesuffix(own_suffix) in package["manifest"]["material_types"]
    if "@" in kind and not own_pinned and kind != "core.note@" + core_version:
        raise FlowError(f"This instance does not define material type {kind}")
    if own_pinned or kind in ("core.note", "core.note@" + core_version):
        header["title"] = filename_title
    if not body.strip():
        raise FlowError("Material body must be nonempty")
    is_core = kind in ("core.note", "core.note@" + core_version)
    if is_core:
        header["type"] = "core.note@" + core_version
    identifier = safe_id(header.get("id", str(uuid.uuid4())))
    latest = store.db.execute("SELECT MAX(revision) FROM materials WHERE id=?", (identifier,)).fetchone()[0]
    if latest is None and not allow_new:
        raise FlowError("A finished run can revise its existing notes. Create a new run for new materials.")
    based_on = header.pop("based_on", None)
    if latest is not None:
        old = store.material(identifier, latest)
        if old["instance"] != owner:
            raise FlowError("A note keeps its owning instance")
        if (old.get("instance_file") or "view_path" in old) and placed_path is None:
            raise FlowError("Instance materials require material.place to revise their published file")
        if type(based_on) is not int or based_on != latest:
            raise FlowError(f"Note changed or based_on is missing. Current revision is {latest}")
        if old["header"]["type"].split("@", 1)[0] != header.get("type").split("@", 1)[0]:
            raise FlowError("A note keeps its type across revisions")
    elif based_on is not None:
        raise FlowError("A new note has no based_on revision")
    next_revision = (latest or 0) + 1
    if "version" in header and (type(header["version"]) is not int or header["version"] != next_revision):
        raise FlowError(f"Note version must be {next_revision}")
    header.update(id=identifier, revision=next_revision)
    if is_core or own_pinned:
        header["version"] = next_revision
    header.setdefault("relations", [])
    validate({key: value for key, value in header.items() if key != "version"}, schema("material"), "Material header")
    types = dict(package["manifest"]["material_types"])
    types.update({name + own_suffix: definition for name, definition in list(types.items())})
    if core:
        types.update(core["manifest"]["material_types"])
        if "core.note" in types:
            types["core.note@" + core_version] = types["core.note"]
    if header["type"] not in types:
        raise FlowError(f"This instance does not define material type {header['type']}")
    definition = types[header["type"]]
    validate(header.get("attributes", {}), attributes_schema(definition), "Material attributes")
    relation_types = definition.get("relations", {})
    default_core = core if core["id"] == bundled_core()["id"] else core_for_type(store, None)
    common = available_relations(package, default_core)
    seen = set()
    for relation in header["relations"]:
        target_id, target_revision = relation_target(relation)
        if type(target_revision) is not int or not 1 <= target_revision <= 2**63 - 1:
            raise FlowError("Relation revision must be a positive 64-bit integer")
        if mapped_target is not None and store.db.execute(
            "SELECT 1 FROM materials WHERE id=? AND revision=?", (target_id, target_revision)
        ).fetchone() is None:
            target = mapped_target(target_id, target_revision)
        else:
            target = store.material(target_id, target_revision)
        label = relation["relation"]
        if label.startswith("core.") and "@" in label and label not in common:
            pinned = available_relations(core_for_type(store, label))
            if label in pinned:
                common[label] = pinned[label]
        if label in common:
            label, declaration, _provider = common[label]
            relation["relation"] = label
            allowed = declaration.get("to")
            sources = declaration.get("from")
            if sources and "*" not in sources and header["type"].split("@", 1)[0] not in sources:
                raise FlowError(f"Invalid relation source: {label}")
        elif label in relation_types:
            declaration = relation_types[label]
            allowed = declaration.get("targets") if isinstance(declaration, dict) else declaration
        else:
            raise FlowError(f"Undeclared relation: {label}")
        if allowed is not None and "*" not in allowed and target["header"]["type"].split("@", 1)[0] not in allowed:
            raise FlowError(f"Invalid typed relation: {label} to {target['header']['type']}")
        key = (label, target_id, target_revision)
        if key in seen:
            raise FlowError("Duplicate relation")
        seen.add(key)
    title = header.get("title", filename_title)
    if is_core or own_pinned:
        header.pop("revision")
        header.pop("title", None)
    markdown = "---\n" + dump(header) + "---\n\n" + body.rstrip() + "\n"
    material = {"id": identifier, "revision": next_revision, "instance": owner,
                "header": header, "markdown": markdown, "digest": digest(markdown),
                "title": title, "path": f"materials/{owner}/{identifier}/v{next_revision}.md"}
    if placed_path is not None:
        material["instance_file"] = True
        material["path"] = placed_path
    store.db.execute("INSERT INTO materials VALUES (?,?,?,?)",
                     (identifier, next_revision, owner, encode(material)))
    return summary(material)


def relation_target(relation):
    target = relation["target"]
    if isinstance(target, dict):
        return target["id"], target["version"]
    return target, relation["revision"]


def graph(store, identifier, revision, direction="outgoing", relation=None, index=None):
    if direction not in ("outgoing", "incoming", "both"):
        raise FlowError("Graph direction must be outgoing, incoming or both")
    pending = [(identifier, revision)]
    root = index.get(identifier, revision) if index is not None else store.material(identifier, revision)
    snapshots = {(identifier, revision): root}
    visited = set()
    nodes, edges, edge_keys = [], [], set()
    incoming = {}
    if direction in ("incoming", "both"):
        stored = (load(row[0]) for row in store.db.execute("SELECT data FROM materials ORDER BY rowid"))
        for material in (index.snapshots() if index is not None else []):
            snapshots[(material["id"], material["revision"])] = material
        sources = {**{(item["id"], item["revision"]): item for item in stored}, **snapshots}
        for material in sources.values():
            source = (material["id"], material["revision"])
            for link in material["header"].get("relations", []):
                incoming.setdefault(relation_target(link), []).append((source, link))
    while pending:
        current = pending.pop()
        if current in visited:
            continue
        visited.add(current)
        material = snapshots.get(current)
        if material is None and index is not None:
            material = index.get(*current, required=False)
        if material is None:
            material = store.material(*current)
        nodes.append(summary(material))
        candidates = []
        if direction in ("outgoing", "both"):
            candidates.extend((current, link, relation_target(link)) for link in material["header"].get("relations", []))
        if direction in ("incoming", "both"):
            candidates.extend((source, link, current) for source, link in incoming.get(current, []))
        for source, link, target in candidates:
            label = link["relation"]
            if relation is not None and label != relation and ("@" in relation or label.split("@", 1)[0] != relation):
                continue
            key = (source, label, target)
            if key not in edge_keys:
                edges.append({"source": {"id": source[0], "revision": source[1]},
                              "relation": label,
                              "target": {"id": target[0], "revision": target[1]}})
                edge_keys.add(key)
            pending.append(source if current == target else target)
    return {"nodes": nodes, "edges": edges}


def describe(package, name, core_package=None, include_relations=False):
    if not isinstance(name, str) or not name:
        raise FlowError("Material type must be a nonempty string")
    selected = package
    key = name
    if name.startswith("core.") and core_package:
        selected = core_package
    suffix = "@" + selected["manifest"]["version"]
    key = name.removesuffix(suffix)
    types = selected["manifest"]["material_types"]
    common = available_relations(package, core_package)
    if name in common:
        label, definition, provider = common[name]
        return {"relation": label, **instruction_description(provider, definition, "description")}
    if not isinstance(key, str) or key not in types:
        raise FlowError(f"This package does not define material type {name}")
    definition = types[key]
    result = {"type": name, **instruction_description(selected, definition, "instructions"),
              "header_schema": schema("material"),
              "attributes_schema": attributes_schema(definition)}
    if selected is core_package and key == "core.note":
        result["header_schema"] = pinned_header_schema(key + suffix)
    elif name == key + suffix:
        result["header_schema"] = pinned_header_schema(name)
    if include_relations:
        result["relation_types"] = {label: instruction_description(provider, declaration, "description")
            for alias, (label, declaration, provider) in common.items() if alias == label}
    return result


def instruction_description(package, definition, key):
    resource = definition.get(key)
    text = package["files"].get(resource)
    result = {"definition": definition, "instructions": text}
    if text is not None:
        result["instruction_source"] = f"{package['id']}/{resource}"
    return result


def pinned_header_schema(name):
    result = schema("material")
    result["required"] = ["id", "version", "type"]
    result["properties"]["version"] = result["properties"].pop("revision")
    result["properties"].pop("title")
    result["properties"]["version"]["description"] = "Immutable note version assigned by the engine."
    result["properties"]["type"]["const"] = name
    return result


def available_relations(*packages):
    result = {}
    for package in packages:
        if package:
            for name, declaration in package["manifest"].get("relation_types", {}).items():
                pinned = name + "@" + package["manifest"]["version"]
                entry = (pinned, declaration, package)
                result[name] = entry
                result[pinned] = entry
    return result
