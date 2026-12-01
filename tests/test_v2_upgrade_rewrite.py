import pytest

from flowkit.runtime.errors import FlowError
from flowkit.runtime.upgrade_bindings import rewrite
from flowkit.runtime.yamlio import load


OLD = 'sample@1.0.0'
NEW = 'sample@1.1.0'


def test_fast_upgrade_selects_address_fields_without_rewriting_prose_or_comments():
    original = """id: project # Identity stays fixed.
extension: sample@1.0.0 # Current process.
dependencies:
  - 'sample@1.0.0' # Active extra binding.
  - 'elsewhere@1.0.0' # Independent dependency.
context:
  views:
    entry:
      assembly: [body, quote]
      body:
        render:
          template: 'pkg:sample@1.0.0/view.md'
          data:
            parts: ['pkg:sample@1.0.0/content.yaml#/data', label]
      quote: {text: 'pkg:sample@1.0.0/view.md'} # Literal prose.
resources:
  states:
    queue: {schema: 'pkg:sample@1.0.0/schema.yaml#/queue', path: queue.yaml, type: queue}
  roles:
    notes:
      types:
        sample.note@1.0.0: {template: 'pkg:sample@1.0.0/types/note.md'} # Historical pin.
native_skills:
  entries:
    track: {package: sample@1.0.0, skill: track}
""".replace('\n', '\r\n').encode()
    result, changes = rewrite(original, load(original), OLD, NEW, keep_old=False, source='instance.yaml')
    expected = original.replace(b'extension: sample@1.0.0', b'extension: sample@1.1.0')
    for start in (b"- '", b"template: 'pkg:", b"parts: ['pkg:", b"schema: 'pkg:", b"package: "):
        source = start + OLD.encode()
        expected = expected.replace(source, start + NEW.encode(), 1)
    assert result == expected
    assert {change['pointer'] for change in changes} == {
        '/extension', '/dependencies', '/context/views/entry/body/render/template',
        '/context/views/entry/body/render/data/parts/0', '/resources/states/queue/schema',
        '/native_skills/entries/track/package',
    }


def test_fast_upgrade_retains_old_provider_as_a_dependency_and_preserves_surrounding_text():
    original = b"id: project\nextension: sample@1.0.0\n# Scope for material providers\ndependencies: [elsewhere@1.0.0] # Pin set\n"
    result, _ = rewrite(original, load(original), OLD, NEW, keep_old=True, source='instance.yaml')
    assert load(result)['dependencies'] == ['elsewhere@1.0.0', OLD]
    assert b'# Scope for material providers\n' in result and result.endswith(b' # Pin set\n')


def test_fast_upgrade_adds_target_for_a_rebound_transitive_dependency():
    original = b"""id: project
extension: consumer@1.0.0  # Depends on the old version.
context:
  views:
    entry: {include: 'pkg:sample@1.0.0/extension.yaml#/context/views/entry'}
native_skills:
  entries:
    track: {package: sample@1.0.0, skill: track}
"""

    def closure(keys):
        return set(keys) | ({OLD} if 'consumer@1.0.0' in keys else set())

    result, changes = rewrite(original, load(original), OLD, NEW, keep_old=True, source='instance.yaml',
                              package_closure=closure)
    manifest = load(result)
    assert manifest['extension'] == 'consumer@1.0.0'
    assert manifest['dependencies'] == [NEW]
    assert closure([manifest['extension'], *manifest['dependencies']]) == {'consumer@1.0.0', OLD, NEW}
    assert manifest['context']['views']['entry']['include'].startswith(f'pkg:{NEW}/')
    assert manifest['native_skills']['entries']['track']['package'] == NEW
    assert result.splitlines()[1] == original.splitlines()[1]
    assert changes[-1] == {'pointer': '/dependencies', 'before': None, 'after': [NEW]}


def test_fast_upgrade_routes_shared_alias_or_commented_dependency_rebuild_to_candidate():
    aliased = b"id: project\nextension: &process sample@1.0.0\ncontext:\n  views:\n    label: {text: *process}\n"
    commented = b"id: project\nextension: sample@1.0.0\ndependencies:\n  - elsewhere@1.0.0 # keep\n  - other@1.0.0\n"
    for original in (aliased, commented):
        with pytest.raises(FlowError) as rejected:
            rewrite(original, load(original), OLD, NEW, keep_old=True, source='instance.yaml')
        assert rejected.value.code == 'upgrade_candidate_required'
