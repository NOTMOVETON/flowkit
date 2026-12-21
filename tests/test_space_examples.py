"""Exercise the two documented entry paths using their shipped inputs."""
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest
import yaml

from flowkit.runtime.cli import execute


ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / 'flowkit/bundled/core-0.3.9/skills/create-extension/references/minimal-package.md'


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

    assert run('init', tmp_path)['core'] == 'core@0.3.9'
    return run


def test_reading_extension_from_bundled_walkthrough(fk, tmp_path):
    example = GUIDE.read_text(encoding='utf-8')
    package, options = example.split('## Optional:')
    for path, _, body in re.findall(r"^cat > (reading-notes/\S+) <<'(\w+)'\n(.*?)^\2$", package, re.M | re.S):
        dest = tmp_path / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(body, encoding='utf-8')
    assert fk('install', tmp_path / 'reading-notes')['id'] == 'reading-notes@1.0.0'
    briefs = []
    for name, rule in [('print', 'printed page number'), ('ebook', 'chapter and section title')]:
        project = f'reading-{name}'
        template = 'reading-with-notes' if name == 'print' else 'reading'
        root = tmp_path / name
        fk('project', 'create', 'reading-notes@1.0.0', template, project, root, '--language', 'русский')
        assert (root / 'map.yaml').exists() == (name == 'print')
        assert project in (root / 'locator.md').read_text()
        (root / 'locator.md').write_text(f'Cite the {rule}.\n', encoding='utf-8')
        with (root / 'instance.yaml').open('a', encoding='utf-8') as config:
            config.write(yaml.safe_dump({'settings': {'check-excerpt': {'input': rule}}}))
        fk('register', root)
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
    project = tmp_path / 'print'
    session = fk('session', 'open', 'reading-print')['session']
    path = 'notes/east-gate.md'
    fk('material', 'open', 'reading-print', path, '--session', session)
    (project / 'notes').mkdir()
    (project / path).write_text(options.split("<<'MARKDOWN'\n")[1].split('MARKDOWN\n')[0], encoding='utf-8')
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
    assert 'processes manual discuss' in manual and 'processes manual deliver' in manual
    assert 'deliver-slice' in fk('processes', 'manual', 'deliver')['description']['method']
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


def test_reading_app_is_independent_of_development(fk, tmp_path):
    example = ROOT / 'examples/rsvp'
    reading = yaml.safe_load((example / 'reading/instance.yaml').read_text())
    name = reading['id']
    folder = tmp_path / name
    shutil.copytree(example / name, folder)
    package = tmp_path / 'reader-source'
    shutil.copytree(example / 'extension', package)
    assert fk('install', package)['id'] == reading['extension']
    relative, = yaml.safe_load((package / 'extension.yaml').read_text())['application_files']
    source = (package / relative).read_bytes()
    (package / relative).write_bytes(b'raise RuntimeError("unapproved change")')
    fk('install', package, error='immutable_package_conflict')
    rendered = fk('instructions', f"pkg:{reading['extension']}", relative)['text']
    assert rendered.encode() == source
    script = tmp_path / 'read.py'
    script.write_bytes(source)
    assert fk('register', folder)['id'] == name
    assert not fk('processes', name)['processes']
    opened = fk('session', 'open', name, '--context')
    assert 'Open only the local book the reader selected.' in opened['text']
    assert 'read-book' in opened['text']
    assert 'Delivery boundary' not in opened['text']
    fk('skill', 'instructions', name, 'discuss', error='unknown_skill')
    rule = fk('skill', 'instructions', name, 'read-book', '--session', opened['session'])['text']
    assert 'The first word is at index 0' in rule

    book = folder / 'sample.txt'
    original = book.read_bytes()
    run = subprocess.run([sys.executable, str(script), str(book), '--start', '2', '--delay', '0'],
                         check=True, capture_output=True, encoding='utf-8')
    assert run.stdout.splitlines() == ['рекой.', 'Лодка', 'ждёт.']
    assert book.read_bytes() == original
