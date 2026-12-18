from pathlib import Path

import pytest

from flowkit.runtime.contracts import Owner, Scope
from flowkit.runtime.database import Database
from flowkit.runtime.errors import FlowError
from flowkit.runtime.registry import Registry
from flowkit.runtime.resolver import Resolver
from flowkit.runtime.schema import validate
from flowkit.runtime.state import Snapshot
from flowkit.runtime.yamlio import dump


@pytest.fixture
def local_registry(tmp_path):
    db = Database(tmp_path / 'workspace', create=True)
    Registry.initialize(db)
    yield Registry(db)
    db.close()


def write(root, relative, data):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else dump(data).encode())


def package(root, key, *, dependencies=(), **manifest):
    identifier, version = key.split('@')
    write(root, 'extension.yaml', {'id': identifier, 'version': version,
                                   'dependencies': list(dependencies), **manifest})


def install(registry, path):
    with registry.store.transaction():
        result = registry.install(path)
    with registry.store.transaction():
        registry.store.synchronize()
    return result


def register(registry, path, **kwargs):
    with registry.store.transaction():
        return registry.register(path, **kwargs)


def test_installed_bytes_stay_available_and_dependency_closure_is_exact(tmp_path, local_registry):
    r = local_registry
    base, middle, leaf = (tmp_path / name for name in ('base', 'middle', 'leaf'))
    package(base, 'base@1.2.3')
    contents = b'alpha\r\nbeta\r\n'
    write(base, 'source #1.md', contents)
    write(base, 'ignored.txt', b'\xf1')
    write(base, '.git/ignored.md', b'\xf1')
    installed = install(r, base)
    write(base, 'source #1.md', b'changed')
    with pytest.raises(FlowError) as changed:
        install(r, base)
    assert changed.value.code == 'immutable_package_conflict'
    package(middle, 'middle@1.0.0', dependencies=['base@1.2.3'])
    package(leaf, 'leaf@1.0.0', dependencies=['middle@1.0.0'])
    install(r, middle)
    install(r, leaf)
    src = Resolver(r).resolve('pkg:base@1.2.3/source%20%231.md', Owner('package', 'leaf@1.0.0', 'extension.yaml'),
                              Scope(), Snapshot(r))
    assert src.raw == contents
    assert Path(src.origin).name == 'source #1.md'
    assert Path(src.snapshot_path).read_bytes() == contents
    assert installed['digest'] == r.package('base@1.2.3')['digest']
    with pytest.raises(FlowError) as undeclared:
        Resolver(r).resolve('pkg:leaf@1.0.0/extension.yaml', Owner('package', 'base@1.2.3', 'extension.yaml'),
                            Scope(), Snapshot(r))
    assert undeclared.value.code == 'undeclared_dependency'


@pytest.mark.parametrize('paths', ['app/a.py', [False], ['src/a.py'], ['app/../a.py'], ['app//a.py'],
                                   ['app/.git/a.py'], ['app/a.py', 'app/a.py']])
def test_application_paths_are_unique_canonical_and_confined(tmp_path, local_registry, paths):
    root = tmp_path / 'reader'
    package(root, 'reader@1.0.0', application_files=paths)
    with pytest.raises(FlowError) as err:
        install(local_registry, root)
    assert err.value.code in {'invalid_path', 'invalid_declaration'}


