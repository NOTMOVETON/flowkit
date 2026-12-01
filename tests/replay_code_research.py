"""Replay the code discussion and research scenarios with local 0.2.0 packages.

From the FlowKit checkout:
    uv run --offline --locked python tests/replay_code_research.py
"""

from argparse import ArgumentParser
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

import yaml


class Replay:
    def __init__(self, root):
        self.root = root
        self.session = None

    def write(self, name, contents):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding='utf-8')

    def data(self, name, value):
        self.write(name, yaml.safe_dump(value, allow_unicode=True, sort_keys=False))

    def run(self, output, *command):
        with (self.root / 'commands.log').open('a', encoding='utf-8') as log:
            log.write(f'{shlex.join(command)} > {output} 2> {output}.stderr\n')
        with (self.root / output).open('wb') as stdout, (self.root / f'{output}.stderr').open('wb') as stderr:
            result = subprocess.run(command, cwd=self.root, stdout=stdout, stderr=stderr, timeout=90)
        return result.returncode, (self.root / output).read_text(encoding='utf-8')

    def cli(self, output, *args, record=True):
        structured = output.endswith('.yaml')
        command = [sys.executable, '-m', 'flowkit']
        if structured:
            command.extend(('--format', 'yaml'))
        command.extend(map(str, args))
        if record and self.session:
            command.extend(('--session', self.session))
        status, stdout = self.run(output, *command)
        if status:
            raise SystemExit(f'FlowKit завершился с кодом {status}. См. {self.root / output} и файл .stderr.')
        return yaml.safe_load(stdout)['result'] if structured else stdout

    def sample(self, prefix):
        status, stdout = self.run(f'{prefix}-sample.txt', sys.executable, 'my-project/command.py', 'sample.json')
        error_status, _ = self.run(f'{prefix}-missing.txt', sys.executable, 'my-project/command.py', 'missing.json')
        stderr = (self.root / f'{prefix}-missing.txt.stderr').read_text(encoding='utf-8')
        if status or stdout != 'status\n' or error_status == 0 or "KeyError: 'command'" not in stderr:
            raise SystemExit(f'Неожиданное поведение JSON CLI. См. {self.root / "commands.log"}.')


def discussion(run, package):
    shutil.copytree(package / 'instance', run.root / 'my-project', ignore=shutil.ignore_patterns('.agents'))
    run.write('my-project/project/purpose.md', '# Проект my-project\n\nCLI читает идентификатор команды из файла JSON.\n')
    run.write('my-project/project/style.md', '# Соглашения проекта\n\nОбозначайте ответственность компонентов и результат CLI.\n')
    run.write('my-project/command.py', '''import json
from pathlib import Path
import sys

if __name__ == '__main__':
    print(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))['command'])
''')
    run.write('sample.json', '{"command": "status"}\n')
    run.write('missing.json', '{}\n')
    run.cli('init.md', 'init', '.')
    installed = run.cli('code-install.yaml', 'install', package)
    assert installed['id'] == 'code-process@0.2.0', installed
    registered = run.cli('code-register.yaml', 'register', 'my-project')
    run.session = run.cli('code-session.yaml', 'session', 'open', 'my-project', '--context')['session']
    run.cli('code-children.md', 'skill', 'children', 'my-project', 'discuss')
    run.cli('code-brief.md', 'skill', 'brief', 'my-project', 'discuss')
    run.data('assignment.yaml', {
        'question': 'Где проверять поле command при добавлении второго источника JSON?',
        'requester': 'Автор задачи',
        'scope': 'Граница между CLI, чтением файла и проверкой модели. Код не менять.',
        'basis': [],
    })
    created = run.cli('code-create.yaml', 'work', 'create', 'my-project', '--workflow', 'discussion-standalone',
                      '--skill', 'discuss', '--input-file', 'assignment.yaml', '--state', 'discussion',
                      '--revision', 1, '--id', 'json-validation')
    run.cli('code-work.yaml', 'work', 'show', 'my-project', 'json-validation')
    run.cli('code-full.md', 'work', 'instructions', 'my-project', 'json-validation')
    started = run.cli('code-begin.yaml', 'work', 'begin', 'my-project', 'json-validation',
                      '--revision', created['revision'])
    run.cli('code-architecture.md', 'skill', 'instructions', 'my-project', 'discuss.architecture', '--pointer', '/task')
    run.sample('code')
    run.data('proposal.yaml', {
        'decision': {
            'statement': 'Проверять обязательное строковое поле command после разбора JSON. CLI сообщает ошибку.',
            'participant': 'Автор задачи',
            'scope': 'Граница обработки command.',
            'open': ['Согласовать текст ошибки.'],
        },
        'knowledge': [],
    })
    run.cli('code-propose.yaml', 'work', 'advance', 'my-project', 'json-validation', 'propose',
            '--revision', started['revision'], '--result-file', 'proposal.yaml')
    work = run.cli('code-final.yaml', 'work', 'show', 'my-project', 'json-validation')
    assert work['status'] == 'proposed' and work['revision'] == 4, work
    run.cli('code-report.out', 'diagnostic', 'report', run.session, '--output', 'code-report.md', record=False)
    return registered['config_digest']


