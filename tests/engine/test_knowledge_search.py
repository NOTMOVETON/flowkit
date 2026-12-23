import pytest

from flowkit.engine.knowledge import knowledge
from flowkit.engine.model import EngineError, Instance, Package, Project


A = '10000000-0000-4000-8000-000000000001'
B = '10000000-0000-4000-8000-000000000002'
C = '10000000-0000-4000-8000-000000000003'
D = '10000000-0000-4000-8000-000000000004'
READING = 'lab.reading'
TRIALS = 'lab.trials'
OTHER = 'lab2.reading'
PRIVATE = 'lab.private'


@pytest.fixture
def project(tmp_path):
    package = Package('core@1.0.0', tmp_path, {}, 'digest')
    instances = {
        address: Instance(address, package, {'notes': address != PRIVATE}, {})
        for address in (READING, TRIALS, OTHER, PRIVATE)
    }
    return Project(tmp_path, {}, instances, {'lab': {}, 'lab2': {}})


def call(project, operation, **args):
    return knowledge(project, 'test-session', operation, args)


def relation(id, version=1):
    return {
        'relation': 'core.based_on@0.3.0',
        'target': {'kind': 'note', 'id': id, 'version': version},
    }


def save(project, id, body, *, instance=READING, expected_version=0, relations=None):
    args = {
        'instance': instance,
        'id': id,
        'body': body,
        'expected_version': expected_version,
    }
    if relations is not None:
        args['relations'] = relations
    return call(project, 'notes.save', **args)['ref']


def hit_map(result):
    return {entry['ref']: entry for entry in result['results']}


def test_search_pinned_historical_target(project):
    earlier = save(project, A, 'Trial A measured 60 rpm at 12 V.')
    claim = save(project, B, 'The motor reached the requested speed.', relations=[relation(A)])
    latest = save(project, A, 'Trial A measured 61 rpm at 12 V.', expected_version=1)

    result = call(project, 'search', instance=READING, query='MOTOR', depth=1)
    assert [entry['ref'] for entry in result['results']] == [claim, earlier]
    assert result['truncated'] is False
    entries = hit_map(result)
    assert entries[claim]['distance'] == 0
    assert entries[claim]['path'] == [claim]
    assert entries[claim]['matches'] == ['literal']
    assert entries[earlier]['distance'] == 1
    assert entries[earlier]['path'] == [claim, earlier]
    assert entries[earlier]['matches'] == ['graph']
    assert entries[earlier]['current'] is False
    assert entries[earlier]['excerpt'] == 'Trial A measured 60 rpm at 12 V.'
    assert latest not in entries

    result = call(project, 'search', instance=READING, query='61 rpm', depth=8)
    assert list(hit_map(result)) == [latest]


def test_diamond_cycle_shortest_paths_and_limit(project):
    a = save(project, A, 'Underlying rule.')
    b = save(project, B, 'First measurement.', relations=[relation(A)])
    c = save(project, C, 'Second measurement.', relations=[relation(A)])
    d = save(project, D, 'Needle in the final report.', relations=[relation(C), relation(B)])

    zero = call(project, 'search', instance=READING, query='needle')
    assert list(hit_map(zero)) == [d]
    shallow = call(project, 'search', instance=READING, query='needle', depth=1)
    assert list(hit_map(shallow)) == [d, b, c]
    full = call(project, 'search', instance=READING, query='needle', depth=8)
    assert list(hit_map(full)) == [d, b, c, a]
    assert hit_map(full)[a]['distance'] == 2
    assert hit_map(full)[a]['path'] == [d, b, a]

    limited = call(project, 'search', instance=READING, query='needle', depth=8, limit=2)
    assert limited == {'results': full['results'][:2], 'truncated': True}

    multiple = call(
        project, 'search', instance=READING, query='needle', depth=8,
        semantic_refs=[{'instance': READING, 'ref': b}, {'instance': READING, 'ref': d}],
    )
    entries = hit_map(multiple)
    assert entries[d]['matches'] == ['literal', 'semantic']
    assert entries[b]['matches'] == ['semantic']
    assert entries[a]['distance'] == 1
    assert entries[a]['path'] == [b, a]


