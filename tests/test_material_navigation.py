"""Read published notes through the material find and impact CLI commands."""

from hashlib import sha256
from pathlib import Path

import pytest
import yaml

from flowkit.runtime import cli


def write_yaml(path, value):
    path.write_text(yaml.safe_dump(value, allow_unicode=True), encoding='utf-8')


@pytest.fixture
def cards_workspace(tmp_path):
    fixture_path = Path(__file__).parent / 'fixtures/spaces/cards.yaml'
    fixture = yaml.safe_load(fixture_path.read_bytes())

    def run(*args, error=None, format='yaml'):
        response = cli.execute('flowkit', ['--workspace', str(tmp_path), '--format', format, *map(str, args)])
        envelope = yaml.safe_load(response.stdout) if format == 'yaml' else response.envelope
        assert response.exit_code == (0 if error is None else 1), (response.stdout, response.stderr)
        assert envelope['ok'] is (error is None)
        if error is not None:
            assert envelope['error']['code'] == error, envelope
            return
        return response.stdout if format == 'markdown' else envelope['result']

    assert run('init', tmp_path)['core'] == 'core@0.4.0'
    # This fixture publishes core.note@0.3.0, whose provider is installed on demand.
    core = run('install', '--bundled', 'core@0.3.0')['id']
    spaces = fixture['spaces']
    wiki = tmp_path / 'wiki-extension'
    wiki.mkdir()
    write_yaml(wiki / 'extension.yaml', {
        'id': spaces['wiki']['extension'], 'version': '1.0.0', 'dependencies': [core],
        'knowledge': spaces['wiki']['knowledge'],
    })
    wiki_package = run('install', wiki)['id']

    card, draft = fixture['materials']['cards']
    book, = fixture['materials']['books']
    payroll, = fixture['materials']['payroll']
    entries = {'cards': [card, draft], 'books': [book], 'lab': [book], 'payroll': [payroll]}
    for instance in ('wiki', 'lab', 'cards', 'books', 'payroll'):
        project = tmp_path / instance
        project.mkdir()
        config = {'id': instance, 'extension': wiki_package if instance == 'wiki' else core}
        config.update({key: spaces[instance][key] for key in ('parent', 'connections') if key in spaces[instance]})
        if instance in entries:
            roles = {note.get('role', 'notes'): {
                'directory': str(Path(note['path']).parent), 'types': {note['note']['type']: {}},
            } for note in entries[instance]}
            config['resources'] = {'material_map': 'map.yaml', 'roles': roles}
            files = []
            if instance == 'cards':
                files.append({'path': 'README.md'})
                (project / 'README.md').write_text('# Ссылки без публикации\n', encoding='utf-8')
            write_yaml(project / 'map.yaml', {'format_version': 1, 'revision': 1, 'files': files})
        write_yaml(project / 'instance.yaml', config)
        registered = run('register', project)
        if instance == 'cards':
            cards_config = registered['config_digest']

    def publish(instance, note, *, body=None, prior=None, relations=()):
        type_name = note['note']['type']
        path = note['path']
        role = note.get('role', 'notes')
        revision = yaml.safe_load((tmp_path / instance / 'map.yaml').read_bytes())['revision']
        header = {'type': type_name, 'relations': list(relations)}
        if prior is not None:
            header.update(id=prior['id'], based_on=prior['version'])
        source = tmp_path / 'draft.md'
        source.write_text(f'---\n{yaml.safe_dump(header)}---\n\n{note["body"] if body is None else body}', encoding='utf-8')
        return run('place', instance, source, '--to', path, '--role', role, '--type', type_name,
                   '--map-revision', revision)

    old = publish('cards', card, body='# Карточка\n\nПравило первой редакции.\n')
    declaration, = draft['relations']
    relation = {**declaration, 'target': {**declaration['target'], 'id': old['id'], 'version': old['version']}}
    scenario = publish('cards', draft, relations=[relation])
    current = publish('cards', card, prior=old, body=card['body'] + '\n[Черновик](../examples/draft.md)\n')
    shared = publish('books', book, relations=[relation])
    publish('lab', book, relations=[relation])
    publish('payroll', payroll)
    return run, fixture['expected'], current, scenario, shared, relation, cards_config


def test_material_find_and_impact_local(cards_workspace):
    run, expected, card, scenario, _, relation, _ = cards_workspace
    local_find, local_impact = expected['local_find'], expected['local_impact']
    exact = run('graph', 'cards', f'{card["id"]}@{card["version"]}', '--direction', 'incoming')
    assert exact['edges'] == []

    result = run('material', 'find', 'cards', f'  {local_find["query"].upper()}  ')
    assert (result['instance'], result['map_revision']) == ('cards', card['map_revision'])
    assert result['changes'] == []
    matches = result['matches']
    assert [row['path'] for row in matches] == local_find['paths']
    for row, receipt, title in zip(matches, (card, scenario), ('Карточка', 'Черновик')):
        assert row['title'] == title
        assert {key: row[key] for key in ('id', 'version', 'type', 'role')} == {
            key: receipt[key] for key in ('id', 'version', 'type', 'role')
        }
    assert run('material', 'find', 'cards', card['id'])['matches'] == []  # Frontmatter is not searchable.
    assert [row['path'] for row in run('material', 'find', 'cards', 'DOCS/card.md')['matches']] == [card['path']]

    result = run('material', 'impact', 'cards', local_impact['path'])
    assert (result['instance'], result['map_revision']) == ('cards', card['map_revision'])
    assert result['material'] == matches[0]
    assert result['changes'] == result['outgoing'] == []  # The prose link is not a relation.
    edge, = result['incoming']
    assert edge['source']['path'] == local_impact['incoming_from']
    assert edge['relation'] == relation['relation'] and edge['target'] == relation['target']
    assert edge['target']['version'] == local_impact['target_version']
    assert (edge['current']['id'], edge['current']['version']) == (card['id'], local_impact['current_version'])
    assert not edge.get('unresolved', False)
    result = run('material', 'impact', 'cards', scenario['path'])
    assert result['incoming'] == []
    outgoing, = result['outgoing']
    assert outgoing['target'] == relation['target']

    for operation, argument, visible in (
        ('find', local_find['query'], local_find['paths']),
        ('impact', card['path'], [card['path'], scenario['path'], relation['relation']]),
    ):
        text = run('material', operation, 'cards', argument, format='markdown')
        assert all(value in text for value in visible)
        assert '```yaml' not in text
        assert '`cards` · `docs/card.md`' in text and '`cards/docs/card.md`' not in text


