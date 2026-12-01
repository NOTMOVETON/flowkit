from pathlib import Path
import shlex
import shutil

from flowkit.runtime.cli import execute
from flowkit.runtime.yamlio import dump, load


def call(workspace, command, *args):
    return execute(command, ['--workspace', str(workspace), *map(str, args)], format='yaml').envelope


def ok(workspace, command, *args):
    answer = call(workspace, command, *args)
    assert answer['ok'], answer
    return answer['result']


def failed(workspace, code, command, *args):
    answer = call(workspace, command, *args)
    assert not answer['ok'] and answer['error']['code'] == code, answer
    return answer['error']


def config(project, value):
    project.mkdir(parents=True, exist_ok=True)
    file = project / 'instance.yaml'
    file.write_text(dump(value))
    return file


def core_instance(project, key, **options):
    return config(project, {'id': key, 'extension': 'core@0.2.0', **options})


def standalone(skill='flowkit'):
    return {'package': 'core@0.2.0', 'skill': skill}


def wrapper(project, name='guide', directory='.agents/skills'):
    return project / directory / name / 'SKILL.md'


def wrapper_instructions(path):
    body = path.read_text().split('---\n', 2)[2]
    command = body.split('```bash\n', 1)[1].splitlines()[0]
    executable, flag, workspace, *args = shlex.split(command)
    assert executable == 'flowkit' and flag == '--workspace'
    if args[0] == 'skill':
        return ok(workspace, 'skill instructions', *args[2:])['text']
    return ok(workspace, args[0], *args[1:])['text']


def test_opt_in_and_disabling_do_not_change_catalog(tmp_path):
    workspace = tmp_path / 'workspace with spaces'
    ok(workspace, 'init', workspace)
    project = tmp_path / 'project'
    file = core_instance(project, 'project')
    registered = ok(workspace, 'register', file)
    assert 'native_skills' not in registered and not (project / '.agents').exists()
    assert ok(workspace, 'native-skills preview', 'project')['entries'] == []
    file = core_instance(project, 'project', native_skills={'entries': {'guide': standalone()}})
    create = ok(workspace, 'register', file, '--expected-config', registered['config_digest'])
    assert create['native_skills']['entries'][0]['action'] == 'create'
    native = wrapper(project)
    native_raw = native.read_bytes()
    header = load(native_raw.split(b'---\n', 2)[1])
    assert header['name'] == 'guide' and 'project instructions' in header['description']
    assert b'Delivers' not in native_raw
    assert 'FlowKit delivers a project' in wrapper_instructions(native)
    result = ok(workspace, 'register', file)
    assert [entry['action'] for entry in result['native_skills']['entries']] == ['keep']
    assert native.read_bytes() == native_raw

    sibling = native.with_name('notes.md')
    sibling.write_text('local supporting file')
    file = core_instance(project, 'project', native_skills={'entries': {'guide': {'enabled': False}}})
    removal = ok(workspace, 'register', file, '--expected-config', create['config_digest'])
    assert [entry['action'] for entry in removal['native_skills']['entries']] == ['remove']
    assert not native.exists() and sibling.read_text() == 'local supporting file'
    assert 'FlowKit delivers' in ok(workspace, 'skill instructions', 'project', 'flowkit')['text']


def test_wiki_recursion_cas_local_override_and_atomic_conflicts(tmp_path):
    workspace = tmp_path / 'workspace'
    ok(workspace, 'init', workspace)
    wiki, branch, left, right = (tmp_path / name for name in ('wiki', 'branch', 'left', 'right'))
    root = ok(workspace, 'register', core_instance(wiki, 'wiki'))
    ok(workspace, 'register', core_instance(branch, 'branch', parent='wiki', space={
        'native_skills': {'entries': {'secondary': standalone('create-extension')}}}))
    ok(workspace, 'register', core_instance(left, 'left', parent='branch', native_skills={
        'entries': {'secondary': {'enabled': False}}}))
    ok(workspace, 'register', core_instance(right, 'right', parent='branch', native_skills={
        'directory': '.other/skills'}))
    assert not wrapper(left).exists() and not wrapper(right, directory='.other/skills').exists()
    declared = core_instance(wiki, 'wiki', space={'native_skills': {'entries': {'guide': standalone()}}})
    ok(workspace, 'register', declared, '--expected-config', root['config_digest'])
    assert not wrapper(wiki).exists() and not wrapper(branch).exists()
    planned = ok(workspace, 'native-skills preview', 'wiki', '--recursive')
    assert planned['instances'] == ['branch', 'left', 'right', 'wiki']
    assert [(entry['instance'], entry['name']) for entry in planned['entries']] == [
        ('branch', 'guide'), ('left', 'guide'), ('right', 'guide'), ('right', 'secondary')]
    assert not wrapper(left).exists()
    failed(workspace, 'stale_native_skill_plan', 'native-skills sync', 'wiki',
           '--expected-plan', planned['plan_digest'])

    foreign = wrapper(left)
    foreign.parent.mkdir(parents=True)
    foreign.write_text('user file holding the local name')
    failed(workspace, 'stale_native_skill_plan', 'native-skills sync', 'wiki', '--recursive',
           '--expected-plan', planned['plan_digest'])
    conflicts = ok(workspace, 'native-skills preview', 'wiki', '--recursive')
    assert conflicts['applicable'] is False
    denied = failed(workspace, 'native_skill_conflict', 'native-skills sync', 'wiki', '--recursive',
                    '--expected-plan', conflicts['plan_digest'])
    assert denied['paths'] == [str(foreign)]
    assert not wrapper(branch).exists() and foreign.read_text() == 'user file holding the local name'
    foreign.unlink()

    ok(workspace, 'native-skills sync', 'wiki', '--recursive', '--expected-plan', planned['plan_digest'])
    assert wrapper(branch).is_file() and wrapper(left).is_file()
    assert wrapper(right, 'secondary', '.other/skills').is_file()
    assert not wrapper(left, 'secondary').exists()
    assert 'Create a FlowKit extension' in wrapper_instructions(wrapper(right, 'secondary', '.other/skills'))
    unchanged = ok(workspace, 'native-skills preview', 'wiki', '--recursive')
    wrapper(branch).write_text('edited flowkit entry')
    failed(workspace, 'stale_native_skill_plan', 'native-skills sync', 'wiki', '--recursive',
           '--expected-plan', unchanged['plan_digest'])
    assert wrapper(branch).read_text() == 'edited flowkit entry'