def connect_research(run, package, digest):
    installed = run.cli('research-install.yaml', 'install', package, record=False)
    assert installed['id'] == 'research@0.2.0', installed
    run.data('research-library/instance.yaml', {
        'id': 'research-library', 'extension': 'research@0.2.0',
        'resources': {
            'material_map': 'map.yaml',
            'roles': {'observations': {
                'directory': 'materials/observations',
                'types': {'research.observation@0.2.0': {'template': 'pkg:research@0.2.0/templates/observation.md'}},
            }},
            'state_index': 'work/index.yaml',
            'state_types': {
                kind: {'directory': f'work/generated/{kind}', 'workflows': [kind],
                       'schema': f'pkg:research@0.2.0/ontology/definitions.yaml#/schemas/{kind}_state'}
                for kind in ('inquiry', 'trial')
            },
        },
    })
    run.data('research-library/map.yaml', {'format_version': 1, 'revision': 1, 'files': []})
    run.cli('research-register.yaml', 'register', 'research-library', record=False)
    manifest_path = run.root / 'my-project/instance.yaml'
    original = manifest_path.read_text(encoding='utf-8')
    run.write('code-instance.initial.yaml', original)
    manifest = yaml.safe_load(original)
    manifest.setdefault('connections', {})['research'] = 'research-library'
    manifest.setdefault('dependencies', []).append('research@0.2.0')
    manifest['resources']['roles']['research_reports'] = {
        'directory': 'knowledge/reports', 'types': {'research.report@0.2.0': {}},
    }
    handoff = {
        'input': 'Используйте только command.py и два локальных JSON входа. Сравните результат при наличии и отсутствии command.',
        'output': 'Верните точную ссылку отчёта research.report@0.2.0 для роли research_reports.',
        'style': 'Сначала результат команд, затем ограничение модели.',
    }
    view = {'assembly': list(handoff)}
    for part, text in handoff.items():
        path = f'project/research-{part}.md'
        run.write(f'my-project/{path}', text + '\n')
        view[part] = {'file': path}
    manifest['context']['views']['research-handoff'] = view
    run.data('my-project/instance.yaml', manifest)
    run.cli('code-reregister.yaml', 'register', 'my-project', '--expected-config', digest, record=False)


