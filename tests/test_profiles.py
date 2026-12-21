from copy import deepcopy
from pathlib import Path

import pytest

from flowkit.runtime.database import Database, digest
from flowkit.runtime.errors import FlowError
from flowkit.runtime.profiles import effective_processes
from flowkit.runtime.registry import Registry
from flowkit.runtime.yamlio import dump, load


@pytest.fixture
def cards():
    return load((Path(__file__).parent / 'fixtures' / 'spaces' / 'cards.yaml').read_bytes())


@pytest.fixture
def registry(tmp_path):
    database = Database(tmp_path / 'workspace', create=True)
    Registry.initialize(database)
    try:
        yield Registry(database)
    finally:
        database.close()


def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump(value), encoding='utf-8')


def test_effective_processes_cards_and_manual_remain_independent(cards):
    development = cards['processes']['development']
    manifest = {'processes': development}
    spaces = deepcopy(cards['spaces'])
    original_manifest = deepcopy(manifest)

    active_cards = effective_processes(manifest, cards['spaces']['cards'])
    assert active_cards == {
        'discuss': development['discuss'],
        'deliver': {**development['deliver'], 'review_required': True},
    }
    assert effective_processes(manifest, cards['spaces']['manual']) == {
        'discuss': cards['spaces']['manual']['settings']['discuss']['replace'],
        'deliver': development['deliver'],
    }
    assert effective_processes(manifest, cards['spaces']['payroll']) == development
    assert effective_processes({'processes': cards['processes']['books']}, cards['spaces']['books']) == {}
    assert effective_processes({}, {}) == {}

    active_cards['discuss']['method'] = 'edited result'
    assert cards['spaces'] == spaces
    assert manifest == original_manifest


def test_effective_processes_add_and_replace_return_complete_independent_definitions(cards):
    discuss = cards['processes']['development']['discuss']
    manifest = {'processes': {'discuss': {**discuss, 'review_required': True}}}
    config = {'settings': {'discuss': {'replace': dict(discuss)}, 'plan': {'add': dict(discuss)}}}
    active = effective_processes(manifest, config)
    assert active == {'discuss': discuss, 'plan': discuss}
    active['plan']['stop'] = 'edited result'
    active['discuss']['when'] = 'edited result'
    assert config == {'settings': {'discuss': {'replace': discuss}, 'plan': {'add': discuss}}}
    assert manifest == {'processes': {'discuss': {**discuss, 'review_required': True}}}
    assert effective_processes({}, {'settings': {'plan': {'add': discuss}}}) == {'plan': discuss}
    patch = {'when': 'new condition', 'review_required': False}
    assert effective_processes(manifest, {'settings': {'discuss': patch}}) == {'discuss': {**discuss, **patch}}


@pytest.mark.parametrize(('profile', 'field'), [
    ({'processes': None}, 'processes'),
    ({'processes': {'': {}}}, 'processes'),
    ({'processes': {'--help': {}}}, 'processes'),
    ({'processes': {'ship': []}}, 'processes.ship'),
    ({'processes': {'ship': {}}}, 'processes.ship.when'),
    ({'processes': {'ship': {'review_required': 1}}}, 'processes.ship.review_required'),
    ({'processes': {'ship': {'extra': 'not supported'}}}, 'processes.ship.extra'),
    ({'knowledge': None}, 'knowledge'),
    ({'knowledge': 'local'}, 'knowledge'),
    ({'knowledge': ['descendants']}, 'knowledge'),
])
def test_install_rejects_invalid_package_profile_before_install(tmp_path, registry, profile, field):
    root = tmp_path / 'package'
    _write(root / 'extension.yaml', {'id': 'development', 'version': '1.0.0', **profile})
    with pytest.raises(FlowError) as error, registry.store.transaction():
        registry.install(root)
    assert error.value.details == {'owner': 'development@1.0.0', 'field': field}
    with pytest.raises(FlowError, match='not installed'):
        registry.package('development@1.0.0')


