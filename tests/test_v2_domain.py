from pathlib import Path

import pytest

from flowkit.runtime.database import Database
from flowkit.runtime.errors import FlowError
from flowkit.runtime.graph import material_graph
from flowkit.runtime.materials import (
    PublicationRequest, import_materials, move_material, place, placement_context, read_material,
    record_lineage, rename_material,
)
from flowkit.runtime.registry import Registry
from flowkit.runtime.roadmaps import next_item, reorder_item, update_item
from flowkit.runtime.state import Snapshot, get_state, replace_state
from flowkit.runtime.work import create_work, list_works, mutate_work, show_work, work_instructions
from flowkit.runtime.yamlio import dump, load


NOTE_TYPE = 'sample.note@1.0.0'
PART_OF = 'sample.part_of@1.0.0'
REF = {
    'type': 'object', 'additionalProperties': False, 'required': ['kind', 'id', 'version'],
    'properties': {'kind': {'const': 'note'}, 'id': {'type': 'string', 'format': 'uuid'},
                   'version': {'type': 'integer', 'minimum': 1}},
}


def _write(root, path, value):
    destination = root / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(value if isinstance(value, str) else dump(value), encoding='utf-8')


def _work_package(root):
    declared = 'sample@1.0.0'
    _write(root, 'extension.yaml', {'id': 'sample', 'version': '1.0.0', 'process': 'process.yaml',
                                    'ontology': 'ontology.yaml'})
    _write(root, 'delivery.md', '---\nname: deliver\ndescription: Delivery instructions\n---\n# Deliver\n')
    _write(root, 'caller.md', '---\nname: caller\ndescription: Caller instructions\n---\n# Caller\n')
    views = {
        'header': {'text': 'Heading'}, 'brief': {'text': 'Handoff'},
        'full': {'assembly': ['base', 'task'], 'base': {'text': 'Base instructions'},
                 'task': {'text': 'Read the complete work'}},
    }
    _write(root, 'process.yaml', {
        'workflows': {'review': 'actions.yaml#/review'},
        'skills': {'deliver': {'source': 'delivery.md', 'views': views},
                   'caller': {'source': 'caller.md', 'views': views, 'use': {
                       'remote': {'target': 'connection:review/deliver'},
                   }}},
    })
    _write(root, 'ontology.yaml', {'schemas': {'ref': REF},
        'types': {NOTE_TYPE: {
            'description': 'A test note', 'format': 'markdown-frontmatter',
            'instructions': {'text': 'Write a note'},
            'schema': {'type': 'object', 'additionalProperties': False,
                       'required': ['id', 'version', 'type', 'relations'],
                       'properties': {**{k: REF['properties'][k] for k in ('id', 'version')},
                                      'type': {'const': NOTE_TYPE},
                                      'relations': {'type': 'array', 'items': {'type': 'object',
                                          'required': ['relation', 'target'], 'additionalProperties': False,
                                          'properties': {'relation': {'const': PART_OF},
                                                         'target': {'$ref': '#/schemas/ref'}}}}}},
        }},
        'relations': {PART_OF: {'description': 'Contains a note', 'instructions': {'text': 'Describe a part'},
                               'source_types': [NOTE_TYPE], 'target_types': [NOTE_TYPE]}},
    })
    candidate_schema = {'$ref': f'pkg:{declared}/ontology.yaml#/schemas/ref'}
    decision = {'type': 'object', 'additionalProperties': False,
                'required': ['candidate', 'approved', 'decision_by', 'message'],
                'properties': {'candidate': candidate_schema, 'approved': {'type': 'boolean'},
                               'decision_by': {'type': 'string', 'pattern': r'\S'},
                               'message': {'type': 'string', 'pattern': r'\S'},
                               'published': {'type': 'object', 'required': ['id', 'version'],
                                             'additionalProperties': False, 'properties': {
                                                 k: REF['properties'][k] for k in ('id', 'version')}}}}
    _write(root, 'actions.yaml', {'review': {'id': 'review', 'initial': 'ready', 'binding': {'status': 'status'},
        'transitions': {
            'begin': {'operation': 'work.begin', 'from': 'ready', 'to': 'active', 'effects': {'work.step': 'present'}},
            'present': {'operation': 'work.advance', 'from': 'active', 'to': 'awaiting',
                        'argument_schema': {'type': 'object', 'required': ['input'],
                                            'properties': {'input': candidate_schema}},
                        'effects': {'work.presented_candidate': 'argument.input'}},
            'accept': {'operation': 'work.finish', 'from': 'awaiting', 'to': 'accepted',
                       'argument_schema': {'type': 'object', 'required': ['result'], 'properties': {'result': decision}},
                       'requires': ['argument.result.approved == true',
                                    'argument.result.candidate == state.work.presented_candidate'],
                       'effects': {'work.result': 'argument.result', 'plan_item.status': 'done',
                                   'plan_item.result': 'argument.result'}},
        },
    }})


