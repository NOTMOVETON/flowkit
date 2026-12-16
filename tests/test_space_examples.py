"""Exercise the two documented entry paths using their shipped inputs."""
from pathlib import Path
import re
import shutil

import pytest
import yaml

from flowkit.runtime.cli import execute


ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / 'flowkit/bundled/core-0.3.4/skills/create-extension/references/minimal-package.md'


@pytest.fixture
def fk(tmp_path):
    def run(*argv, text=False, error=None):
        call = execute('flowkit', ('--workspace', str(tmp_path), *map(str, argv)),
                       format='markdown' if text else 'yaml')
        if error:
            assert call.exit_code and call.envelope['error']['code'] == error, call.envelope
            return
        assert not call.exit_code, (call.stdout, call.stderr)
        return call.stdout if text else call.envelope['result']

    assert run('init', tmp_path)['core'] == 'core@0.3.4'
    return run


def test_reading_extension_from_bundled_walkthrough(fk, tmp_path):
    example = GUIDE.read_text(encoding='utf-8')
    package, options = example.split('## Optional:')
    for path, body in re.findall(r'^`([\w./-]+)`\n\n```\w+\n(.*?)```', package, re.M | re.S):
        dest = tmp_path / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(body, encoding='utf-8')
    assert fk('install', tmp_path / 'reading-notes')['id'] == 'reading-notes@1.0.0'
    briefs = []
    configs = {}
    for name, rule in [('print', 'printed page number'), ('ebook', 'chapter and section title')]:
        project = f'reading-{name}'
        configs[name] = fk('register', tmp_path / name)['config_digest']
        entry = fk('context', project, text=True)
        assert f'processes {project} check-excerpt' in entry
        assert rule in fk('processes', project, 'check-excerpt')['description']['input']
        assert rule in fk('context', project, '--view', 'locator', text=True)
        assert 'check-excerpt' in fk('skill', 'header', project, 'check-excerpt', text=True)
        briefs.append(fk('skill', 'brief', project, 'check-excerpt', text=True))
        instructions = fk('session', 'open', project, '--skill', 'check-excerpt', text=True)
        assert rule in instructions and 'name it and stop' in instructions
        assert ('Cite the printed page' in instructions) == (name == 'print')
    assert briefs[0] == briefs[1]
    resources, index = re.findall(r'```yaml\n(.*?)```', options, re.S)
    project = tmp_path / 'print'
    with (project / 'instance.yaml').open('a', encoding='utf-8') as config:
        config.write(resources)
    (project / 'map.yaml').write_text(index, encoding='utf-8')
    fk('register', project, '--expected-config', configs['print'])
    session = fk('session', 'open', 'reading-print')['session']
    path = 'notes/east-gate.md'
    fk('material', 'open', 'reading-print', path, '--session', session)
    (project / 'notes').mkdir()
    (project / path).write_text(options.split("<<'EOF'\n")[1].split('EOF\n')[0], encoding='utf-8')
    saved = fk('material', 'save', 'reading-print', path, '--session', session)
    assert (saved['version'], saved['map_revision']) == (1, 2)


def test_development_discussion_updates_only_the_agreed_materials(fk, tmp_path):
    demo = ROOT / 'examples/development'
    fk('install', demo / 'extension')
    for project, revision in [('cards', 3), ('manual', 1)]:
        shutil.copytree(demo / project, tmp_path / project)
        fk('register', tmp_path / project)
        fk('material', 'restore', project, '--archive', demo / 'seed', '--map-revision', revision)
    manual = fk('session', 'open', 'manual', '--context', text=True)
    assert 'processes manual discuss' in manual and 'processes manual deliver' not in manual
    fk('processes', 'manual', 'deliver', error='unknown_process')
    assert fk('processes', 'cards', 'deliver')['description']['review_required'] is True
    opened = fk('session', 'open', 'cards', '--context')
    session = ('--session', opened['session'])
    assert 'clarify-rule' in fk('processes', 'cards', 'discuss', *session, text=True)
    assert 'material open' in fk('skill', 'instructions', 'cards', 'update-docs', *session, text=True)
    assert len(fk('material', 'find', 'cards', 'ссылк', *session)['matches']) == 2
    rule, example = 'docs/card.md', 'examples/draft.md'
    impact = fk('material', 'impact', 'cards', rule, *session)
    edge, = impact['incoming']
    assert (edge['target']['version'], edge['current']['version']) == (1, 2)
    fk('material', 'open', 'cards', rule, *session)
    (tmp_path / 'cards' / rule).write_text('# Карточка\n\nСсылка обязательна только при публикации.\n', encoding='utf-8')
    saved = fk('material', 'save', 'cards', rule, *session)
    assert saved['referenced_by'] == [example] and saved['version'] == 3
    links = tmp_path / 'links.yaml'
    links.write_text((demo / 'README.md').read_text(encoding='utf-8').split('```yaml\n')[1].split('```')[0], encoding='utf-8')
    assert yaml.safe_load(links.read_text())['relations'][0]['target']['id'] == saved['id']
    fk('material', 'open', 'cards', example, *session)
    (tmp_path / 'cards' / example).write_text('# Пример\n\nБез ссылки черновик сохранён, публикация отклонена.\n', encoding='utf-8')
    fk('material', 'save', 'cards', example, '--metadata-file', links, *session)
    assert fk('material', 'impact', 'cards', rule, *session)['incoming'][0]['target']['version'] == 3
    for path in ('manual/docs/save-draft.md', 'manual/map.yaml', 'cards/work/tree.yaml'):
        assert (tmp_path / path).read_bytes() == (demo / path).read_bytes()