def test_material_navigation_reports_external_edit_without_writing(cards_workspace, tmp_path):
    run, expected, card, _, _, _, _ = cards_workspace
    edit = expected['external_edit']
    path = tmp_path / 'cards' / edit['path']
    edited = path.read_bytes() + f'\n{edit["append"]}\n'.encode()
    path.write_bytes(edited)

    def files():
        return {file: file.read_bytes() for directory in ('cards', 'archive')
                for file in (tmp_path / directory).rglob('*') if file.is_file()}

    before = files()
    result = run('material', 'find', 'cards', edit['query'])
    assert result['matches'] == edit['published_matches']
    change, = result['changes']
    assert (change['path'], change['id'], change['version']) == (card['path'], card['id'], card['version'])
    assert change['digest'] == sha256(edited).hexdigest()
    assert edit['append'] in change['diff']
    assert [row['path'] for row in run('material', 'find', 'cards', expected['local_find']['query'])['matches']] == (
        expected['local_find']['paths']
    )
    impact = run('material', 'impact', 'cards', card['path'])
    assert impact['changes'] == [change]
    assert len(impact['incoming']) == 1
    wiki_change, = run('material', 'find', 'cards', edit['query'], '--wiki')['changes']
    assert wiki_change['instance'] == 'cards'
    assert files() == before


def test_material_navigation_rejects_invalid_input(cards_workspace):
    run, _, _, _, _, _, _ = cards_workspace
    for path in ('missing.md', 'README.md'):
        run('material', 'impact', 'cards', path, error='material_missing')
    run('material', 'impact', 'cards', '../books/docs/card.md', error='invalid_path')
    run('material', 'find', 'cards', ' \t ', error='invalid_arguments')


def test_material_navigation_wiki_scope_and_session(cards_workspace):
    run, expected, card, scenario, book, relation, cards_config = cards_workspace
    key = run('session', 'open', 'cards')['session']
    session = ('--session', key)
    wiki = ('--wiki', *session)
    query = expected['local_find']['query']
    local = run('material', 'find', 'cards', query, *session)
    assert [row['id'] for row in local['matches']] == [card['id'], scenario['id']]
    shared = run('material', 'find', 'cards', query, *wiki)
    assert shared['root'] == expected['shared_search']['root']
    revisions = {'wiki': None, 'cards': card['map_revision'], 'books': book['map_revision']}
    assert shared['members'] == [{'instance': name, 'map_revision': revisions[name]}
                                 for name in sorted(expected['shared_search']['include'])]
    shared_hit = expected['shared_hit']
    assert [(row['instance'], row['path'], row['id'], row['version']) for row in shared['matches']] == [
        (shared_hit['instance'], shared_hit['path'], book['id'], shared_hit['version']),
        ('cards', card['path'], card['id'], card['version']),
        ('cards', scenario['path'], scenario['id'], scenario['version']),
    ]
    ref = f'{book["id"]}@{book["version"]}'
    run('read', 'cards', ref, *session, error='material_missing')
    run('graph', 'cards', ref, *session, error='material_missing')
    assert run('read', 'cards', ref, *wiki)['instance'] == expected['shared_read']['owner']
    outside = run('material', 'find', 'payroll', query)['matches'][0]
    run('read', 'cards', f'{outside["id"]}@{outside["version"]}', *wiki, error='material_missing')
    impact = run('material', 'impact', 'cards', card['path'], *wiki)
    assert impact['root'] == shared['root'] and impact['members'] == shared['members']
    assert impact['material']['instance'] == 'cards'
    assert impact['outgoing'] == impact['changes'] == []
    assert [(row['instance'], row['source']['path'], row['target']) for row in impact['incoming']] == [
        ('books', book['path'], relation['target']), ('cards', scenario['path'], relation['target']),
    ]
    local_edge, = run('material', 'impact', 'books', book['path'])['outgoing']
    assert local_edge['target'] == relation['target']
    assert local_edge['unresolved'] is True and local_edge.get('current') is None
    wiki_edge, = run('material', 'impact', 'books', book['path'], '--wiki')['outgoing']
    assert wiki_edge['instance'] == 'books' and wiki_edge['target'] == relation['target']
    assert not wiki_edge.get('unresolved', False)
    run('material', 'impact', 'books', book['path'], *session, error='session_scope')

    run('instance', 'move', 'cards', '--root', '--expected-config', cards_config)
    run('read', 'cards', ref, *wiki, error='wiki_unavailable')
    run('material', 'find', 'cards', query, '--wiki', error='wiki_unavailable')
    run('material', 'impact', 'cards', card['path'], '--wiki', error='wiki_unavailable')
    assert run('material', 'find', 'cards', query)['matches'] == local['matches']
