from pathlib import Path

import yaml

from flowkit.runtime.cli import execute


CASE = yaml.safe_load((Path(__file__).parent / 'fixtures/spaces/releases.yaml').read_text())


def test_independent_releases(tmp_path):
    def run(*args, error=None):
        call = execute('flowkit', ('--workspace', str(tmp_path), *map(str, args)), format='yaml')
        if error:
            assert call.exit_code and call.envelope['error']['code'] == error, call.envelope
            return
        assert not call.exit_code, call.envelope
        return call.envelope['result']

    assert run('init', tmp_path)['packages'] == CASE['init']
    packages = tmp_path / '.flowkit/v2/packages'
    assert sorted(p.name for p in packages.iterdir()) == CASE['init']
    run('install', '--bundled', CASE['legacy'])
    assert sorted(p.name for p in packages.iterdir()) == [CASE['legacy'], *CASE['init']]
    key = CASE['schema']
    src = tmp_path / 'src'
    src.mkdir()
    for item in [*CASE['releases'], CASE['conflict']]:
        manifest = dict(id='dispatch', version=item['version'], ontology='types.yaml')
        (src / 'extension.yaml').write_text(yaml.safe_dump(manifest))
        note = dict(description='A ticket', format='markdown-frontmatter',
                    instructions={'text': item.get('text', 'Changed')}, schema={'$ref': '#/schemas/fields'})
        ontology = {'types': {key: note}, 'schemas': {'fields': {'type': 'string' if 'error' in item else 'object'}}}
        (src / 'types.yaml').write_text(yaml.safe_dump(ontology))
        run('install', src, error=item.get('error'))
    for i, item in enumerate(CASE['releases']):
        project = tmp_path / f'p{i}'
        project.mkdir()
        package = 'dispatch@' + item['version']
        manifest = dict(id=project.name, extension=package, resources={'material_map': 'map.yaml', 'roles': {
            'tickets': {'directory': 'tickets', 'types': {key: {}}}}})
        (project / 'instance.yaml').write_text(yaml.safe_dump(manifest))
        (project / 'map.yaml').write_text('format_version: 2\nrevision: 1\nfiles: []\n')
        run('register', project)
        assert item['text'] in str(run('instructions', 'pkg:' + package, f'types.yaml#/types/{key}/instructions'))
