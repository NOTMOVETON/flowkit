"""Registered occurrence additions and their effective instruction views."""
from copy import deepcopy

import pytest

from flowkit.runtime.assembly import assemble, session_view, skill_children, skill_view
from flowkit.runtime.contracts import Scope
from flowkit.runtime.errors import FlowError
from flowkit.runtime.occurrence import restore_occurrence, select_occurrence
from flowkit.runtime.resolver import Resolver
from flowkit.runtime.state import Snapshot

from test_v2_registry import install, local_registry, package, register, write


def _skill(root, label, *, uses=None, views=None):
    write(root, f'{label}.md', f'---\nname: {label}\ndescription: Info {label}\n---\nBODY {label}'.encode())
    return {'source': f'{label}.md', 'use': uses or {}, 'views': {
        'header': {'file': 'skill:/source#/frontmatter/name'},
        'brief': {'text': f'BRIEF {label}'},
        'full': {'assembly': ['task'], 'task': {'file': 'skill:/source#/body'}},
        **(views or {}),
    }}


@pytest.fixture
def occurrences(tmp_path, local_registry):
    r = local_registry
    core, code, research = (tmp_path / label for label in ('core', 'code', 'research'))
    package(core, 'core@0.3.4', process='process.yaml')
    write(core, 'process.yaml', {'skills': {'flowkit': _skill(core, 'flowkit')}})
    package(code, 'code@1.0.0', process='process.yaml', dependencies=['core@0.3.4'])
    package(research, 'research@1.0.0', process='process.yaml')
    write(code, 'children.md', b'{{#each children}}{{path}};{{/each}}')
    write(code, 'process.yaml', {'skills': {
        'discuss': _skill(code, 'discuss', uses={
            'architecture': {'target': 'architecture'}, 'scenarios': {'target': 'scenarios'},
            'foreign': {'target': 'connection:experiments/prototype'},
        }),
        'implement': _skill(code, 'implement', uses={'discuss': {'target': 'discuss'}}),
        'architecture': _skill(code, 'architecture', uses={'inspect': {'target': 'inspect'}}, views={
            'catalog': {'render': {'data': {'children': '$skill.children'}, 'template': 'children.md'}},
        }),
        'scenarios': _skill(code, 'scenarios'), 'inspect': _skill(code, 'inspect'),
    }})
    write(research, 'process.yaml', {'skills': {
        'prototype': _skill(research, 'prototype', uses={'measure': {'target': 'measure'}}, views={
            'contract': {'text': 'PACKAGE CONTRACT'},
            'full': {'assembly': ['task', 'policy'], 'task': {'file': 'skill:/source#/body'},
                     'policy': {'file': 'instance:/policy.md'}},
        }),
        'measure': _skill(research, 'measure'),
    }})
    for root in (core, code, research):
        install(r, root)
    project, lab, other, descendant = (tmp_path / label for label in ('project', 'lab', 'other', 'descendant'))
    for root, instance in ((lab, 'lab'), (other, 'other')):
        write(root, 'instance.yaml', {'id': instance, 'extension': 'research@1.0.0',
                                    'occurrences': {'prototype': {'instructions': {'text': 'LAB ROOT ONLY'}}}})
        write(root, 'policy.md', b'LAB POLICY')
        register(r, root)
    config = {
        'id': 'rsvp-dev', 'extension': 'code@1.0.0', 'connections': {'experiments': 'lab'},
        'space': {'skills': {'discuss': 'discuss'}},
        'context': {'views': {'baseline': {'text': 'PROJECT BASELINE'}}},
        'occurrences': {'discuss.architecture': {
            'instructions': {'assembly': ['limits', 'examples'], 'limits': {'text': 'SYNTHETIC ONLY'},
                             'examples': {'text': 'COMPARE POSITIONS'}},
            'use': {
                'prototype': {
                    'target': 'connection:experiments/prototype', 'required_inputs': ['hypothesis'],
                    'shared': {'file': 'shared.md'},
                    'views': {
                        'brief': {'file': 'instance:/policy.md'},
                        'contract': {'assembly': ['parent', 'policy', 'body'], 'parent': {'include': 'parent:/header'},
                                     'policy': {'file': 'policy.md'}, 'body': {'file': 'skill:/source#/body'}},
                        'describe': {'text': 'NAMED DESCRIBE'},
                    },
                },
                'extra': {'target': 'scenarios'},
                'hidden': {'target': 'connection:unbound/measure', 'optional': True},
            },
        }},
    }
    write(project, 'binding.yaml', config)
    write(project, 'policy.md', b'PROJECT POLICY')
    write(project, 'shared.md', b'EXPERIMENT HANDOFF')
    register(r, project / 'binding.yaml')
    write(descendant, 'instance.yaml', {'id': 'descendant', 'extension': 'code@1.0.0', 'parent': 'rsvp-dev'})
    register(r, descendant)
    return r, project / 'binding.yaml', config