def test_application_sources_are_declarative_and_checked_even_for_captured_install(tmp_path, local_registry):
    root = tmp_path / 'reader'
    package(root, 'reader@1.0.0', application_files=['app/a.py'])
    source = b'raise AssertionError("must not execute")\r\n'
    for data, code in [(None, 'source_unavailable'), (b'\xff', 'invalid_utf8')]:
        if data is not None:
            write(root, 'app/a.py', data)
        with pytest.raises(FlowError) as err:
            install(local_registry, root)
        assert err.value.code == code
    path = root / 'app/a.py'
    path.unlink()
    path.symlink_to(root / 'extension.yaml')
    with pytest.raises(FlowError) as err:
        install(local_registry, root)
    assert err.value.code == 'invalid_path'
    path.unlink()
    path.write_bytes(source)
    write(root, 'app/extra.py', b'\xff')
    key = install(local_registry, root)['id']
    files = local_registry.files(key)
    assert files == {'extension.yaml': (root / 'extension.yaml').read_bytes(), 'app/a.py': source}
    for invalid, code in [({'extension.yaml': files['extension.yaml']}, 'source_unavailable'),
                          ({**files, 'app/extra.py': source}, 'invalid_path')]:
        with pytest.raises(FlowError) as err:
            local_registry.install(root, files=invalid)
        assert err.value.code == code
    path.write_bytes(b'changed')
    with pytest.raises(FlowError) as err:
        install(local_registry, root)
    assert err.value.code == 'immutable_package_conflict'
    assert local_registry.package_file(key, 'app/a.py') == source


def test_registered_origin_digest_preserves_binding_and_checks_ancestry(tmp_path, local_registry):
    r = local_registry
    root = tmp_path / 'package'
    package(root, 'base@1.0.0')
    install(r, root)
    first, other, leaf = (tmp_path / label for label in ('first', 'other', 'leaf'))
    basic = {'extension': 'base@1.0.0', 'context': {'views': {'entry': {'text': 'own'}}}}
    write(first, 'instance.yaml', {'id': 'first', **basic})
    write(other, 'instance.yaml', {'id': 'other', **basic})
    initial = {'id': 'leaf', **basic, 'parent': 'first', 'connections': {'external': 'other'}}
    write(leaf, 'binding.yaml', initial)
    register(r, first)
    register(r, other)
    record = register(r, leaf / 'binding.yaml')
    assert r.route('leaf') == ['first', 'leaf']
    assert r.connected('leaf', 'external') == 'other'
    value = Resolver(r).resolve('context:project/entry', None, Scope(project='leaf'), Snapshot(r))
    assert value.value == {'text': 'own'} and value.owner.path == 'binding.yaml'
    write(leaf, 'binding.yaml', {**initial, 'parent': 'other'})
    with pytest.raises(FlowError) as denied:
        register(r, leaf / 'binding.yaml', expected_config=record['config_digest'])
    assert denied.value.code == 'explicit_move_required'
    write(leaf, 'binding.yaml', initial)
    with r.store.transaction():
        moved = r.move('leaf', parent='other', expected_config=record['config_digest'])
    with r.store.transaction():
        r.store.synchronize()
    assert moved['config']['connections'] == initial['connections']
    assert r.route('leaf') == ['other', 'leaf']
    old = r.instance('other')
    with pytest.raises(FlowError, match='cycle'):
        with r.store.transaction():
            r.move('other', parent='leaf', expected_config=old['config_digest'])


def test_ontology_provider_identity_and_offline_recursive_schema(tmp_path, local_registry):
    r = local_registry
    provider, other, bad = (tmp_path / label for label in ('provider', 'other', 'bad'))
    schema = {'type': 'object', 'properties': {'items': {'type': 'array', 'items': {'$ref': '#/schemas/nested'}}}}
    typ = {'description': 'Example type', 'format': 'markdown-frontmatter', 'instructions': {'text': 'Example'},
           'schema': {'$ref': '#/schemas/nested'}}
    relations = {'example.refers@2.0.0': {'description': 'Example edge', 'instructions': {'text': 'Example'},
                                         'source_types': ['example.note@2.0.0'], 'target_types': ['example.note@2.0.0']}}
    ontology = {'schemas': {'nested': schema}, 'types': {'example.note@2.0.0': typ}, 'relations': relations}
    for path in (provider, other, bad):
        package(path, f'{path.name}@2.0.0', ontology='ontology.yaml')
    write(provider, 'ontology.yaml', ontology)
    write(other, 'ontology.yaml', ontology)
    write(bad, 'ontology.yaml', {'schemas': {'bad': {'$ref': 'pkg:provider@2.0.0/ontology.yaml#/schemas/nested'}}})
    install(r, provider)
    owner = Owner('package', 'provider@2.0.0', 'ontology.yaml')
    assert r.definition('relation', 'example.refers@2.0.0', owner=owner).owner == owner
    snapshot = Snapshot(r)
    validate({'items': [{'items': [{}]}]}, '#/schemas/nested', owner, Scope(), snapshot)
    with pytest.raises(FlowError) as invalid:
        validate({'items': ['invalid nested value']}, '#/schemas/nested', owner, Scope(), snapshot)
    assert invalid.value.details['pointer'] == '/items/0'
    with pytest.raises(FlowError) as conflict:
        install(r, other)
    assert conflict.value.code == 'definition_conflict'
    with pytest.raises(FlowError) as undeclared:
        install(r, bad)
    assert undeclared.value.code == 'undeclared_dependency'