def test_foreign_occurrence_retains_the_effective_contract(tmp_path):
    workspace = tmp_path / 'workspace'
    ok(workspace, 'init', workspace)
    fixture = Path(__file__).parent / 'fixtures' / 'v2'
    examples = tmp_path / 'fixture'
    shutil.copytree(fixture, examples)
    for package in ('mock-beta', 'mock-alpha'):
        ok(workspace, 'install', examples / package)
    for instance in ('mock-root', 'mock-branch', 'beta-local'):
        ok(workspace, 'register', examples / 'instances' / instance)
    alpha = examples / 'instances' / 'alpha'
    file = alpha / 'instance.yaml'
    contents = load(file.read_bytes())
    contents['native_skills'] = {'entries': {'review': {'skill': 'create-marker.marker.inspect.check'}}}
    config(alpha, contents)
    ok(workspace, 'register', file)
    native = wrapper(alpha, 'review')
    assert 'ALPHA-HANDOFF' not in native.read_text()
    delivered = wrapper_instructions(native)
    for marker in ('ALPHA-HANDOFF', 'ALPHA-STYLE', 'BETA-LOCAL-STYLE', 'ROOT-SHARED'):
        assert marker in delivered
    assert 'BETA-MIRROR-STYLE' not in delivered


def test_registration_rejects_nonempty_foreign_skill_folder_atomically(tmp_path):
    workspace = tmp_path / 'workspace'
    ok(workspace, 'init', workspace)
    project = tmp_path / 'local'
    file = core_instance(project, 'local', native_skills={'entries': {'guide': standalone()}})
    occupied = wrapper(project).with_name('user-data.md')
    occupied.parent.mkdir(parents=True)
    occupied.write_bytes(b'owner\r\n')
    failed(workspace, 'native_skill_conflict', 'register', file)
    assert ok(workspace, 'instances')['instances'] == []
    assert occupied.read_bytes() == b'owner\r\n'
    assert not wrapper(project).exists()


def test_native_plan_protects_historical_material_even_without_live_archive_file(tmp_path):
    workspace = tmp_path / 'workspace'
    ok(workspace, 'init', workspace)
    (workspace / 'map.yaml').write_text('format_version: 1\nrevision: 1\nfiles: []\n')
    document = tmp_path / 'note.md'
    document.write_text('---\ntype: core.note@0.2.0\n---\n# Original work\n')
    options = {'resources': {'material_map': 'map.yaml', 'roles': {
        'notes': {'directory': 'docs', 'types': {'core.note@0.2.0': {}}}}}}
    created = ok(workspace, 'register', core_instance(workspace, 'workspace', **options))
    published = ok(workspace, 'place', 'workspace', document, '--to', 'docs/SKILL.md',
                   '--role', 'notes', '--type', 'core.note@0.2.0', '--map-revision', '1')
    ref = f"{published['id']}@1"
    original = ok(workspace, 'read', 'workspace', ref)
    archive = Path(original['archive'])
    archive.unlink()
    native = {'directory': f"archive/{published['id']}", 'entries': {'v1': standalone()}}
    update = core_instance(workspace, 'workspace', **options, native_skills=native)
    failed(workspace, 'native_skill_conflict', 'register', update, '--expected-config', created['config_digest'])
    assert not archive.exists()
    assert ok(workspace, 'read', 'workspace', ref)['markdown'] == original['markdown']