def test_exact_local_instructions_and_children_in_skill_and_session_views(occurrences):
    r, _, _ = occurrences
    snapshot = Snapshot(r)
    scope = Scope(project='rsvp-dev', instance='rsvp-dev')
    chosen = select_occurrence('rsvp-dev', 'discuss.architecture', snapshot)
    full = skill_view(chosen, 'full', scope, snapshot)
    assert full.text == 'BODY architecture\n\nSYNTHETIC ONLY\n\nCOMPARE POSITIONS'
    assert full.fragments[-1]['source']['address'].endswith('#/occurrences/discuss.architecture/instructions/examples/text')
    assert session_view('rsvp-dev', scope, snapshot, occurrence=chosen).text.endswith(full.text)
    assert skill_view(chosen, 'full', scope, snapshot, pointer='/task').text == 'BODY architecture'
    assert skill_view(chosen, 'brief', scope, snapshot).text == 'BRIEF architecture'
    paths = ['discuss.architecture.inspect', 'discuss.architecture.prototype', 'discuss.architecture.extra']
    assert [row['path'] for row in skill_children(chosen, scope, snapshot)] == paths
    assert skill_view(chosen, 'catalog', scope, snapshot).text == ';'.join(paths) + ';'
    for path in ('discuss', 'architecture', 'discuss.scenarios', 'implement.discuss.architecture',
                 'discuss.architecture.inspect', 'discuss.foreign'):
        selected = select_occurrence('rsvp-dev', path, snapshot)
        assert 'SYNTHETIC ONLY' not in skill_view(selected, 'full', scope, snapshot).text
        assert 'LAB ROOT ONLY' not in skill_view(selected, 'full', scope, snapshot).text
        assert not any(row['path'].endswith('.prototype') for row in skill_children(selected, scope, snapshot))
    with pytest.raises(FlowError, match='not bound') as unbound:
        select_occurrence('rsvp-dev', 'discuss.architecture.hidden', snapshot)
    assert unbound.value.code == 'connection_unbound'
    assert unbound.value.details == {'owner': 'rsvp-dev', 'alias': 'unbound'}

    exported = select_occurrence('descendant', 'rsvp-dev::discuss.architecture', snapshot)
    assert skill_view(exported, 'full', Scope(project='descendant'), snapshot).text == 'BODY architecture'
    static = Resolver(r).resolve('pkg:code@1.0.0/process.yaml#/skills/architecture/views/catalog', None, scope, snapshot)
    assert assemble(static, scope, snapshot).text == 'architecture.inspect;'


def test_local_wrapper_owns_its_views_and_shared_but_keeps_effective_target(occurrences):
    r, _, _ = occurrences
    snapshot = Snapshot(r)
    scope = Scope(project='rsvp-dev')
    path = 'discuss.architecture.prototype'
    chosen = select_occurrence('rsvp-dev', path, snapshot)
    assert chosen.instance == 'lab'
    contract = skill_view(chosen, 'contract', scope, snapshot)
    assert contract.text == 'architecture\n\nPROJECT POLICY\n\nBODY prototype'
    assert [fragment['source']['id'] for fragment in contract.fragments] == ['code@1.0.0', 'rsvp-dev', 'research@1.0.0']
    assert skill_view(chosen, 'contract', scope, snapshot, pointer='/policy').text == 'PROJECT POLICY'
    assert skill_view(chosen, 'brief', scope, snapshot).text == 'PROJECT POLICY\n\nОбязательные входы — `hypothesis`'
    assert skill_view(chosen, 'describe', scope, snapshot).text.startswith('prototype\n\nPROJECT POLICY')
    assert skill_view(chosen, 'describe', scope, snapshot, named=True).text == 'NAMED DESCRIBE'
    assert skill_view(chosen, 'full', scope, snapshot).text == 'EXPERIMENT HANDOFF\n\nBODY prototype\n\nLAB POLICY'
    assert session_view('rsvp-dev', scope, snapshot, occurrence=chosen).text.endswith(
        'EXPERIMENT HANDOFF\n\nBODY prototype\n\nLAB POLICY')
    descendant = select_occurrence('rsvp-dev', f'{path}.measure', snapshot)
    assert skill_view(descendant, 'full', scope, snapshot).text == 'EXPERIMENT HANDOFF\n\nBODY measure'
    independent = select_occurrence('lab', 'prototype', snapshot)
    assert skill_view(independent, 'contract', Scope(project='lab'), snapshot).text == 'PACKAGE CONTRACT'
    with pytest.raises(FlowError) as unknown:
        skill_view(independent, 'describe', Scope(project='lab'), snapshot, named=True)
    assert unknown.value.code == 'unknown_view'


