import pytest

from flowkit.catalog import compile_process
from flowkit.packages import read_package
from flowkit.storage_error import FlowError
from flowkit.yamlio import dump


def document():
    return {'skills': ['research'], 'research': {
        'instructions': 'SKILL.md', 'inputs': ['question'], 'outputs': [],
        'question': {'required': True, 'meaning': 'contract.md#вопрос', 'format': 'contract.md#format'}}}


FILES = {'SKILL.md': '---\nname: different-name\ndescription: Brief description\n---\nWorker body',
         'contract.md': '# Вопрос\nWhat to research.\n# Format\nPlain text.'}


def test_catalogue_compiles_contract_and_preserves_description():
    compiled = compile_process(document(), FILES.__getitem__)
    definition = compiled['definitions']['research']
    assert definition['description'] == 'Brief description'
    assert definition['instructions']['text'] == 'Worker body'
    assert definition['contract']['inputs']['question'] == {
        'required': True, 'meaning': 'What to research.', 'format': 'Plain text.'}


@pytest.mark.parametrize('path', ['../outside.md', '/outside.md', 'contract.md#missing'])
def test_rejects_unsafe_or_missing_resources(path):
    process = document()
    process['research']['instructions'] = path
    with pytest.raises(FlowError):
        compile_process(process, FILES.__getitem__)


def test_local_calls_must_exist():
    process = document()
    process['research'].update(skills=['child'], child={'use': 'missing'})
    with pytest.raises(FlowError, match='Unknown local skill'):
        compile_process(process, FILES.__getitem__)


def test_package_without_legacy_skill_exports(tmp_path):
    files = {**FILES, 'extension.yaml': dump({'format_version': 1, 'id': 'catalog', 'version': '1.0.0',
                                             'process': 'process.yaml'}),
             'process.yaml': dump(document())}
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    package = read_package(tmp_path)
    assert package['manifest']['process']['skills'] == ['research']
    assert package['manifest']['interface'] == {}
    from flowkit.engine import Engine
    engine = Engine(tmp_path.parent / (tmp_path.name + '-workspace'), create=True)
    try:
        engine.call('extension.install', {'path': str(tmp_path)})
        run = engine.call('run.start', {'extension': 'catalog@1.0.0', 'skill': 'research',
                                        'input': {'question': 'Why?'}})
        run = engine.store.get('run', run['id'])
        assert run['settings']['interface'] == {}
        assert 'result_material_types' not in dump(run['settings'])
    finally:
        engine.close()