def test_install_rejects_duplicate_process_names(tmp_path, registry):
    root = tmp_path / 'package'
    manifest = root / 'extension.yaml'
    root.mkdir()
    manifest.write_text('id: development\nversion: 1.0.0\nprocesses:\n  ship: {}\n  ship: {}\n', encoding='utf-8')
    with pytest.raises(FlowError, match="Duplicate YAML key 'ship'") as error, registry.store.transaction():
        registry.install(root)
    assert error.value.details['pointer'] == '/processes/ship'


@pytest.mark.parametrize(('setting', 'field'), [
    (None, 'settings.deliver'),
    ({}, 'settings.deliver'),
    ({'enabled': True}, 'settings.deliver.enabled'),
    ({'enabled': 0}, 'settings.deliver.enabled'),
    ({'enabled': False, 'when': 'new'}, 'settings.deliver'),
    ({'replace': {}, 'add': {}}, 'settings.deliver'),
    ({'replace': {'when': 'new'}}, 'settings.deliver.replace.input'),
    ({'add': {}}, 'settings.deliver.add'),
    ({'method': '  '}, 'settings.deliver.method'),
    ({'result': None}, 'settings.deliver.result'),
    ({'review_required': 'false'}, 'settings.deliver.review_required'),
    ({'workflows': {}}, 'settings.deliver.workflows'),
])
def test_effective_processes_rejects_invalid_settings(cards, setting, field):
    manifest = {'processes': cards['processes']['development']}
    with pytest.raises(FlowError) as error:
        effective_processes(manifest, {'id': 'cards', 'settings': {'deliver': setting}})
    assert error.value.details == {'owner': 'cards', 'field': field}


@pytest.mark.parametrize(('settings', 'field'), [
    (None, 'settings'),
    ({'missing': {'when': 'new'}}, 'settings.missing'),
    ({'missing': {'enabled': False}}, 'settings.missing'),
    ({'missing': {'replace': {}}}, 'settings.missing'),
    ({'missing': {'add': {'when': 'new'}}}, 'settings.missing.add.input'),
])
def test_effective_processes_rejects_invalid_new_processes(settings, field):
    with pytest.raises(FlowError) as error:
        effective_processes({}, {'id': 'cards', 'settings': settings})
    assert error.value.details == {'owner': 'cards', 'field': field}


def test_registration_and_candidate_validation_preserve_registered_config(tmp_path, registry, cards):
    development = tmp_path / 'development'
    wiki = tmp_path / 'wiki'
    _write(development / 'extension.yaml', {'id': 'development', 'version': '1.0.0',
                                           'processes': cards['processes']['development']})
    _write(wiki / 'extension.yaml', {'id': 'wiki', 'version': '1.0.0', 'knowledge': 'descendants'})
    with registry.store.transaction():
        installed = registry.install(development)
        assert registry.install(wiki)['manifest']['knowledge'] == 'descendants'
    location = tmp_path / 'cards' / 'instance.yaml'
    config = {'id': 'cards', 'extension': installed['id'], 'settings': cards['spaces']['cards']['settings']}
    _write(location, config)
    with registry.store.transaction():
        registered = registry.register(location)
    assert effective_processes(installed['manifest'], registered['config'])['deliver']['review_required'] is True
    original = registry.instance_bytes('cards')

    _write(location, {**config, 'settings': {'wrong': {'enabled': False}}})
    with pytest.raises(FlowError) as registration_error, registry.store.transaction():
        registry.register(location, expected_config=registered['config_digest'])
    assert registration_error.value.details == {'owner': 'cards', 'field': 'settings.wrong'}

    raw = location.read_bytes()
    candidate = registry._instance_record('cards', str(location), raw, digest(raw))
    with pytest.raises(FlowError) as candidate_error, registry.store.transaction():
        registry._check_instance(candidate, raw)
    assert candidate_error.value.details == registration_error.value.details
    assert registry.instance_bytes('cards') == original
    assert registry.instance('cards') == registered
