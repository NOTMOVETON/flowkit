"""Exact material graph traversal over the current map or the historical store."""
from __future__ import annotations

from collections import defaultdict, deque
import json

from .errors import FlowError
from .materials import material_map, parse_ref, visible_record


def _key(ref):
    return ref['kind'], ref['id'], ref.get('version')


def _reference(key):
    kind, id, version = key
    return {'kind': kind, 'id': id, **({'version': version} if kind == 'note' else {})}


def _source_records(snapshot, instance, scope, current):
    if scope == 'current':
        return [visible_record(snapshot, instance, id, v) for kind,id,v in current]
    return snapshot.registry.store.db.execute('''SELECT DISTINCT r.* FROM material_revisions r
        LEFT JOIN material_imports i ON r.id=i.id AND r.version=i.version AND i.instance=?
        WHERE r.instance=? OR i.instance IS NOT NULL ORDER BY r.id,r.version''', (instance, instance))


def material_graph(snapshot, instance, ref, *, scope='current', direction='both', relation=None):
    if scope not in ('current', 'history') or direction not in ('incoming', 'outgoing', 'both'):
        raise FlowError('invalid_graph_query', 'Unknown graph scope or direction', scope=scope, direction=direction)
    snapshot.registry.instance(instance)
    snapshot.touch(instance)
    current = {}
    if snapshot.config(instance).get('material_map') is not None:
        _, _, _, by_id = material_map(snapshot, instance, check_files=False)
        current = {_key(parse_ref({'id': id, 'version': row['note']['version']})): row['path'] for id,row in by_id.items()}
    requested = _key(parse_ref(ref))
    if requested[0] == 'note':
        visible_record(snapshot, instance, requested[1], requested[2])
    elif requested[1] != instance:
        raise FlowError('unknown_instance', 'Select a local starting instance', instance=requested[1])
    outgoing, incoming = defaultdict(list), defaultdict(list)
    edges = []
    for row in _source_records(snapshot, instance, scope, current):
        source = ('note', row['id'], row['version'])
        header = json.loads(row['header'])
        for declaration in header.get('relations', []):
            id = declaration['relation']
            if relation is not None and relation not in (id, id.split('@', 1)[0]):
                continue
            target = _key(parse_ref(declaration['target']))
            edge_id = len(edges)
            edges.append((source, target, id))
            outgoing[source].append(edge_id)
            incoming[target].append(edge_id)
    db = snapshot.registry.store.db
    lineage = [dict(event=json.loads(row['event']), id=row['sequence']) for row in db.execute(
        'SELECT sequence,event FROM material_lineage WHERE instance=? ORDER BY sequence', (instance,))]

    def describe(node):
        kind,id,version = node
        if kind == 'instance':
            if id != instance:
                return {**_reference(node), 'unresolved': True, 'message': 'Outside the local graph'}
            live = snapshot.registry.instance(id)
            return {**_reference(node), 'path': str(live['path']), 'instance': id}
        row = visible_record(snapshot, instance, id, version, required=False)
        if row is None:
            return {**_reference(node), 'unresolved': True, 'message': 'Edition unavailable in the local graph'}
        return {**_reference(node), 'current': node in current, 'historical': node not in current,
                'instance': row['instance'], 'path': current.get(node, row['source_path']), 'digest': row['digest'],
                'title': row['title'], 'type': json.loads(row['header'])['type']}

    def status(source, id):
        row = visible_record(snapshot, instance, source[1], source[2])
        try:
            snapshot.registry.definition('relation', id, owner=snapshot.instance_owner(row['instance']))
        except FlowError as exc:
            return {'unresolved': True, 'message': exc.message}
        return {}

    queue = deque([requested])
    seen_nodes, seen_edges = set(), set()
    nodes, found_edges = [], []
    while queue:
        key = queue.popleft()
        if key in seen_nodes:
            continue
        seen_nodes.add(key)
        nodes.append(describe(key))
        neighbors = []
        if direction != 'incoming':
            neighbors.extend(outgoing[key])
        if direction != 'outgoing':
            neighbors.extend(incoming[key])
        for index in neighbors:
            if index in seen_edges:
                continue
            seen_edges.add(index)
            source, target, id = edges[index]
            found_edges.append({'source': _reference(source), 'target': _reference(target),
                                'relation': id, **status(source, id)})
            queue.append(target if key == source else source)
    applicable_lineage = [item for item in lineage if any(_key(r) in seen_nodes
                           for r in item['event']['from'] + item['event']['to'])]
    return {'instance': instance, 'scope': scope, 'direction': direction,
            'nodes': nodes, 'edges': found_edges, 'lineage': applicable_lineage}