def _setup(root):
    package = root / 'sample-package'
    _work_package(package)
    database = Database(root, create=True)
    with database.transaction(write=True):
        Registry.initialize(database)
    registry = Registry(database)
    with database.transaction(write=True):
        registry.install(package)
    for id in ('caller', 'reviewer', 'mirror'):
        project = root / 'projects' / id
        config = {'id': id, 'extension': 'sample@1.0.0', 'resources': {
            'material_map': 'content/map.yaml',
            'roles': {'notes': {'directory': 'content/notes', 'types': {NOTE_TYPE: {}}}, 'entry': {}},
            'states': {'review': {'path': 'state/review.yaml', 'type': 'review', 'workflows': ['review'],
                                  'roadmap': 'release'},
                       'checkpoint': {'path': 'state/checkpoint.yaml', 'type': 'review-checkpoint'}},
            'state_index': 'state/index.yaml',
            'state_types': {'review': {'directory': 'state/allocated', 'workflows': ['review']}},
            'roadmaps': {'release': {'path': 'plan/release.yaml'}},
        }}
        if id == 'caller':
            config['connections'] = {'review': 'reviewer'}
        _write(project, 'project.yaml', config)
        _write(project, 'content/map.yaml', {'format_version': 1, 'revision': 1, 'files': []})
        _write(project, 'state/review.yaml', {'revision': 1, 'work': None})
        _write(project, 'state/checkpoint.yaml', {'revision': 1, 'cursor': 'scan'})
        _write(project, 'plan/release.yaml', {'revision': 1, 'order': ['blue', 'green', 'gate'], 'items': {
            'blue': {'process': 'review', 'status': 'planned'}, 'green': {'process': 'review', 'status': 'planned'},
            'gate': {'kind': 'terminal', 'status': 'planned', 'depends_on': ['blue', 'green']},
        }})
        with database.transaction(write=True):
            registry.register(project / 'project.yaml')
    return database, registry


@pytest.fixture
def runtime(tmp_path):
    db, registry = _setup(tmp_path)
    try:
        yield db, registry
    finally:
        db.close()


def _draft(body, **meta):
    return ('---\n' + dump(meta) + '---\n\n' + body).encode()


def _place(snapshot, file, revision, body, **meta):
    return place(snapshot, 'reviewer', raw=_draft(body, **meta), to='content/notes/' + file,
                 role='notes', type=NOTE_TYPE, expected_map_revision=revision)


def _ref(out):
    return {'kind': 'note', 'id': out['id'], 'version': out['version']}