def research(run):
    run.session = run.cli('research-session.yaml', 'session', 'open', 'my-project', '--context', record=False)['session']
    run.cli('research-children.md', 'skill', 'children', 'my-project', 'discuss')
    run.cli('research-brief.md', 'skill', 'brief', 'my-project', 'discuss.investigate')
    for kind, suffix in (('inquiry', ''), ('trial', '.prototype')):
        run.cli(f'{kind}-skill-full.md', 'skill', 'instructions', 'my-project', f'discuss.investigate{suffix}')
    common = {
        'question': 'Как ведёт себя CLI при наличии и отсутствии поля command?',
        'scope': 'Локальные command.py, sample.json и missing.json',
        'criterion': 'Сравнить stdout или тип исключения двух запусков',
        'sources': ['my-project/command.py', 'sample.json', 'missing.json'],
    }
    run.data('inquiry.yaml', {**common, 'destination': {
        'instance': 'my-project', 'role': 'research_reports', 'type': 'research.report@0.2.0',
    }})
    run.data('trial.yaml', {**common, 'inputs': {'first': 'sample.json', 'second': 'missing.json'}})
    revisions = {}
    for kind, suffix in (('inquiry', ''), ('trial', '.prototype')):
        work = f'json-{kind}'
        created = run.cli(f'{kind}-create.yaml', 'work', 'create', 'research-library',
                          '--workflow', kind, '--project', 'my-project', '--skill', f'discuss.investigate{suffix}',
                          '--new-state', kind, '--id', work, '--input-file', f'{kind}.yaml')
        run.cli(f'{kind}-show.yaml', 'work', 'show', 'research-library', work)
        run.cli(f'{kind}-full.md', 'work', 'instructions', 'research-library', work)
        started = run.cli(f'{kind}-begin.yaml', 'work', 'begin', 'research-library', work, '--revision', created['revision'])
        revisions[kind] = started['revision']
    run.sample('research')

    actual = "Первый запуск печатает status, второй завершается с KeyError для command."
    limits = ['Два локальных входа']
    options = run.cli('observation-context.yaml', 'placement', 'context', 'research-library',
                      '--role', 'observations', '--type', 'research.observation@0.2.0')
    run.write('observation.md', '---\nattributes: {origin: model}\nrelations: []\n---\n\n'
              "# Что выводит текущая JSON CLI?\n\n`sample.json` печатает `status`, а `missing.json` даёт `KeyError: 'command'`.\n")
    run.data('publish-observation.yaml', {
        'draft': str(run.root / 'observation.md'), 'to': 'materials/observations/json-cli.md',
        'role': 'observations', 'type': 'research.observation@0.2.0',
        'expected_map_revision': options['map_revision'], 'result_field': 'observation',
    })
    run.data('trial-result.yaml', {
        'actual': actual, 'limitations': limits,
        'method': 'python my-project/command.py sample.json и python my-project/command.py missing.json',
    })
    trial = run.cli('trial-finish.yaml', 'work', 'finish', 'research-library', 'json-trial',
                    '--revision', revisions['trial'], '--result-file', 'trial-result.yaml',
                    '--publish-file', 'publish-observation.yaml')
    assert trial['status'] == 'observed', trial
    observation = {'kind': 'note', **trial['result']['observation']}
    run.data('evidence.yaml', {'limitations': limits, 'observations': [observation]})
    inquiry = run.cli('inquiry-synthesize.yaml', 'work', 'advance', 'research-library', 'json-inquiry', 'synthesize',
                      '--revision', revisions['inquiry'], '--input-file', 'evidence.yaml')
    header = {'attributes': {'evidence_origin': 'model'}, 'relations': [
        {'relation': 'core.based_on@0.2.0', 'target': observation},
    ]}
    run.write('research-report.md', '---\n' + yaml.safe_dump(header, sort_keys=False) +
              '---\n\n# Что делает CLI при отсутствии поля command?\n\n' + actual + ' Проверены два локальных входа.\n')
    options = run.cli('report-context.yaml', 'placement', 'context', 'my-project',
                      '--role', 'research_reports', '--type', 'research.report@0.2.0')
    published = run.cli('report-place.yaml', 'place', 'my-project', 'research-report.md',
                        '--to', 'knowledge/reports/json-cli.md', '--role', 'research_reports',
                        '--type', 'research.report@0.2.0', '--map-revision', options['map_revision'])
    report = {'kind': 'note', 'id': published['id'], 'version': published['version']}
    run.data('report-result.yaml', {'answer': actual, 'limitations': limits, 'report': report})
    finished = run.cli('inquiry-finish.yaml', 'work', 'finish', 'research-library', 'json-inquiry',
                       '--revision', inquiry['revision'], '--result-file', 'report-result.yaml')
    assert finished['status'] == 'reported' and finished['result']['report'] == report, finished
    reference = f"{report['id']}@{report['version']}"
    run.cli('report-read.md', 'read', 'my-project', reference)
    graph = run.cli('report-graph.yaml', 'graph', 'my-project', reference, '--direction', 'outgoing')
    matching = {'source': report, 'target': observation, 'relation': 'core.based_on@0.2.0'}
    assert matching in graph['edges'], graph
    run.cli('research-report.out', 'diagnostic', 'report', run.session, '--output', 'research-report.trace.md',
            record=False)
    print(f"Наблюдение {observation['id']}@{observation['version']}. Отчёт {reference}.")


def main():
    siblings = Path(__file__).resolve().parents[2]
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--code-package', type=Path, default=siblings / 'flowkit-code/extension',
                        help='Каталог точного пакета code-process@0.2.0 с шаблоном instance')
    parser.add_argument('--research-package', type=Path, default=siblings / 'flowkit-wiki/extensions/research',
                        help='Каталог точного пакета research@0.2.0')
    args = parser.parse_args()
    code, research_package = args.code_package.resolve(), args.research_package.resolve()
    for package in (code, research_package):
        if not (package / 'extension.yaml').is_file():
            parser.error(f'Не найден extension.yaml в {package}')
    if not (code / 'instance/instance.yaml').is_file():
        parser.error(f'Не найден шаблон instance в {code}')
    root = Path(tempfile.mkdtemp(prefix='flowkit-code-research-'))
    print(f'Рабочий каталог и выходы {root}', flush=True)
    run = Replay(root)
    digest = discussion(run, code)
    connect_research(run, research_package, digest)
    research(run)
    print(f'Команды {root / "commands.log"}')
    print(f'Отчёты сессий {root / "code-report.md"} и {root / "research-report.trace.md"}')


if __name__ == '__main__':
    main()
