"""Session and skill reads deliver the selected project's instruction layers."""
from pathlib import Path

import pytest

from flowkit.runtime.cli import execute
from flowkit.runtime.yamlio import dump


@pytest.fixture
def project_tree(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    workspace = tmp_path / 'workspace'

    def run(*args, error=None, format='yaml'):
        answer = execute('flowkit', ('--workspace', str(workspace), *map(str, args)), format=format)
        if error is not None:
            assert answer.exit_code == 1, answer.envelope
            assert answer.envelope['error']['code'] == error, answer.envelope
            return answer.envelope['error']
        assert answer.exit_code == 0, answer.envelope
        return answer.stdout if format == 'markdown' else answer.envelope['result']

    def write(path, value):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(value if isinstance(value, str) else dump(value))
        return target

    run('init', workspace)
    package = write('package/extension.yaml', {
        'id': 'session-base-example', 'version': '1.0.0', 'dependencies': ['core@0.3.0'],
        'process': 'process.yaml',
        'context': {'views': {
            'shared': {'file': 'instance:/shared.md'},
            'custom-shared': {'file': 'instance:/shared.md'},
            'baseline': {
                'assembly': ['ancestors', 'style'],
                'ancestors': {'include': 'space:/ancestors'},
                'style': {'file': 'project:/style.md'},
            },
            'entry': {
                'assembly': ['guide', 'baseline', 'extra'],
                'guide': {'include': 'pkg:core@0.3.0/extension.yaml#/context/views/entry'},
                'baseline': {'include': 'context:project/baseline'},
                'extra': {'text': 'OPTIONAL ENTRY'},
            },
        }},
    })

    def skill(name, full, uses=None):
        write(f'package/{name}.md', f'---\nname: {name}\ndescription: An example\n---\n{name.upper()} BODY\n')
        definition = {'source': name + '.md', 'views': {
            'header': {'text': name},
            'brief': {'text': f'An example of {name}'},
            'full': full,
        }}
        if uses is not None:
            definition['use'] = uses
        return definition

    write('package/process.yaml', {'skills': {
        'caller': skill('caller', {'file': 'skill:/source#/body'}, {
            'check': {'target': 'connection:worker/check', 'shared': {
                'assembly': ['handoff', 'owner', 'style'],
                'handoff': {'file': 'project:/handoff.md'},
                'owner': {'file': 'instance:/policy.md'},
                'style': {'file': 'project:/style.md'},
            }},
            'sibling': {'target': 'connection:worker/check', 'shared': {'text': 'UNSELECTED SIBLING'}},
        }),
        'check': skill('check', {
            'assembly': ['handoff', 'private', 'task'],
            'handoff': {'file': 'project:/handoff.md'},
            'private': {'text': 'CHECK ONLY'},
            'task': {'file': 'skill:/source#/body'},
        }, {
            'prototype': {'target': 'connection:prototype/prototype', 'shared': {'file': 'instance:/policy.md'}},
        }),
        'prototype': skill('prototype', {
            'assembly': ['guide', 'ancestors', 'baseline', 'local-baseline', 'local', 'task'],
            'guide': {'include': 'pkg:core@0.3.0/extension.yaml#/context/views/entry/tool'},
            'ancestors': {'include': 'space:/ancestors'},
            'baseline': {'include': 'extension.yaml#/context/views/baseline'},
            'local-baseline': {'include': 'instance:/instance.yaml#/context/views/baseline'},
            'local': {'file': 'instance:/style.md'},
            'task': {'file': 'skill:/source#/body'},
        }),
    }})
    run('install', package.parent)

    def register(id, **configuration):
        write(f'{id}/shared.md', f'SHARED {id.upper()}\n')
        write(f'{id}/style.md', f'STYLE {id.upper()}\n')
        write(f'{id}/policy.md', f'POLICY {id.upper()}\n')
        write(f'{id}/handoff.md', f'HANDOFF {id.upper()}\n')
        manifest = write(f'{id}/instance.yaml', {
            'id': id, 'extension': 'session-base-example@1.0.0', **configuration,
        })
        run('register', manifest)
        return manifest

    register('root', space={'shared': 'custom-shared'})
    register('branch', parent='root', context={'views': {'shared': {'text': 'BRANCH OVERRIDE'}}})
    register('prototype', context={'views': {'baseline': {'text': 'PROTOTYPE BASELINE'}}})
    register('worker', connections={'prototype': 'prototype'})
    manifest = register('source', parent='branch', connections={'worker': 'worker'})
    return run, manifest.parent


def mandatory(result):
    assert result['project'] == 'source'
    assert result['route'] == ['root', 'branch', 'source']
    text = result['text']
    markers = ('Получите ID проекта', 'SHARED ROOT', 'BRANCH OVERRIDE', 'STYLE SOURCE')
    assert all(text.count(marker) == 1 for marker in markers), text
    assert [text.index(marker) for marker in markers] == sorted(text.index(marker) for marker in markers)
    assert 'SHARED BRANCH' not in text
    return text


def test_mandatory_base_and_executor_across_delegation(project_tree):
    run, _ = project_tree
    start = run('session', 'open', 'source')
    assert start['executor'] == 'source'
    assert 'OPTIONAL ENTRY' not in mandatory(start)
    assert 'core.note@0.3.0' not in start['text']

    worker = run('session', 'open', 'worker', '--parent', start['session'], '--skill', 'caller.check')
    assert worker['executor'] == 'worker'
    assert worker['selection']['owner'] == 'worker'
    worker_text = mandatory(worker)
    assert worker_text.count('HANDOFF SOURCE') == 1
    assert worker_text.index('STYLE SOURCE') < worker_text.index('POLICY SOURCE') < worker_text.index('CHECK BODY')
    assert 'CHECK ONLY' in worker_text and 'UNSELECTED SIBLING' not in worker_text

    prototype = run('session', 'open', 'prototype', '--parent', worker['session'],
                    '--skill', 'caller.check.prototype')
    assert prototype['executor'] == 'prototype'
    assert prototype['selection']['project'] == 'source'
    text = mandatory(prototype)
    assert 'STYLE PROTOTYPE' in text and 'PROTOTYPE BODY' in text
    assert 'STYLE WORKER' not in text
    assert text.count('HANDOFF SOURCE') == 1
    assert text.index('POLICY SOURCE') < text.index('POLICY WORKER') < text.index('PROTOTYPE BODY')
    assert 'CHECK ONLY' not in text and 'UNSELECTED SIBLING' not in text

    followup = run('session', 'open', 'source', '--parent', prototype['session'])
    assert followup['executor'] == 'prototype'
    assert followup['selection'] == prototype['selection']
    assert 'PROTOTYPE BODY' in mandatory(followup) and 'POLICY SOURCE' in followup['text']
    revision = next(item['config_digest'] for item in run('instances')['instances'] if item['id'] == 'prototype')
    run('instance', 'move', 'prototype', '--parent', 'source', '--expected-config', revision)
    followup = run('session', 'open', 'prototype', '--parent', prototype['session'])
    assert followup['executor'] == 'prototype'
    assert 'PROTOTYPE BODY' in mandatory(followup)

    expanded = run('session', 'open', 'source', '--parent', worker['session'],
                   '--context', '--skill', 'caller.check.prototype')
    assert 'OPTIONAL ENTRY' in mandatory(expanded)
    assert expanded['text'].index('core.note@0.3.0') < expanded['text'].index('SHARED ROOT')
    assert 'PROTOTYPE BODY' in expanded['text']
    assert run('session', 'open', 'worker', '--parent', start['session'],
               '--skill', 'caller.check.prototype', error='selection_owner_mismatch')['executor'] == 'prototype'
    readable = run('session', 'open', 'prototype', '--parent', worker['session'],
                   '--skill', 'caller.check.prototype', format='markdown')
    lines = ('Project route — `root → branch → source`', 'Executor — `prototype`',
             'Skill — `caller.check.prototype` · package `session-base-example@1.0.0` · owner `prototype`',
             'Получите ID проекта', 'PROTOTYPE BODY')
    positions = [readable.index(line) for line in lines]
    assert positions == sorted(positions)


def test_full_skill_reads_inherit_the_selected_use_chain(project_tree):
    run, _ = project_tree
    selection = 'caller.check.prototype'
    full = run('skill', 'instructions', 'source', selection)['text']
    markers = ('Получите ID проекта', 'SHARED ROOT', 'BRANCH OVERRIDE', 'STYLE SOURCE',
               'HANDOFF SOURCE', 'POLICY SOURCE', 'POLICY WORKER', 'PROTOTYPE BASELINE',
               'STYLE PROTOTYPE', 'PROTOTYPE BODY')
    positions = [full.index(marker) for marker in markers]
    assert positions == sorted(positions)
    assert full.count('HANDOFF SOURCE') == 1 and full.count('STYLE SOURCE') == 1
    assert 'CHECK ONLY' not in full and 'UNSELECTED SIBLING' not in full

    start = run('session', 'open', 'source')
    assert run('skill', 'instructions', 'source', selection, '--session', start['session'])['text'].count(
        'POLICY WORKER') == 1
    assert run('skill', 'instructions', 'source', selection, '--pointer', '/task')['text'] == 'PROTOTYPE BODY\n'
    assert run('skill', 'header', 'source', selection)['text'] == 'prototype'
    assert run('skill', 'brief', 'source', selection)['text'] == 'An example of prototype'
    assert run('skill', 'describe', 'source', selection)['text'] == 'prototype\n\nAn example of prototype'

    check = run('skill', 'instructions', 'source', 'caller.check')['text']
    assert check.count('HANDOFF SOURCE') == 1
    assert check.index('HANDOFF SOURCE') < check.index('POLICY SOURCE') < check.index('CHECK ONLY')
    assert 'POLICY WORKER' not in check and 'UNSELECTED SIBLING' not in check
    assert run('skill', 'instructions', 'source', 'caller.check', '--pointer', '/handoff')['text'] == 'HANDOFF SOURCE\n'

    sibling = run('skill', 'instructions', 'source', 'caller.sibling.prototype')['text']
    assert sibling.index('UNSELECTED SIBLING') < sibling.index('POLICY WORKER') < sibling.index('PROTOTYPE BODY')
    assert 'HANDOFF SOURCE' not in sibling and 'POLICY SOURCE' not in sibling


def test_unavailable_mandatory_rule_rejects_open(project_tree):
    run, project = project_tree
    Path(project / 'style.md').unlink()
    error = run('session', 'open', 'source', error='source_unavailable')
    assert 'style.md' in error['address']


def test_inherited_occurrence_cannot_silently_change_executor(project_tree):
    from flowkit.runtime.yamlio import load

    run, project = project_tree
    start = run('session', 'open', 'source', '--skill', 'caller.check')
    manifest = project / 'instance.yaml'
    config = load(manifest.read_text())
    config['connections']['worker'] = 'prototype'
    digest = next(row['config_digest'] for row in run('instances')['instances'] if row['id'] == 'source')
    manifest.write_text(dump(config))
    run('register', manifest, '--expected-config', digest)
    error = run('session', 'open', 'source', '--parent', start['session'], error='selection_changed')
    assert error['previous']['owner'] == 'worker' and error['observed']['owner'] == 'prototype'
    explicit = run('session', 'open', 'source', '--parent', start['session'], '--skill', 'caller.check')
    assert explicit['executor'] == 'prototype'
