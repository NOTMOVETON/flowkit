"""Plan and apply a confirmed package reassignment within one workspace."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from uuid import uuid4

from . import native_skills, work
from .archive_contracts import ArchiveContracts
from .contracts import Owner, Scope
from .database import digest, encoded
from .errors import FlowError
from .materials import _validate_header, material_map
from .paths import read_file
from .registry import Registry
from .roadmaps import validate_plan
from .state import Snapshot
from .upgrade_bindings import pointer, rewrite


@dataclass(frozen=True)
class Manifest:
    path: Path
    before: bytes
    after: bytes
    record: dict
    changes: list[dict]

    def evidence(self):
        return {'path': str(self.path), 'before': digest(self.before), 'after': digest(self.after),
                'changes': self.changes}


@dataclass
class Plan:
    public: dict
    manifests: dict[str, Manifest]
    native: native_skills.Plan | None
    files: dict[tuple[str, str], bytes | None]


def _differences(before, after, path=()):
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(before.keys() | after.keys()):
            if key not in before or key not in after:
                yield {'pointer': pointer((*path, key)), 'before': before.get(key), 'after': after.get(key),
                       'change': 'add' if key in after else 'remove'}
            else:
                yield from _differences(before[key], after[key], (*path, key))
    elif before != after:
        yield {'pointer': pointer(path), 'before': before, 'after': after}


def _project(record):
    return record['config']


def _route_dependents(first: Registry, second: Registry, selected) -> list[str]:
    records = first.instances() + second.instances()
    affected = set(selected)
    while True:
        readers = {record['id'] for record in records
                   if _project(record).get('parent') in affected
                   or affected.intersection(_project(record).get('connections', {}).values())}
        if readers <= affected:
            return sorted(affected)
        affected.update(readers)


def _work_owners(first: Registry, second: Registry, sources) -> list[str]:
    pending = list(sources)
    seen = set()
    while pending:
        instance = pending.pop()
        if instance in seen:
            continue
        seen.add(instance)
        for registry in (first, second):
            try:
                config = registry.instance(instance)['config']
            except FlowError as exc:
                if exc.code != 'unknown_instance':
                    raise
                continue
            if parent := config.get('parent'):
                pending.append(parent)
            pending.extend(config.get('connections', {}).values())
    return sorted(seen)


def _material_headers(snapshot, instance):
    rows = snapshot.registry.db.execute('''SELECT DISTINCT r.header FROM material_revisions r
        LEFT JOIN material_imports i ON r.id=i.id AND r.version=i.version AND i.instance=?
        WHERE r.instance=? OR i.instance IS NOT NULL ORDER BY r.header''', (instance, instance))
    return [json.loads(row[0]) for row in rows]


def _pins(snapshot, instance, new_scope):
    registry = snapshot.registry
    config = snapshot.config(instance)
    needed = set()
    owner = Owner('instance', instance, 'instance.yaml')
    checked = set()

    def retain(kind, identifier):
        if (kind, identifier) in checked:
            return
        checked.add((kind, identifier))
        if not any(registry.declared_definition(key, kind, identifier) for key in new_scope):
            needed.add(registry.definition(kind, identifier, owner=owner).owner.id)

    for role in config.get('roles', {}).values():
        for kind, choices in role.get('types', {}).items():
            retain('type', kind)
            # The type and its placement template can have different providers.
            template = choices.get('template', '')
            if template.startswith('pkg:'):
                needed.add(template[4:].partition('/')[0])
    placements = material_map(snapshot, instance, check_files=False)[3] if 'material_map' in config else {}
    archive = ArchiveContracts(snapshot, instance, placements)
    for header in _material_headers(snapshot, instance):
        if archive.covers(header):
            continue
        retain('type', header['type'])
        for relation in header.get('relations', []):
            retain('relation', relation['relation'])
    for row in placements.values():
        retain('type', row['note']['type'])
    for _, subject in work._works(snapshot, instance):
        selection = subject.get('skill', {})
        needed.add(selection.get('package'))
        if (definition := subject.get('process_definition', '')).startswith('pkg:'):
            needed.add(definition[4:].partition('/')[0])
    return needed - {None}


def _load_receipt(registry, receipt):
    if registry.db.execute("""SELECT 1 FROM sqlite_schema WHERE name='workspace_upgrades'""").fetchone() is None:
        raise FlowError('unknown_upgrade_receipt', f'Unknown upgrade receipt {receipt}', receipt_id=receipt)
    row = registry.db.execute('SELECT receipt FROM workspace_upgrades WHERE id=?', (receipt,)).fetchone()
    if row is None:
        raise FlowError('unknown_upgrade_receipt', f'Unknown upgrade receipt {receipt}', receipt_id=receipt)
    return json.loads(row[0])


def _check_candidates(files):
    for captured in files:
        if not captured.role.startswith('candidate:'):
            continue
        try:
            current = Path(captured.path).read_bytes()
        except OSError as exc:
            raise FlowError('source_changed', f'Candidate manifest became unavailable: {captured.path}',
                            path=captured.path) from exc
        if current != captured.raw:
            raise FlowError('source_changed', f'Candidate manifest changed after capture: {captured.path}',
                            path=captured.path, expected_digest=digest(captured.raw), actual_digest=digest(current))


def _input(command, args):
    _check_candidates(command.request.files)
    if receipt := args.get('rollback'):
        previous = _load_receipt(command.registry, receipt)
        return previous['to'], previous['from'], previous['selected'], {}, previous['manifests']
    candidates = {file.role.removeprefix('candidate:'): file for file in command.request.files
                  if file.role.startswith('candidate:')}
    return args['from_package'], args['to_package'], sorted(args['instances']), candidates, {}


def _manifests(snapshot, old, new, selected, candidates, reversal, blockers):
    registry = snapshot.registry
    manifests = {}
    pins = {}
    old_scope = registry.package_scope(Owner('package', old, 'extension.yaml'))
    new_scope = registry.package_scope(Owner('package', new, 'extension.yaml'))
    for instance in selected:
        try:
            record = registry.instance(instance)
            path = Path(record['path'])
            before = registry.instance_bytes(instance)
            live = registry._read_config(path)
            if live != before:
                raise FlowError('config_changed', 'Live manifest differs from its registered bytes',
                                path=str(path), expected_digest=digest(before), actual_digest=digest(live))
            original = record['config']
            retained = _pins(snapshot, instance, new_scope)
            pins[instance] = sorted(retained & old_scope)
            if instance in reversal:
                if digest(before) != reversal[instance]['after']:
                    raise FlowError('stale_config', 'Manifest changed since the upgrade receipt',
                                    path=str(path), expected_digest=reversal[instance]['after'],
                                    actual_digest=digest(before))
                after = registry.store.captured(reversal[instance]['before'])
            elif instance in candidates:
                after = candidates[instance].raw
            else:
                after, changes = rewrite(before, original, old, new, keep_old=bool(retained & (old_scope - new_scope)),
                                         source=str(path), package_closure=registry.package_closure)
            if before == after:
                raise FlowError('upgrade_binding_not_found', f'No selected binding changes in {instance}',
                                instance=instance, package=old)
            candidate = registry._instance_record(instance, str(path), after, digest(after))
            config = candidate['config']
            if config.get('id') != instance or config.get('parent') != original.get('parent'):
                raise FlowError('upgrade_identity_changed', 'A candidate must preserve instance ID and parent',
                                instance=instance, path=str(path))
            if instance in reversal or instance in candidates:
                changes = list(_differences(original, config))
            manifests[instance] = Manifest(path, before, after, candidate, changes)
        except (FlowError, OSError) as exc:
            if isinstance(exc, OSError):
                exc = FlowError('source_unavailable', str(exc))
            blockers.append(_blocker(instance, exc))
    return manifests, pins


def _blocker(instance, exc, **fields):
    return {**exc.details, 'code': exc.code, 'message': exc.message, 'instance': instance, **fields}


def _validate_resources(snapshot, instance):
    from .work_tree import validate_tree

    registry = snapshot.registry
    record = registry.instance(instance)
    registry._check_instance(record, registry.instance_bytes(instance))
    for resource in snapshot.resources(instance):
        if resource == 'works/tree':
            validate_tree(snapshot, instance)
            continue
        document = snapshot.document(instance, resource)
        if resource.startswith('roadmaps/'):
            validate_plan(snapshot, instance, document.id, document.value, verify_links=True)
    placements = material_map(snapshot, instance)[3] if 'material_map' in snapshot.config(instance) else {}
    archive = ArchiveContracts(snapshot, instance, placements)
    for header in _material_headers(snapshot, instance):
        _validate_header(snapshot, instance, header, archive=archive)


def _sources(rendered):
    return [
        [(source.get('owner'), source.get('id'), source.get('address'), source.get('requested')) for source in
         [fragment['source'], *fragment.get('chain', []), *fragment.get('dependencies', [])]]
        for fragment in rendered.fragments
    ]


def _schema_binding(snapshot, instance, document, subject):
    resources = snapshot.resources(instance)
    selected = resources[document.resource]
    shape = tuple(selected.get(key) for key in ('path', 'type', 'schema', 'roadmap'))
    if link := subject.get('plan_item'):
        plan = resources.get(f"roadmaps/{link['plan']}", {})
        shape += (plan.get('path'), plan.get('schema'))
    return shape


def _migration_preserves_work(before, after, owner, doc, work_id):
    from .work_tree import migrated_work

    original = before.resources(owner).get('works/tree')
    if original is None or original != after.resources(owner).get('works/tree'):
        return False
    if before.registry.instance(owner)['root'] != after.registry.instance(owner)['root']:
        return False
    migrated = migrated_work(after, owner, work_id, doc.id, doc.path)
    if migrated is None:
        return False
    legacy = migrated['legacy']
    return legacy['digest'] == digest(before.read(owner, doc.path)) and legacy['value'] == doc.value


def _check_assignments(before, after, owner, blockers):
    """An open assignment must still name the same work and selected skill after upgrade."""
    from . import work_assignment, work_tree
    from .assignment_view import render_assignment

    if not work_tree.enabled(before, owner):
        return
    _, original = work_tree._stored(before, owner)
    active = [node for node in original.current.values()
              if 'assignment' in node and node['status'] in {'open', 'in_progress'}]
    if not active:
        return
    proposed = work_tree._stored(after, owner)[1].current if work_tree.enabled(after, owner) else {}
    for node in active:
        identifier = node['id']
        try:
            if proposed.get(identifier, {}).get('assignment') != node['assignment']:
                raise FlowError('work_binding_changed', 'Open assignment changes or disappears')
            details = work_assignment.restore(after, owner, node)
            # Even a stable route can lose a dynamic include or an exact input.
            inputs = work_assignment.assignment_inputs(after, details.assignment)
            render_assignment(after, owner, details, inputs, Scope(project=owner, instance=owner), ())
        except FlowError as exc:
            blockers.append(_blocker(owner, exc, work=identifier, status=node['status'],
                                     command=f'flowkit work show {owner} {identifier}'))


def _check_work(before, after, owners, affected, blockers):
    for owner in owners:
        try:
            before.registry.instance(owner)
            if owner in affected:
                _check_assignments(before, after, owner, blockers)
            documents = list(work._works(before, owner))
        except FlowError as exc:
            if owner in affected:
                blockers.append(_blocker(owner, exc))
            continue
        for doc, subject in documents:
            if owner not in affected and subject.get('skill', {}).get('project') not in affected:
                continue
            work_id = subject.get('id')
            stage = None
            command = f'flowkit work show {owner} {work_id} --state {doc.id}'
            try:
                if _migration_preserves_work(before, after, owner, doc, work_id):
                    continue
                _, _, _, definition, field = work._saved(before, owner, work_id, doc.id)
                stage = subject[field]
                transitions = definition.get('transitions', {}).values()
                known = {value for rule in transitions for value in (rule['from'], rule['to'])}
                if definition.get('initial') is not None:
                    known.add(definition['initial'])
                if stage not in known:
                    raise FlowError('unknown_work_stage', f'Pinned workflow does not declare stage {stage}')
                proposed, _, _, _, _ = work._saved(after, owner, work_id, doc.id)
                if not any(rule['from'] == stage for rule in transitions):
                    continue
                if _schema_binding(before, owner, doc, subject) != _schema_binding(after, owner, proposed, subject):
                    raise FlowError('work_binding_changed', 'Slot or roadmap declaration changes')
                original = work.work_instructions(before, owner, work_id, state_id=doc.id)
                projected = work.work_instructions(after, owner, work_id, state_id=doc.id)
                if original.text != projected.text or _sources(original) != _sources(projected):
                    raise FlowError('work_instruction_changed', 'Effective saved instructions change')
            except FlowError as exc:
                blockers.append(_blocker(owner, exc, work=work_id, state=doc.id, status=stage, command=command))


def _plan(command, args, check_scope):
    registry, before = command.registry, command.snapshot
    old, new, selected, candidates, reversal = _input(command, args)
    for instance in selected:
        check_scope(command, instance)
    old_record, new_record = registry.package(old), registry.package(new)
    blockers = []
    manifests, pins = _manifests(before, old, new, selected, candidates, reversal, blockers)
    overlay = Registry(registry.store, candidate_instances={
        instance: (manifest.record, manifest.after) for instance, manifest in manifests.items()})
    after = Snapshot(overlay)
    affected = _route_dependents(registry, overlay, selected)
    owners = _work_owners(registry, overlay, affected)
    if command.active is not None:
        registered = {row['id'] for row in registry.instances()}
        for instance in sorted((set(affected) | set(owners)) & registered):
            try:
                check_scope(command, instance)
            except FlowError as exc:
                if exc.code != 'session_scope':
                    raise
                raise FlowError(exc.code, exc.message, **exc.details,
                                recovery='Open a session that reaches all affected projects, or run the workspace update without a session') from exc
    native = None
    for instance, manifest in manifests.items():
        try:
            scope = overlay.package_scope(Owner('instance', instance, manifest.path.name))
            if new not in scope:
                raise FlowError('upgrade_target_unbound', f'Candidate does not declare access to {new}', package=new)
        except FlowError as exc:
            blockers.append(_blocker(instance, exc))
    for instance in affected:
        try:
            _validate_resources(after, instance)
        except (FlowError, OSError) as exc:
            if not isinstance(exc, FlowError):
                exc = FlowError('source_unavailable', str(exc))
            blockers.append(_blocker(instance, exc))
    _check_work(before, after, owners, affected, blockers)
    try:
        native = native_skills.plan_instances(after, affected)
    except (FlowError, OSError) as exc:
        if not isinstance(exc, FlowError):
            exc = FlowError('source_unavailable', str(exc))
        blockers.append(_blocker(exc.details.get('instance'), exc))
    native_plan = native.response() if native is not None else {'entries': [], 'plan_digest': None}
    for entry in native_plan['entries']:
        if entry.get('conflict'):
            blockers.append({'code': 'native_skill_conflict', 'instance': entry['instance'],
                             'path': entry['location'], 'message': entry['conflict']})
    inputs = []
    files = {}
    for stage, view in (('before', before), ('after', after)):
        for (instance, path), raw in sorted(view.files.items()):
            root = view.registry.instance(instance)['root']
            files[root, path] = raw
            inputs.append({'view': stage, 'instance': instance, 'path': str(Path(root) / path),
                           'digest': digest(raw) if raw is not None else None})
    public = {'workspace': str(registry.store.root), 'from': old, 'to': new,
              'packages': {old: old_record['digest'], new: new_record['digest']},
              'selected': selected, 'affected': affected, 'rollback_of': args.get('rollback'),
              'manifests': {instance: manifest.evidence() for instance, manifest in manifests.items()},
              'candidate_sources': {key: {'path': file.path, 'digest': digest(file.raw)}
                                    for key, file in candidates.items()},
              'preserved_pins': pins, 'native_skills': native_plan, 'blockers': blockers,
              'applicable': not blockers, 'inputs': inputs}
    observed_configs = {row['id']: row['config_digest'] for row in registry.instances()
                        if row['id'] in set(affected) | set(owners)}
    public['plan_digest'] = digest(encoded({**public, 'observed_configs': observed_configs}).encode())
    return Plan(public, manifests, native, files)


def _verify_files(files):
    for (root, path), expected in files.items():
        try:
            raw = read_file(root, path)
        except FileNotFoundError:
            raw = None
        if raw != expected:
            location = str(Path(root) / path)
            raise FlowError('source_changed', f'Upgrade input changed while planning: {location}', path=location,
                            expected_digest=digest(expected) if expected is not None else None,
                            actual_digest=digest(raw) if raw is not None else None)


def run(command, args, check_scope):
    plan = _plan(command, args, check_scope)
    public = plan.public
    store = command.database
    if command.call_id is not None:
        for manifest in plan.manifests.values():
            store.snapshot(manifest.before)
            store.snapshot(manifest.after)
    if command.request.operation.name == 'upgrade.preview':
        return public
    if args['expected_plan'] != public['plan_digest']:
        raise FlowError('stale_upgrade_plan', 'The upgrade plan changed. Preview it again.',
                        expected_plan=args['expected_plan'], plan_digest=public['plan_digest'], blockers=public['blockers'])
    if not public['applicable']:
        raise FlowError('upgrade_blocked', 'The selected upgrade plan has blockers',
                        plan_digest=public['plan_digest'], blockers=public['blockers'])
    _check_candidates(command.request.files)
    _verify_files(plan.files)
    for instance, manifest in plan.manifests.items():
        actual = manifest.record['config_digest']
        store.stage(manifest.path.parent, manifest.path.name, manifest.before, manifest.after)
        store.db.execute('UPDATE instances SET config=?,digest=? WHERE id=?', (manifest.after, actual, instance))
        store.snapshot(manifest.before)
        store.snapshot(manifest.after)
    if plan.native is not None:
        plan.native.apply(store)
    receipt = uuid4().hex
    record = {**public, 'receipt_id': receipt}
    store.db.execute('INSERT INTO workspace_upgrades VALUES (?,?)', (receipt, encoded(record)))
    return record
