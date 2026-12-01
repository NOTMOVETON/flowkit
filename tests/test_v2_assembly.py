import shlex

import pytest

from flowkit.runtime.assembly import assemble, context_view, select_occurrence, skill_children, skill_view
from flowkit.runtime.contracts import Scope
from flowkit.runtime.errors import FlowError
from flowkit.runtime.resolver import Resolver
from flowkit.runtime.state import Snapshot

from test_v2_registry import install, local_registry, package, register, write


def skill(label, **extras):
    return {'source': f'docs/{label}.md',
            'views': {'header': {'file': 'skill:/source#/frontmatter/name'},
                      'brief': {'text': f'BRIEF {label}'},
                      'full': {'include': '#/shared/full'}}, **extras}


@pytest.fixture
def example_space(tmp_path, local_registry):
    registry = local_registry
    source, worker = tmp_path / 'source', tmp_path / 'worker'
    package(source, 'source@1.0.0', process='process.yaml')
    package(worker, 'worker@1.0.0', process='process.yaml')
    shared = {
        'full': {
            'assembly': ['base', 'task'],
            'base': {'assembly': ['project', 'local'],
                     'project': {'include': 'context:project/base'},
                     'local': {'file': 'instance:/policy.md'}},
            'task': {'assembly': ['label', 'contract', 'body'],
                     'label': {'include': 'skill:/header'}, 'contract': {'include': 'skill:/brief'},
                     'body': {'file': 'skill:/source#/body'}},
        },
    }
    source_skills = {
        'guide': skill('guide', use={'delegate': {'target': 'connection:review/check', 'optional': True,
                      'views': {'brief': {'assembly': ['parent', 'hook'], 'parent': {'include': 'parent:/header'},
                                         'hook': {'include': 'context:project/handoff'}}}}}),
        'other': skill('other'),
    }
    worker_skills = {
        'check': skill('check', use={'read': {'target': 'read', 'views': {
            'brief': {'assembly': ['caller', 'data'], 'caller': {'include': 'parent:/brief'},
                      'data': {'render': {'data': {'scope': '$skill.path', 'address': '$project.id'},
                                          'template': 'data.md'}}}}}}),
        'read': skill('read'),
    }
    for root, skills in ((source, source_skills), (worker, worker_skills)):
        write(root, 'process.yaml', {'skills': skills, 'shared': shared})
        write(root, 'data.md', b'{{scope}} for {{address}}')
        for label in skills:
            write(root, f'docs/{label}.md', f'---\nname: HEAD {label}\ndescription: Info {label}\n---\nBODY {label}\n'.encode())
        install(registry, root)
    root, project, owner = (tmp_path / name for name in ('root-project', 'project', 'reviewer'))
    entry = {
        'assembly': ['ancestry', 'candidate'],
        'ancestry': {'include': 'space:/ancestors'},
        'candidate': {'include': '#/context/views/base'},
    }
    write(root, 'instance.yaml', {
        'id': 'root', 'extension': 'source@1.0.0',
        'space': {'shared': 'shared', 'skills': {'guide-export': 'other'}},
        'context': {'views': {'entry': {'text': 'ROOT ENTRY'}, 'shared': {'text': 'ROOT SHARED'}}},
    })
    config = {'id': 'project', 'extension': 'source@1.0.0', 'parent': 'root', 'connections': {'review': 'owner'},
              'context': {'views': {'entry': entry, 'base': {'text': 'PROJECT STYLE'},
                                   'handoff': {'text': 'PROJECT HANDOFF'}}}}
    write(project, 'custom.yaml', config)
    write(project, 'policy.md', b'PROJECT LOCAL')
    write(owner, 'instance.yaml', {'id': 'owner', 'extension': 'worker@1.0.0', 'parent': 'root',
                                   'context': {'views': {'entry': entry, 'base': {'text': 'OWNER BASE'}}}})
    write(owner, 'policy.md', b'OWNER LOCAL')
    register(registry, root)
    register(registry, project / 'custom.yaml')
    register(registry, owner)
    return registry, project / 'custom.yaml', config


