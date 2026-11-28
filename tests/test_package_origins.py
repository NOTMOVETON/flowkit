"""Verified provenance changes locators without changing immutable packages."""
from pathlib import Path
import shutil

from flowkit import packages
from flowkit.engine import Engine
from flowkit.instruction_report import source_location, render
from flowkit.yamlio import dump


def test_reinstall_records_original_and_missing_source_falls_back(tmp_path):
    source = tmp_path / 'extension'
    shutil.copytree(Path(__file__).parents[1] / 'examples/research/extension', source)
    engine = Engine(tmp_path, create=True)
    try:
        result = engine.call('extension.install', {'path': str(source)})
        package_id = result['package']
        before = engine.store.get('package', package_id)
        engine.store.db.execute("DELETE FROM records WHERE kind='package_origin' AND id=?", (package_id,))
        assert engine.call('extension.install', {'path': str(source)})['installed'] is False
        assert engine.store.get('package', package_id) == before
        resource = 'skills/flowkit-research/SKILL.md'
        original, kind = packages.source_file(engine.store, package_id, resource)
        assert original == source / resource
        assert kind == 'original source'
        captured = before['files'][resource]
        assert source_location(tmp_path, package_id + '/' + resource, None, captured) == (original, kind)
        call = {'id': 'report-call', 'parent': None, 'operation': 'skill.context', 'command': 'flowkit context research --skill flowkit-research', 'actor': None, 'args': '{}', 'files': None,
                'response': dump({'ok': True, 'result': {'instructions': [{'source': package_id + '/' + resource, 'text': captured}]}})}
        report = render(tmp_path / 'report.md', tmp_path, [call])
        assert '[Open original source](extension/' in report
        assert '\n'.join('  ' + line for line in captured.rstrip('\n').split('\n')) in report
        original.write_text('Changed after installation')
        fallback, kind = source_location(tmp_path, package_id + '/' + resource, None, captured)
        assert '.flowkit/packages/' in str(fallback)
        assert kind.startswith('installed snapshot')
        fallback_report = render(tmp_path / 'report.md', tmp_path, [call])
        assert '[Open installed snapshot (original unavailable or changed)]' in fallback_report
        assert '\n'.join('  ' + line for line in captured.rstrip('\n').split('\n')) in fallback_report
        assert captured == engine.store.get('package', package_id)['files'][resource]
        shutil.rmtree(source)
        assert packages.source_file(engine.store, package_id, resource)[1].startswith('installed snapshot')
    finally:
        engine.close()


def test_bundled_current_and_archived_origins_are_exact(tmp_path):
    engine = Engine(tmp_path, create=True)
    try:
        resource = 'skills/flowkit/SKILL.md'
        bundled = Path(packages.__file__).with_name('bundled')
        for package, directory in [(packages.bundled_core()['id'], 'core'), ('core@0.1.4', 'core-0.1.4')]:
            path, kind = packages.source_file(engine.store, package, resource)
            assert path == bundled / directory / resource
            assert kind == 'original source'
    finally:
        engine.close()


def test_local_absolute_source_preserves_literal_hash_and_spaces(tmp_path):
    original = tmp_path / 'rules # quoted.md'
    original.write_text('Captured local instructions.')
    assert source_location(tmp_path, str(original), None, original.read_text()) == (original, 'original source')


def test_missing_local_source_keeps_capture_without_a_false_original_link(tmp_path):
    missing = tmp_path / 'removed.md'
    assert source_location(tmp_path, str(missing), None, 'Historical instructions.') == (None, 'source unavailable')