def test_guarded_external_work_and_composite_publication(runtime):
    db, registry = runtime
    with db.transaction(write=True):
        snapshot = Snapshot(registry)
        candidate1 = _place(snapshot, 'candidate.md', 1, '# Candidate one\n')
        candidate2 = _place(snapshot, 'candidate.md', 2, '# Candidate two\n', id=candidate1['id'], based_on=1)
    with pytest.raises(FlowError, match='work operations'), db.transaction(write=True):
        replace_state(Snapshot(registry), 'reviewer', 'review', revision=1, value={'work': {'status': 'accepted'}})
    with db.transaction(write=True):
        snapshot = Snapshot(registry)
        result = create_work(snapshot, 'reviewer', workflow='review', skill='caller.remote', project='caller',
                             input={'goal': 'Check the candidate'}, work_id='review-blue', state_id='review',
                             revision=1, plan='release', item='blue', plan_revision=1)
        assert result['skill']['owner'] == 'reviewer'
        assert result['skill']['bindings'][0]['kind'] == 'connection'
        assert result['process_definition'] == 'pkg:sample@1.0.0/actions.yaml#/review'
        second = create_work(snapshot, 'reviewer', workflow='review', skill='caller.remote', project='caller',
                             input={'goal': 'Check independently'}, work_id='review-green', new_state='review',
                             plan='release', item='green', plan_revision=2)
        assert second['state'] != result['state'] and second['revision'] == 1
    with db.transaction(write=True):
        snapshot = Snapshot(registry)
        assert len(list_works(snapshot, 'reviewer')['works']) == 2
        assert 'Base instructions' in work_instructions(snapshot, 'reviewer', 'review-blue').text
        instructions = work_instructions(snapshot, 'reviewer', 'review-blue', pointer='/task').text
        assert 'Read the complete work' in instructions and 'Base instructions' not in instructions
        info = show_work(snapshot, 'reviewer', 'review-blue')
        assert info['input'] == {'goal': 'Check the candidate'}
        mutate_work(snapshot, 'reviewer', 'review-blue', operation='work.begin', revision=2, argument={})
        mutate_work(snapshot, 'reviewer', 'review-blue', operation='work.advance', action='present',
                    revision=3, argument={'input': _ref(candidate2)})
    approved = {'approved': True, 'candidate': _ref(candidate2), 'decision_by': 'human', 'message': 'accepted'}
    def finish(result, map_revision=3):
        publish = PublicationRequest('out.md', 'content/notes/out.md', 'notes', NOTE_TYPE,
                                     map_revision, 'published', b'# Review evidence\n')
        return mutate_work(Snapshot(registry), 'reviewer', 'review-blue', operation='work.finish',
                           revision=4, plan_revision=3, argument={'result': result}, publication=publish)
    with pytest.raises(FlowError) as malformed, db.transaction(write=True):
        finish({**approved, 'approved': 'true'})
    assert malformed.value.code == 'schema_validation'
    with pytest.raises(FlowError) as stale, db.transaction(write=True):
        finish(approved, 1)
    assert stale.value.code == 'stale_revision' and stale.value.details['resource'] == 'material_map'
    with pytest.raises(FlowError, match='Workflow condition'), db.transaction(write=True):
        finish({**approved, 'candidate': _ref(candidate1)})
    with db.transaction(write=True):
        snapshot = Snapshot(registry)
        assert placement_context(snapshot, 'reviewer', role='notes', type=NOTE_TYPE)['map_revision'] == 3
        assert show_work(snapshot, 'reviewer', 'review-blue')['revision'] == 4
        out = finish(approved)
        assert out['status'] == 'accepted' and out['result']['published']['version'] == 1
        assert out['publication']['map_revision'] == 4 and out['plan_revision'] == 4
    with db.transaction(write=True):
        snapshot = Snapshot(registry)
        assert next_item(snapshot, 'reviewer', 'release')['blocked'] == [{'id': 'gate', 'depends_on': ['green']}]
        assert read_material(snapshot, 'reviewer', out['result']['published']['id'], 1)['title'] == 'Review evidence'
        assert show_work(snapshot, 'reviewer', 'review-green')['revision'] == 1
    instance = registry.instance('caller')
    config = instance['config']
    config['connections']['review'] = 'mirror'
    Path(instance['path']).write_text(dump(config), encoding='utf-8')
    with db.transaction(write=True):
        registry.register(instance['path'], expected_config=instance['config_digest'])
    with pytest.raises(FlowError) as changed, db.transaction(write=True):
        work_instructions(Snapshot(registry), 'reviewer', 'review-green')
    assert changed.value.code == 'selection_changed'