def test_search_scope_and_instance_targets(project):
    instance_target = {'relation': 'core.about@0.3.0', 'target': {'kind': 'instance', 'id': TRIALS}}
    ref = save(project, A, 'Straße motor details.', relations=[instance_target])
    save(project, A, 'Straße motor hidden in lab2.', instance=OTHER)
    save(project, A, 'Straße motor measurement.', instance=TRIALS)
    save(project, B, 'More measurement data.', instance=TRIALS)

    scoped = call(project, 'search', space='lab', query='STRASSE', depth=8)
    assert [(entry['instance'], entry['ref']) for entry in scoped['results']] == [
        (READING, ref), (TRIALS, ref),
    ]
    assert all(entry['distance'] == 0 for entry in scoped['results'])
    local = call(project, 'search', instance=READING, query='motor', depth=8)
    assert [(entry['instance'], entry['ref']) for entry in local['results']] == [(READING, ref)]
    empty = call(project, 'search', space='lab', query='unknown')
    assert empty == {'results': [], 'truncated': False}


@pytest.mark.parametrize('which', ['stale', 'missing', 'outside', 'disabled'])
def test_invalid_semantic_seeds_are_rejected(project, which):
    old = save(project, A, 'Older note.')
    current = save(project, A, 'Current note.', expected_version=1)
    outside = save(project, B, 'Outside scope.', instance=OTHER)
    invalid = {
        'stale': {'instance': READING, 'ref': old},
        'missing': {'instance': READING, 'ref': f'{B}@1'},
        'outside': {'instance': OTHER, 'ref': outside},
        'disabled': {'instance': PRIVATE, 'ref': f'{C}@1'},
    }[which]
    with pytest.raises(EngineError) as error:
        call(
            project, 'search', space='lab', query='Current',
            semantic_refs=[{'instance': READING, 'ref': current}, invalid],
        )
    assert error.value.code == 'invalid_semantic_ref'
    assert error.value.details == {}


def test_semantic_only_search_combines_with_graph(project):
    a = save(project, A, 'Underlying definition.')
    b = save(project, B, 'Different wording.', relations=[relation(A)])
    result = call(
        project, 'search', instance=READING, depth=1,
        semantic_refs=[{'instance': READING, 'ref': b}],
    )
    assert list(hit_map(result)) == [b, a]
    assert hit_map(result)[b]['matches'] == ['semantic']
    assert hit_map(result)[a]['matches'] == ['graph']


def test_literal_excerpt_preserves_match_in_original_markdown(project):
    ref = save(project, A, 'ß' * 400 + ' Target Straße. ' + 'x' * 500)
    result = call(project, 'search', instance=READING, query='TARGET STRASSE')
    excerpt = hit_map(result)[ref]['excerpt']
    assert 'Target Straße.' in excerpt
    assert len(excerpt) <= 240


def test_current_graph_does_not_follow_old_source_edges(project):
    dependency = save(project, A, 'Archived source dependency.')
    old = save(project, B, 'Earlier explanation.', relations=[relation(A)])
    claim = save(project, C, 'Needle in current claim.', relations=[relation(B)])
    current = save(project, B, 'Replacement explanation.', expected_version=1, relations=[])

    result = call(project, 'search', instance=READING, query='needle', depth=8)
    assert list(hit_map(result)) == [claim, old]
    assert current not in hit_map(result)
    assert dependency not in hit_map(result)

    # Neither the newer source nor the deleted historical edge is in this projection.
    result = call(project, 'search', instance=READING, query='replacement', depth=8)
    assert list(hit_map(result)) == [current]
    result = call(project, 'search', instance=READING, query='archived source', depth=8)
    assert list(hit_map(result)) == [dependency]


def test_incoming_current_edge_is_traversed(project):
    a = save(project, A, 'Needle in definition.')
    b = save(project, B, 'Measurement.', relations=[relation(A)])
    result = call(project, 'search', instance=READING, query='needle', depth=1)
    assert list(hit_map(result)) == [a, b]
    assert hit_map(result)[b]['path'] == [a, b]
