"""Build the agent-facing context for one request. Rendering never starts work."""

from __future__ import annotations

from ..files import dump_yaml
from ..model import EngineError, Instance, Project
from ..packages import schema_for
from .bindings import caller_parts, delegated_parts, explanations, method_parts
from .document import Context, Document, fenced_yaml, render_part
from .parts import Part, expand
from .routing import ResolvedSkill, normalize_uses, resolve, split_address, validate_inputs


def _catalog(instance: Instance) -> str:
    manifest = instance.package.manifest
    sections = []
    for group in ("skills", "operations", "types", "relations"):
        ontology = group in ("types", "relations")
        owner = manifest.get("ontology", {}) if ontology else manifest
        if not owner.get(group):
            continue
        lines = [f"### {group.capitalize()}"]
        for name, declaration in owner[group].items():
            address = name if ontology else f"{instance.address}.{name}"
            lines.append(f"- `{address}` — {declaration['description']}")
        sections.append("\n".join(lines))
    return "\n\n".join(sections)


def _map(project: Project, space: str | None = None) -> str:
    """List destinations and summaries only. A scoped map stays in the requested subtree."""
    lines = ["## Available destinations"]
    for address, node in project.spaces.items():
        if space and not address.startswith(space + "."):
            continue
        summary = " — ".join(node[k] for k in ("name", "description") if k in node)
        lines.append(f"- Space `{address}`" + (f" — {summary}" if summary else ""))
    for address, instance in project.instances.items():
        if space and not address.startswith(space + "."):
            continue
        values = [instance.package.ref]
        values.extend(instance.config[k] for k in ("name", "description") if k in instance.config)
        lines.append(f"- Instance `{address}` — " + " — ".join(values))
    return "\n".join(lines) if len(lines) > 1 else ""