def test_foreign_partial_uses_effective_wrapper_and_direct_parent(example_space):
    registry, _, _ = example_space
    snapshot = Snapshot(registry)
    scope = Scope(project='project', session='test', workspace='/directory with spaces')
    chosen = select_occurrence('project', 'guide.delegate', snapshot)
    assert chosen.instance == 'owner'
    assert [binding['kind'] for binding in chosen.bindings] == ['connection', 'use']
    assert chosen.selection('project')['definition'] == 'check'
    with registry.store.transaction():
        full = skill_view(chosen, 'full', scope, snapshot)
        partial = skill_view(chosen, 'full', scope, snapshot, pointer='/task')
        contract = skill_view(chosen, 'full', scope, snapshot, pointer='/task/contract')
        child = select_occurrence('project', 'guide.delegate.read', snapshot)
        all_children = skill_children(chosen, scope, snapshot)
        nested = skill_view(child, 'brief', scope, snapshot)
        assert registry.store.captured(full.fragments[1]['source']['digest']) == b'OWNER LOCAL'
    assert full.text.startswith('PROJECT STYLE\n\nOWNER LOCAL\n\n')
    assert full.text.endswith(partial.text)
    assert partial.text == 'HEAD check\n\nHEAD guide\n\nPROJECT HANDOFF\n\nBODY check\n'
    assert contract.text == 'HEAD guide\n\nPROJECT HANDOFF'
    assert nested.text == 'HEAD guide\n\nPROJECT HANDOFF\n\nguide.delegate.read for project'
    assert all_children[0]['path'] == 'guide.delegate.read'
    assert shlex.split(all_children[0]['command']) == ['flowkit', '--workspace', '/directory with spaces',
        'skill', 'instructions', 'project', 'guide.delegate.read', '--session', 'test']
    assert all(fragment['text'] not in {'OWNER LOCAL', 'PROJECT STYLE'} for fragment in partial.fragments)
    for wrong in ('/task/missing', '/task/~3invalid'):
        with pytest.raises(FlowError) as invalid:
            skill_view(chosen, 'full', scope, snapshot, pointer=wrong)
        assert invalid.value.code == 'invalid_pointer'


def test_optional_unbound_and_invalid_connection_are_distinguished(example_space):
    registry, location, config = example_space
    scope = Scope(project='project')
    old = registry.instance('project')
    write(location.parent, location.name, {**config, 'connections': {}})
    current = register(registry, location, expected_config=old['config_digest'])
    snapshot = Snapshot(registry)
    root = select_occurrence('project', 'guide', snapshot)
    assert skill_children(root, scope, snapshot) == []
    with pytest.raises(FlowError) as unbound:
        select_occurrence('project', 'guide.delegate', snapshot)
    assert unbound.value.code == 'connection_unbound'
    write(location.parent, location.name, {**config, 'connections': {'review': 'never-registered'}})
    register(registry, location, expected_config=current['config_digest'])
    with pytest.raises(FlowError) as bad:
        skill_children(root, scope, Snapshot(registry))
    assert bad.value.code == 'connection_target_unknown'


def test_context_validates_full_ancestors_but_supports_narrow_named_views(example_space):
    registry, location, config = example_space
    assert context_view('project', None, Scope(), Snapshot(registry)).text == 'ROOT SHARED\n\nPROJECT STYLE'
    chosen = select_occurrence('project', 'root::guide-export', Snapshot(registry))
    assert chosen.selection('project')['definition'] == 'other'
    old = registry.instance('project')
    views = {**config['context']['views'], 'entry': {'text': 'Missing ancestors'}}
    write(location.parent, location.name, {**config, 'context': {'views': views}})
    register(registry, location, expected_config=old['config_digest'])
    with pytest.raises(FlowError) as bad:
        context_view('project', None, Scope(), Snapshot(registry))
    assert bad.value.code == 'invalid_ancestor_coverage'
    assert context_view('project', 'base', Scope(), Snapshot(registry)).text == 'PROJECT STYLE'
    resource = Resolver(registry).resolve('pkg:source@1.0.0/process.yaml#/skills/guide/views/header',
                                          None, Scope(), Snapshot(registry))
    assert assemble(resource, Scope(), Snapshot(registry)).text == 'HEAD guide'
