"""Search current notes and expand exact published references within their collections."""

from collections import defaultdict, deque
from heapq import nsmallest

from ..model import EngineError, Project
from .store import current_notes, enabled_instances, load_note

NoteKey = tuple[str, str]


def _invalid_semantic_ref() -> EngineError:
    return EngineError(
        'invalid_semantic_ref',
        'Semantic references must identify current notes in the selected scope.',
    )


def _path(key: NoteKey, parents: dict[NoteKey, NoteKey | None]) -> list[str]:
    refs = []
    node: NoteKey | None = key
    while node is not None:
        refs.append(node[1])
        node = parents[node]
    return refs[::-1]


def _excerpt(body: str, query: str) -> str:
    body = body.strip()
    if len(body) <= 240 or not query:
        return body[:240]
    offset = body.casefold().find(query)
    if offset < 0:
        return body[:240]

    # Case folding may expand a character (for example, ß becomes ss). Locate
    # the original matching character so the excerpt preserves the note's text.
    remaining = offset
    for position, character in enumerate(body):
        remaining -= len(character.casefold())
        if remaining < 0:
            start = max(0, position - 80)
            return body[start:start + 240]
    return body[:240]


def search(project: Project, args: dict) -> dict:
    instances = sorted(enabled_instances(project, args))
    semantic = {
        (entry['instance'], entry['ref']) for entry in args.get('semantic_refs', [])
    }
    if any(instance not in instances for instance, _ in semantic):
        raise _invalid_semantic_ref()

    query = args.get('query', '').casefold()
    depth = args.get('depth', 0)
    limit = args.get('limit', 20)
    current: set[NoteKey] = set()
    matches: dict[NoteKey, list[str]] = {}
    adjacency: dict[NoteKey, set[NoteKey]] = defaultdict(set)

    for instance in instances:
        for note in current_notes(project, instance):
            key = (instance, note['ref'])
            current.add(key)
            reasons = []
            if query and query in note['body'].casefold():
                reasons.append('literal')
            if key in semantic:
                reasons.append('semantic')
            if reasons:
                matches[key] = reasons

            if depth:
                for relation in note['relations']:
                    target = relation['target']
                    if target['kind'] != 'note':
                        continue
                    target_key = (instance, f"{target['id']}@{target['version']}")
                    adjacency[key].add(target_key)
                    adjacency[target_key].add(key)

    if not semantic <= current:
        raise _invalid_semantic_ref()

    seeds = sorted(matches)
    pending = deque(seeds)
    distances = dict.fromkeys(seeds, 0)
    parents: dict[NoteKey, NoteKey | None] = dict.fromkeys(seeds)

    while pending:
        key = pending.popleft()
        distance = distances[key]
        if distance == depth:
            continue
        for neighbor in sorted(adjacency.get(key, ())):
            if neighbor in distances:
                continue
            if neighbor not in current:
                # Validate a historical target before it can connect other visible notes.
                load_note(project, *neighbor)
            distances[neighbor] = distance + 1
            parents[neighbor] = key
            pending.append(neighbor)

    # Keep only references, paths and match reasons while traversing. Fetch bodies for
    # the limited result page from the same locked project snapshot.
    selected = nsmallest(limit, distances, key=lambda key: (distances[key], *key))
    results = []
    for key in selected:
        instance, ref = key
        note = load_note(project, instance, ref)
        results.append({
            'instance': instance,
            'ref': ref,
            'distance': distances[key],
            'path': _path(key, parents),
            'matches': matches.get(key, ['graph']),
            'excerpt': _excerpt(note['body'], query),
            'current': key in current,
        })
    return {'results': results, 'truncated': len(distances) > limit}