def test_roadmap_mutations_and_state_are_independent(runtime):
    db, registry = runtime
    with db.transaction(write=True):
        snapshot = Snapshot(registry)
        assert next_item(snapshot, 'reviewer', 'release')['item'] == 'blue'
        reordered = reorder_item(snapshot, 'reviewer', 'release', 'green', revision=1, first=True)
        assert reordered['revision'] == 2 and reordered['order'] == ['green', 'blue', 'gate']
        assert next_item(snapshot, 'reviewer', 'release')['item'] == 'green'
        checkpoint = replace_state(snapshot, 'reviewer', 'checkpoint', revision=1, value={'cursor': 'review'})
        assert checkpoint['revision'] == 2 and checkpoint['value']['cursor'] == 'review'
    with pytest.raises(FlowError) as cycle, db.transaction(write=True):
        update_item(Snapshot(registry), 'reviewer', 'release', 'green', revision=2, value={'depends_on': ['gate']})
    assert cycle.value.code == 'roadmap_cycle'
    with db.transaction(write=True):
        snapshot = Snapshot(registry)
        assert get_state(snapshot, 'reviewer', 'review')['revision'] == 1
        assert next_item(snapshot, 'reviewer', 'release')['revision'] == 2


def test_material_graph_move_rename_and_import(runtime, tmp_path):
    db, registry = runtime
    example = '```bash\n# code comment\n```\n\n<!--\n# hidden\n-->\n\n# Real title\n'
    with db.transaction(write=True):
        snapshot = Snapshot(registry)
        first = _place(snapshot, 'parent.md', 1, example)
        assert read_material(snapshot, 'reviewer', first['id'], 1)['title'] == 'Real title'
        child = _place(snapshot, 'child.md', 2, '# Child\n', relations=[{'relation': PART_OF, 'target': _ref(first)}])
        renamed = rename_material(snapshot, 'reviewer', first['id'], 1, title='New title', expected_map_revision=3)
        moved = move_material(snapshot, 'reviewer', child['id'], 1, to='content/notes/moved.md', role='notes',
                              expected_map_revision=4)
        notes = material_graph(snapshot, 'reviewer', _ref(child), direction='outgoing')
        assert [x['version'] for x in notes['nodes']] == [1, 1]
        assert notes['nodes'][1]['historical'] is True
        assert material_graph(snapshot, 'reviewer', _ref(renamed), direction='incoming')['edges'] == []
        text = read_material(snapshot, 'reviewer', first['id'], 2)['markdown']
        assert '# code comment' in text and '# hidden' in text and '# New title' in text
        assert moved['version'] == 1
        event = record_lineage(snapshot, 'reviewer', kind='replacement', from_refs=[_ref(child)],
                               to_refs=[_ref(renamed)], reason='Consolidated the summary')
        assert event['event'] == 1
    assert not (tmp_path / 'projects/reviewer/content/notes/child.md').exists()
    imported, receiving = _setup(tmp_path / 'destination')
    try:
        with db.transaction(write=False), imported.transaction(write=True):
            result = import_materials(Snapshot(receiving), 'reviewer', Snapshot(registry), 'reviewer', expected_map_revision=1)
            assert result['copied'] == 3 and result['placements'] == 2
        with db.transaction(write=False), imported.transaction(write=True):
            result = import_materials(Snapshot(receiving), 'reviewer', Snapshot(registry), 'reviewer', expected_map_revision=2)
            assert result['copied'] == result['placements'] == 0
            assert read_material(Snapshot(receiving), 'reviewer', first['id'], 1)['markdown'].endswith(example)
    finally:
        imported.close()
