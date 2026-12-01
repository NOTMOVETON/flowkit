from dataclasses import replace
from pathlib import PurePosixPath

import pytest

from flowkit.runtime.contracts import Occurrence, Owner, Resource
from flowkit.runtime.errors import FlowError
from flowkit.runtime.paths import local_path, read_file
from flowkit.runtime.yamlio import MAX_DEPTH, dump, load


def test_yaml_uses_json_scalars_and_preserves_quoted_keys():
    actual = load(b"""yes: on
no: 2026-03-19
flag: false
'1': 1e1
missing: null
leading: 012
'a': '~'
""")
    assert actual == {
        'yes': 'on', 'no': '2026-03-19', 'flag': False, '1': 10.0,
        'missing': None, 'leading': '012', 'a': '~',
    }
    assert type(actual['1']) is float
    assert load(dump(actual)) == actual
    roundtrip = load(dump({'1e2': '1e-2', 'null': '1', 'true': 'true', 'none': None}))
    assert roundtrip == {'1e2': '1e-2', 'null': '1', 'true': 'true', 'none': None}


@pytest.mark.parametrize('bad', [
    'a: 1\n"a": 2',
    'true: a',
    '1: text',
    'a: !!binary YQ==',
    'a: !!set {key: null}',
    'a: !!timestamp 2026-03-19',
    'a: !!python/object/apply:x []',
    'a: 1e999',
    'a: .inf',
    'a: .nan',
    'a: &a [*a]',
    'a: &a {}\nb: {<<: *a}',
    'a: 1\n---\nb: 2',
])
def test_yaml_rejects_ambiguous_or_non_json_input(bad):
    with pytest.raises(FlowError) as raised:
        load(bad, source='input.yaml')
    assert raised.value.code == 'invalid_yaml'
    assert raised.value.details['source'] == 'input.yaml'


def test_yaml_aliases_expand_independently_and_respect_depth():
    tree = load('a: &item {outer: value}\nb: *item')
    assert tree['a'] == tree['b']
    assert tree['a'] is not tree['b']
    with pytest.raises(FlowError, match='depth'):
        load('[' * (MAX_DEPTH + 1) + 'false' + ']' * (MAX_DEPTH + 1))


def test_owner_relative_reads_preserve_bytes_and_exclude_symlinks(tmp_path):
    root, outside = tmp_path / 'root', tmp_path / 'outside'
    root.mkdir()
    outside.mkdir()
    payload = b'first\r\nsecond\r\n'
    (root / 'contents.md').write_bytes(payload)
    (outside / 'escaped.md').write_bytes(b'elsewhere')
    (root / 'linked-file.md').symlink_to(outside / 'escaped.md')
    (root / 'linked-directory').symlink_to(outside, target_is_directory=True)
    assert read_file(root, 'contents.md') == payload
    assert local_path('./contents.md') == PurePosixPath('contents.md')
    for path in ('../outside/escaped.md', 'linked-file.md', 'linked-directory/escaped.md'):
        with pytest.raises(FlowError) as raised:
            read_file(root, path)
        assert raised.value.code == 'invalid_path'


def test_work_selection_is_json_data_with_exact_definition_keys():
    owner = Owner('package', 'pkg@1.2.3', 'skills.yaml')
    resource = Resource({}, owner, 'pkg:pkg@1.2.3/skills.yaml#/skills/apply',
                        '/origin/skills.yaml', '/snapshot/skills.yaml', 'digest', b'{}')
    own = Occurrence('apply', 'home', resource)
    assert own.selection('home') == {'project': 'home', 'occurrence': 'apply', 'owner': 'home',
                                     'package': 'pkg@1.2.3', 'definition': 'apply', 'bindings': []}
    binding = {'kind': 'use', 'alias': 'call', 'target_definition': 'apply'}
    use = replace(own, path='first.call', bindings=(binding,))
    assert use.selection('other')['definition'] == 'apply'
    assert use.selection('other')['bindings'] == [binding]