def _update(registry, location, config):
    write(location.parent, location.name, config)
    return register(registry, location, expected_config=registry.instance(config['id'])['config_digest'])


@pytest.mark.parametrize(('path', 'options', 'connections', 'code'), [
    ('discuss.missing', {'instructions': {'text': 'test'}}, {}, 'invalid_occurrence'),
    ('discuss.foreign', {'instructions': {'text': 'test'}}, {'experiments': 'lab'}, 'invalid_occurrence'),
    ('rsvp-dev::discuss', {'instructions': {'text': 'test'}}, {}, 'invalid_name'),
    ('discuss.*', {'instructions': {'text': 'test'}}, {}, 'invalid_name'),
    ('discuss.architecture.prototype', {'instructions': {'text': 'test'}}, {}, 'invalid_occurrence'),
    ('discuss.architecture', {'use': {'inspect': {'target': 'inspect'}}}, {}, 'invalid_occurrence'),
    ('discuss.architecture', {'use': {'new': {'target': 'discuss'}}}, {}, 'occurrence_cycle'),
    ('architecture', {'use': {'new': {'target': 'implement'}}}, {}, 'occurrence_cycle'),
    ('discuss.architecture', {'use': {'new': {'target': 'connection:x/prototype'}}}, {}, 'connection_unbound'),
    ('discuss.architecture', {'use': {'new': {'target': 'connection:x/prototype', 'optional': True}}},
     {'x': 'missing'}, 'connection_target_unknown'),
    ('discuss.architecture', {'use': {'new': {'target': 'connection:x/typo', 'optional': True}}},
     {'x': 'lab'}, 'unknown_skill'),
    ('discuss.architecture', {'use': {'new': {'target': 'connection:x>missing/prototype', 'optional': True}}},
     {'x': 'lab'}, 'connection_unbound'),
    ('discuss.architecture', {'use': {'new': {'target': 'inspect', 'optional': True}}}, {}, 'invalid_declaration'),
    ('discuss.architecture', {'use': {'new': {'target': 'inspect', 'views': {'contract': {'assembly': ['absent']}}}}},
     {}, 'invalid_assembly'),
    ('discuss.architecture', {'instructions': {'include': '#/occurrences/discuss.architecture/instructions'}},
     {}, 'assembly_cycle'),
    ('discuss.architecture', {}, {}, 'invalid_declaration'),
])
def test_registration_rejects_invalid_local_occurrences(occurrences, path, options, connections, code):
    registry, location, config = occurrences
    with pytest.raises(FlowError) as error:
        _update(registry, location, {**config, 'connections': connections, 'occurrences': {path: options}})
    assert error.value.code == code
    assert registry.instance('rsvp-dev')['config'] == config


def test_restore_validates_local_declaration_and_route_but_reads_live_rules(occurrences):
    r, location, config = occurrences
    parent = 'discuss.architecture'
    path = f'{parent}.prototype'
    original = select_occurrence('rsvp-dev', path, Snapshot(r)).selection('rsvp-dev')
    assert original['bindings'][-2] == {'kind': 'connection', 'owner': 'rsvp-dev', 'alias': 'experiments', 'target': 'lab'}
    assert original['bindings'][-1] == {
        'kind': 'use', 'owner': 'rsvp-dev', 'alias': 'prototype',
        'declaration': 'instance:rsvp-dev/binding.yaml#/occurrences/discuss.architecture/use/prototype',
        'target_owner': 'lab', 'target_package': 'research@1.0.0', 'target_definition': 'prototype',
    }
    edited = deepcopy(config)
    edited['occurrences'][parent]['use']['prototype']['shared'] = {'text': 'UPDATED HANDOFF'}
    _update(r, location, edited)
    snapshot = Snapshot(r)
    fresh = restore_occurrence(snapshot, original, 'lab')
    assert skill_view(fresh, 'full', Scope(project='rsvp-dev'), snapshot).text.startswith('UPDATED HANDOFF')
    _update(r, location, {**edited, 'connections': {'experiments': 'other'}})
    with pytest.raises(FlowError) as rerouted:
        restore_occurrence(Snapshot(r), original, 'lab')
    assert rerouted.value.code == 'selection_changed'
    del edited['occurrences'][parent]['use']['prototype']
    _update(r, location, edited)
    with pytest.raises(FlowError) as removed:
        restore_occurrence(Snapshot(r), original, 'lab')
    assert removed.value.code == 'selection_changed'
    assert removed.value.details['cause']['code'] == 'unknown_skill_occurrence'
