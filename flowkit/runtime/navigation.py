"""Discover published notes without letting working edits or foreign targets redefine them."""
from __future__ import annotations

from difflib import unified_diff

from .database import digest
from .errors import FlowError
from .materials import _parts, _relation_targets, _title, material_map, read_material, visible_record
from .paths import local_path, utf8
from .state import Snapshot


def wiki_root(registry, instance):
    for key in registry.route(instance):
        package = registry.instance(key)['config']['extension']
        if registry.package(package)['manifest'].get('knowledge') == 'descendants':
            return key
    return None


def _members(registry, instance, session_project):
    root = wiki_root(registry, instance)
    if root is None:
        raise FlowError('wiki_unavailable', f'No enclosing wiki for {instance}', instance=instance)
    if session_project and wiki_root(registry, session_project) != root:
        raise FlowError('session_scope', 'This session is outside the requested wiki', instance=instance)
    return root, [r['id'] for r in registry.instances() if root in registry.route(r['id'])]


def read_wiki(snapshot, instance, id, version, *, session_project):
    _, owners = _members(snapshot.registry, instance, session_project)
    for owner in sorted(owners, key=lambda key: key != instance):
        if visible_record(snapshot, owner, id, version, required=False) is not None:
            # Never collect the other member's work tree as this command's post-state.
            return read_material(Snapshot(snapshot.registry), owner, id, version)
    raise FlowError('material_missing', f'Material {id}@{version} is not available in this wiki',
                    id=id, version=version)


def saved_note(snapshot, owner, row):
    """Resolve only an actual placement, never a foreign ID copied into a local map."""
    note, path = row['note'], row['path']
    store = snapshot.registry.store
    saved = store.db.execute('''SELECT r.digest FROM material_locations l
        JOIN material_revisions r ON r.id=l.id AND r.version=l.version
        WHERE l.instance=? AND l.path=? AND l.id=? AND l.version=?''',
        (owner, path, note['id'], note['version'])).fetchone()
    if saved is None:
        raise FlowError('material_missing', f'No saved placement for {owner}/{path}; check material restore',
                        instance=owner, path=path)
    raw = store.captured(saved['digest'])
    header, body = _parts(raw, path, published=True)
    if any(header.get(key) != value for key, value in note.items()):
        raise FlowError('material_map_mismatch', f'Material and map differ at {path}', path=path)
    if 'digest' in row:
        raw = body.encode('utf-8')
        if digest(raw) != row['digest'] or {**note, **row['metadata']} != header:
            raise FlowError('material_map_mismatch', f'Index and snapshot differ at {path}', path=path)
    return raw, header, body


def difference(path, version, saved, working):
    # Keep line endings significant, including changes to the final newline.
    before = utf8(saved, path).splitlines(keepends=True)
    after = utf8(working, path).splitlines(keepends=True)
    diff = unified_diff(before, after, f'{path}@{version}', f'{path} (working)')
    return ''.join(line if line.endswith('\n') else line + '\n\\ No newline at end of file\n' for line in diff)


def _change(snapshot, owner, entry, saved):
    path = entry['path']
    working = snapshot.read_optional(owner, path)
    if working is None:
        raise FlowError('material_missing', f'Current material file does not exist: {path}', path=path)
    if working == saved:
        return None
    return {**entry, 'digest': digest(working), 'diff': difference(path, entry['version'], saved, working)}


def _references(registry, owners):
    """Only need identities here, not a global lookup of the target or its path."""
    return {(row['id'], row['version']) for owner in owners for row in registry.db.execute('''
        SELECT id,version FROM material_revisions WHERE instance=?
        UNION ALL SELECT id,version FROM material_imports WHERE instance=?''', (owner, owner))}


