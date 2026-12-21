"""Project creation is a separate, create-only publication from a package snapshot."""
import pytest
import yaml

from flowkit.runtime.cli import execute


@pytest.fixture
def project(tmp_path):
    def run(*args, error=None):
        call = execute('flowkit', ('--workspace', str(tmp_path), *map(str, args)), format='yaml')
        if error:
            assert call.exit_code and call.envelope['error']['code'] == error, call.envelope
            return
        assert not call.exit_code, call.stderr
        return call.envelope['result']

    run('init', tmp_path)
    src = tmp_path / 'example'
    src.mkdir()
    spec = {'description': 'Basic project', 'config': ['rules.yaml', 'plan.yaml'],
            'files': {'guide.md': {'source': 'intro.md', 'description': 'Write the local policy.'}}}
    manifest = {'id': 'demo', 'version': '1.0.0', 'project_templates': {'basic': spec}}
    (src / 'extension.yaml').write_text(yaml.safe_dump(manifest))
    (src / 'intro.md').write_text('Open {{project}}')
    (src / 'rules.yaml').write_text('resources: {work_tree: work/tree.yaml}')
    (src / 'plan.yaml').write_text('resources: {roadmaps: {talk: {path: plan.yaml}}}')
    return run, src, tmp_path / 'target'


CREATE = ('project', 'create', 'demo@1.0.0', 'basic', 'sample')


def test_create_uses_installed_sources_and_does_not_register_or_overwrite(project):
    run, src, root = project
    run('install', src)
    (src / 'intro.md').unlink()
    root.mkdir()
    (root / 'other.md').write_text('keep')
    args = (*CREATE, root, '--request-id', 'first')
    receipt = run(*args)
    assert receipt['registered'] is False and run('instances')['instances'] == []
    assert (root / 'guide.md').read_text() == 'Open sample'
    assert (root / 'other.md').read_text() == 'keep'
    assert not (root / 'map.yaml').exists()
    assert run(*args) == receipt
    run(*CREATE, root, error='source_changed')
    run('register', root)
    run(*CREATE, root.parent / 'other', error='instance_conflict')


@pytest.mark.parametrize('bad,code', [('parent: other', 'invalid_declaration'),
                                     ('connections: {}', 'invalid_declaration'),
                                     ('resources: {work_tree: duplicate}', 'invalid_declaration'),
                                     ('resources: {material_map: work}', 'resource_overlap'),
                                     ('resources: {material_map: guide.md}', 'resource_overlap'),
                                     ('resources: {material_map: .git/config}', 'invalid_path'),
                                     ('resources: {material_map: ../map.yaml}', 'invalid_path')])
def test_invalid_template_rejected_on_install(project, bad, code):
    run, src, root = project
    (src / 'plan.yaml').write_text(bad)
    run('install', src, error=code)
    run(*CREATE, root, error='unknown_package')
    assert not root.exists()


def test_creation_conflict_rolls_back_all_files_and_rejects_symlinks(project):
    run, src, root = project
    run('install', src)
    root.mkdir()
    (root / 'plan.yaml').write_text('keep')
    run(*CREATE, root, error='source_changed')
    assert [p.name for p in root.iterdir()] == ['plan.yaml']
    assert (root / 'plan.yaml').read_text() == 'keep'
    (root / 'plan.yaml').unlink()
    (root / 'work').symlink_to(src, target_is_directory=True)
    run(*CREATE, root, error='invalid_path')
    run(*CREATE, root / 'work' / 'nested', error='invalid_path')
    assert not (src / 'tree.yaml').exists() and not (root / 'instance.yaml').exists()