def test_nonproductive_schema_recursion_reports_the_bounded_failure(tmp_path, local_registry):
    root = tmp_path / 'recursive'
    package(root, 'recursive@1.0.0', ontology='ontology.yaml')
    write(root, 'ontology.yaml', {'schemas': {'loop': {'$ref': '#/schemas/loop'}}})
    install(local_registry, root)
    owner = Owner('package', 'recursive@1.0.0', 'ontology.yaml')
    with pytest.raises(FlowError) as invalid:
        validate({'value': False}, '#/schemas/loop', owner, Scope(), Snapshot(local_registry))
    assert invalid.value.code == 'schema_validation'
    assert invalid.value.details == {'schema': 'pkg:recursive@1.0.0/ontology.yaml#/schemas/loop',
                                     'reason': 'recursion_limit'}


def test_cached_package_yaml_uses_exact_candidate_bytes_and_returns_independent_values(tmp_path, local_registry):
    registry = local_registry
    root = tmp_path / 'candidate'
    package(root, 'sample@1.0.0')
    write(root, 'content.yaml', {'value': ['first']})
    resolver = Resolver(registry)
    address = 'pkg:sample@1.0.0/content.yaml'
    with pytest.raises(RuntimeError, match='rollback candidate'):
        with registry.store.transaction():
            registry.install(root)
            resolved = resolver.resolve(address, None, Scope(), Snapshot(registry))
            resolved.value['value'].append('caller edit')
            assert resolver.resolve(address, None, Scope(), Snapshot(registry)).value == {'value': ['first']}
            raise RuntimeError('rollback candidate')
    write(root, 'content.yaml', {'value': ['second']})
    install(registry, root)
    assert resolver.resolve(address, None, Scope(), Snapshot(registry)).value == {'value': ['second']}


def test_cached_schema_still_validates_fresh_state_bytes(tmp_path, local_registry):
    registry = local_registry
    root = tmp_path / 'schemas'
    project = tmp_path / 'project'
    package(root, 'sample@1.0.0')
    write(root, 'state-schema.yaml', {'type': 'object', 'properties': {'stage': {'type': 'string'}}})
    install(registry, root)
    write(project, 'instance.yaml', {'id': 'project', 'extension': 'sample@1.0.0', 'resources': {
        'states': {'review': {'type': 'review', 'path': 'state.yaml',
                              'schema': 'pkg:sample@1.0.0/state-schema.yaml'}},
    }})
    write(project, 'state.yaml', {'revision': 1, 'stage': 'ready'})
    register(registry, project)
    assert Snapshot(registry).document('project', 'states/review').value['stage'] == 'ready'
    write(project, 'state.yaml', {'revision': 2, 'stage': 42})
    with pytest.raises(FlowError) as rejected:
        Snapshot(registry).document('project', 'states/review')
    assert rejected.value.code == 'schema_validation'
    assert rejected.value.details['pointer'] == '/stage'