def navigate(snapshot, instance, *, query=None, path=None, wiki=False, session_project=None):
    result = {'instance': instance, 'map_revision': None, 'changes': []}
    if query is not None:
        query = query.strip().casefold()
        if not query:
            raise FlowError('invalid_arguments', 'Supply a nonempty search string')
        result['matches'] = []
    else:
        path = local_path(path).as_posix()
    owners = [instance]
    if wiki:
        result['root'], owners = _members(snapshot.registry, instance, session_project)
        result['members'] = []

    current, edges = {}, []
    for owner in owners:
        # Do not capture other members' state trees in a session's post-state.
        view = snapshot if owner == instance else Snapshot(snapshot.registry)
        rows, revision = {}, None
        if not wiki or 'material_map' in view.config(owner):
            _, index, rows, _ = material_map(view, owner, check_files=False)
            revision = index['revision']
        if owner == instance:
            result['map_revision'] = revision
            if path is not None and 'note' not in rows.get(path, {}):
                raise FlowError('material_missing', f'No published note at {path}', path=path, instance=owner)
        if wiki:
            result['members'].append({'instance': owner, 'map_revision': revision})
        for local, row in sorted(rows.items()):
            if 'note' not in row:
                continue
            saved, header, body = saved_note(view, owner, row)
            relations = list(_relation_targets(header))
            title = _title(body, local)
            entry = {**row['note'], 'path': local, 'title': title}
            if wiki:
                entry['instance'] = owner
            if 'role' in row:
                entry['role'] = row['role']
            if change := _change(view, owner, entry, saved):
                result['changes'].append(change)
            if query is not None:
                if any(query in field.casefold() for field in (local, title, body)):
                    result['matches'].append(entry)
            else:
                if instance == owner and path == local:
                    result['material'] = entry
                # Prefer the caller's own placement if a note is also imported elsewhere.
                if owner == instance or entry['id'] not in current:
                    current[entry['id']] = entry
                for name, target in relations:
                    edge = {'source': entry, 'relation': name, 'target': target}
                    if wiki:
                        edge['instance'] = owner
                    edges.append(edge)
    if query is not None:
        return result

    result.update(incoming=[], outgoing=[])
    known = _references(snapshot.registry, owners)
    for edge in edges:
        target = edge['target']
        if target['kind'] == 'note':
            if (target['id'], target['version']) not in known:
                edge['unresolved'] = True
            if target['id'] in current:
                edge['current'] = current[target['id']]
            if target['id'] == result['material']['id']:
                result['incoming'].append(edge)
        elif target['id'] not in owners:
            edge['unresolved'] = True
        if edge['source'] == result['material']:
            result['outgoing'].append(edge)
    return result


def markdown(result):
    def label(note):
        owner = note.get('instance', result['instance'])
        role = ' · ' + note['role'] if 'role' in note else ''
        return (f"`{owner}` · `{note['path']}` — {note['title']}{role} · "
                f"`{note['id']}@{note['version']}` · `{note['type']}`")

    def describe(edge, incoming):
        target = edge['target']
        ref = f"{target['id']}@{target['version']}" if target['kind'] == 'note' else f"instance:{target['id']}"
        text = f"`{edge['relation']}` → `{ref}`"
        if incoming:
            text = label(edge['source']) + ' · ' + text
        if 'current' in edge:
            text += ' · current: ' + label(edge['current'])
        if edge.get('unresolved'):
            text += ' (unresolved)'
        return '- ' + text

    lines = [f"**{result['instance']}** · map {result['map_revision']}"]
    if 'root' in result:
        lines.append(f"Wiki `{result['root']}`: " + ', '.join(m['instance'] for m in result['members']))
    if 'matches' in result:
        lines.extend(['- ' + label(m) for m in result['matches']] or ['No matching published notes.'])
    else:
        lines.append(label(result['material']))
        for key in ('incoming', 'outgoing'):
            lines.append(f"\n**{key.title()}** ({len(result[key])})")
            lines.extend(describe(edge, key == 'incoming') for edge in result[key])
    for change in result['changes']:
        lines.extend(['\n**Unpublished changes** · ' + label(change),
                      'Show the difference and ask whether to accept, merge or leave it. Do not overwrite.',
                      '```diff', change['diff'].rstrip('\n'), '```'])
    return '\n'.join(lines) + '\n'