class _Renderer:
    def __init__(self, project: Project, document: Document):
        self.project = project
        self.doc = document
        self.snapshots: dict[str, dict] = {}

    def fragment(self, target: ResolvedSkill, part: Part, inputs: dict | None) -> str:
        """Only explicit execution sources can read state, once per instance in this answer."""
        if not part.state_fields:
            return render_part(self.project, part, inputs, target.input_schema)
        from ..services import state_read

        address = target.instance.address
        if address not in self.snapshots:
            self.snapshots[address] = state_read(self.project, address)
        snapshot = self.snapshots[address]
        state = snapshot["state"]
        return fenced_yaml(dump_yaml({
            "instance": address,
            "revision": snapshot["revision"],
            "state": {key: state[key] for key in part.state_fields if key in state},
        }))

    def space(self, address: str) -> None:
        config = self.project.spaces[address]
        lines = [f"# {address}"] + ([config["name"]] if "name" in config else [])
        self.doc.add(address, "\n\n".join(lines))
        for field in ("description", "instructions"):
            if field in config:
                self.doc.add(f"{address}.{field}", config[field],
                             slot=f"{address}:space.{field}", explicit=True)
        self.doc.add(f"{address}.map", _map(self.project, address))

    def entry(self, instance: Instance, *, explicit: bool, selected: str | None = None) -> None:
        address = instance.address
        fields = ["space.description", "space.instructions", "instance.metadata",
                  "project.description", "project.instructions", "project.code", "project.documentation"]
        parts = expand(instance, [{"assemble": fields}], project=self.project, where=address)
        for part in parts:
            scope = address.rpartition(".")[0] if part.name.startswith("space.") else address
            self.doc.add(part.source, part.text, slot=f"{scope}:{part.name}", explicit=explicit)

        entry = instance.package.manifest.get("entry")
        if entry and selected != f"{address}.{entry}":
            target = resolve(self.project, f"{address}.{entry}")
            for index, part in enumerate(method_parts(self.project, target)):
                slot = f"{address}:entry:{index}"
                if part.name.startswith("use."):
                    # The whole contract is one implicit parent. A change to a schema
                    # must reissue its title and guidance along with the new fields.
                    route = f"{target.address}.{part.name[4:]}"
                    brief = assemble(self.project, route, mode="brief")
                    self.doc.add(route, brief.text, slot=slot, explicit=explicit, sources=brief.sources)
                else:
                    self.doc.add(part.source, self.fragment(target, part, None),
                                 slot=slot, explicit=explicit)
        self.doc.add(f"{address}.catalog", _catalog(instance), slot=f"{address}:catalog",
                     explicit=explicit)

    def parents(self, selected: Instance | None, address: str | None) -> None:
        entries = self.project.config.get("entry", [])
        for name in entries:
            self.entry(self.project.instances[name], explicit=address in (None, name), selected=address)
        self.doc.add("project.map", _map(self.project), slot="map", explicit=address is None)
        if selected and selected.address not in entries:
            self.entry(selected, explicit=address == selected.address, selected=address)

    def io(self, instance: Instance, declaration: dict, address: str, field: str,
           *, required: list[str] | None = None, depth: int = 2) -> None:
        contract = declaration[field]
        where = f"{address}.{field}"
        _, source = schema_for(instance.package, contract)
        label = contract["schema"] if isinstance(contract["schema"], str) else f"{where}.schema"
        self.doc.add(label, f"{'#' * depth} {field}\n\n{fenced_yaml(source)}")
        if required:
            self.doc.add(f"{where}.required_inputs",
                         "Required on this route: " + ", ".join(f"`{key}`" for key in required))
        for part in explanations(self.project, instance, contract, where):
            self.doc.add(part.source, part.text)

    def contract(self, instance: Instance, definition: dict, address: str, *,
                 title: str | None = None, required: list[str] | None = None) -> None:
        self.doc.add(f"{address}.description", f"{title or '# ' + address}\n\n{definition['description']}")
        for field in ("inputs", "outputs"):
            self.io(instance, definition, address, field, depth=3 if title else 2,
                    required=required if field == "inputs" else None)

    def use(self, caller: ResolvedSkill, alias: str, inputs: dict | None) -> None:
        address = f"{caller.address}.{alias}"
        target = resolve(self.project, address)
        local = alias not in normalize_uses(caller.skill.get("use"), caller.address)
        if local:
            edge = caller.instance.config["use"][alias]
            endpoint = edge["target"]
        else:
            edge = target.edge
            endpoint = address
        self.contract(target.instance, target.skill, endpoint, required=target.required_inputs,
                      title=f"## use.{alias} · `{endpoint}`")
        for part in caller_parts(self.project, caller.instance, edge, address, local=local):
            self.doc.add(part.source, render_part(self.project, part, inputs, caller.input_schema))

    def brief(self, instance: Instance, path: str, address: str) -> None:
        operation = instance.package.manifest.get("operations", {}).get(path)
        if operation is not None:
            self.contract(instance, operation, address)
        elif "." in path:
            parent, _, alias = address.rpartition(".")
            self.use(resolve(self.project, parent), alias, None)
        else:
            target = resolve(self.project, address)
            self.contract(instance, target.skill, address, required=target.required_inputs)

    def execute(self, target: ResolvedSkill, inputs: dict | None, delegated: bool) -> None:
        if inputs is not None:
            validate_inputs(target, inputs)
        if delegated:
            for part in delegated_parts(self.project, target):
                self.doc.add(part.source, self.fragment(target, part, inputs))
        else:
            self.parents(target.instance, target.address)
        if inputs is not None:
            self.doc.add("assignment", "# Assigned values\n\n" + fenced_yaml(dump_yaml(inputs)))

        address = target.address
        self.doc.add(address, f"# {address}")
        for field, value in target.skill.items():
            where = f"{address}.{field}"
            if field == "description":
                self.doc.add(where, value)
            elif field in ("inputs", "outputs"):
                self.io(target.instance, target.skill, address, field,
                        required=target.required_inputs if field == "inputs" else None)
            elif field == "instructions":
                self.doc.add(where, "## instructions")
                for part in method_parts(self.project, target):
                    if part.name.startswith("use."):
                        self.use(target, part.name[4:], inputs)
                    else:
                        self.doc.add(part.source, self.fragment(target, part, inputs))
            elif field == "use":
                for alias in normalize_uses(value, where):
                    self.use(target, alias, inputs)
            elif field == "operations":
                for name in value:
                    operation = target.instance.package.manifest["operations"][name]
                    endpoint = f"{target.instance.address}.{name}"
                    self.contract(target.instance, operation, endpoint,
                                  title=f"## operation.{name} · `{endpoint}`")


def assemble(
    project: Project,
    address: str | None = None,
    *,
    mode: str = "open",
    inputs: dict | None = None,
    received: dict[str, str] | None = None,
    full: bool = False,
    limit_bytes: int | None = None,
) -> Context:
    """Return a complete answer and the parent fragments eligible for acknowledgement."""
    if mode not in ("open", "delegated", "brief"):
        raise EngineError("invalid_context", "Unknown context request mode.", mode=mode)
    if limit_bytes is not None and (type(limit_bytes) is not int or limit_bytes < 1):
        raise EngineError("invalid_context", "The context byte limit must be a positive integer.")
    if address is not None and not isinstance(address, str):
        raise EngineError("invalid_address", "Expected a dotted address.")
    doc = Document(project, {} if full else received or {}, limit_bytes)
    renderer = _Renderer(project, doc)
    if address is None or address in project.spaces or address in project.instances:
        if mode != "open" or inputs is not None:
            raise EngineError("invalid_context", "Specify a skill for this request.")
        if address in project.spaces:
            renderer.space(address)
        else:
            renderer.parents(project.instances.get(address), address)
    elif mode == "brief":
        if inputs is not None:
            raise EngineError("invalid_context", "A brief has no assigned values.")
        renderer.brief(*split_address(project, address), address)
    else:
        renderer.execute(resolve(project, address), inputs, mode == "delegated")
    return doc.finish()
