import pytest

from flowkit.runtime import roadmaps, work_tree
from flowkit.runtime.contracts import Scope
from flowkit.runtime.errors import FlowError
from flowkit.runtime.state import Snapshot
from flowkit.runtime.work import create_work as create_legacy_work, mutate_work
from flowkit.runtime.yamlio import dump, load

from test_v2_ownership import alpha as alpha
from test_v2_registry import local_registry as local_registry, write
from test_work_tree_runtime import _enable_tree


@pytest.fixture
def compact(alpha):
    registry, project = alpha
    _enable_tree(registry, project)
    write(project, 'work/tree.yaml', {'format': 2, 'works': {}})
    return registry, project


def _create(snapshot, id, parent=None):
    return work_tree.create_work(snapshot, 'alpha', work_id=id, parent=parent, input={
        'title': f'Work {id}', 'current_state': 'Ready.', 'description': 'Full work details.',
    })


def _status(snapshot, id, revision, status, **changes):
    return work_tree.change_work_status(snapshot, 'alpha', id, revision=revision, status=status, **changes)


def test_work_history_reads_snapshot_chain_without_expanding_format_2(compact):
    registry, project = compact
    path = project / 'work/tree.yaml'
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        _create(snapshot, 'root')
        _create(snapshot, 'other')
    before = load(path.read_bytes())
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        _status(snapshot, 'root', 1, 'in_progress', note='Inspecting.')
        work_tree.update_work(snapshot, 'alpha', 'root', revision=2, input={'current_state': 'Checked.'})
    raw = path.read_bytes()
    after = load(raw)
    assert after['format'] == 2
    assert after['works']['other'] == before['works']['other']
    current = after['works']['root']
    assert current['revision'] == 3 and current['current_state'] == 'Checked.'
    predecessor = load(registry.store.captured(current['previous']))
    assert predecessor['revision'] == 2 and predecessor['note'] == 'Inspecting.'
    assert load(registry.store.captured(predecessor['previous'])) == before['works']['root']
    history = work_tree.work_history(Snapshot(registry), 'alpha', 'root')['revisions']
    assert history == [before['works']['root'], predecessor, current]
    assert path.read_bytes() == raw

    registry.store.db.execute('DELETE FROM snapshots WHERE digest=?', (predecessor['previous'],))
    assert work_tree.show_work(Snapshot(registry), 'alpha', 'root')['revision'] == 3
    with pytest.raises(FlowError) as missing:
        work_tree.work_history(Snapshot(registry), 'alpha', 'root')
    assert missing.value.code == 'snapshot_missing'


def test_work_history_rejects_snapshot_for_another_work(compact):
    registry, project = compact
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        _create(snapshot, 'root')
        _create(snapshot, 'other')
        _status(snapshot, 'root', 1, 'in_progress')
    path = project / 'work/tree.yaml'
    value = load(path.read_bytes())
    with registry.store.transaction():
        wrong = registry.store.snapshot(dump(value['works']['other']).encode())
    value['works']['root']['previous'] = wrong
    write(project, 'work/tree.yaml', value)
    with pytest.raises(FlowError) as wrong_chain:
        work_tree.work_history(Snapshot(registry), 'alpha', 'root')
    assert wrong_chain.value.code == 'invalid_work_tree'


def test_work_revision_and_snapshot_share_the_write_transaction(compact):
    registry, project = compact
    with registry.store.transaction():
        _create(Snapshot(registry), 'root')
    path = project / 'work/tree.yaml'
    before = path.read_bytes()
    with pytest.raises(RuntimeError, match='rollback'), registry.store.transaction():
        snapshot = Snapshot(registry)
        current = _status(snapshot, 'root', 1, 'in_progress')
        key = current['previous']
        assert load(registry.store.captured(key))['revision'] == 1
        raise RuntimeError('rollback')
    assert path.read_bytes() == before
    assert registry.store.pending_paths() == []
    with pytest.raises(FlowError) as missing:
        registry.store.captured(key)
    assert missing.value.code == 'snapshot_missing'


def test_change_work_status_defers_and_resumes_with_cas_and_active_children(compact):
    registry, _ = compact
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        _create(snapshot, 'root')
        _create(snapshot, 'child', parent='root')
        with pytest.raises(FlowError) as not_started:
            _status(snapshot, 'child', 1, 'deferred', note='Not started.')
        assert not_started.value.code == 'invalid_work_status'
        _status(snapshot, 'child', 1, 'in_progress', note='Started.')
        with pytest.raises(FlowError) as missing_note:
            _status(snapshot, 'child', 2, 'deferred')
        assert missing_note.value.code == 'invalid_work'
        deferred = _status(snapshot, 'child', 2, 'deferred', note='Waiting for feedback.')
        assert deferred['deferred'] is True and deferred['status'] == 'in_progress'
        assert deferred['current_state'] == 'Waiting for feedback.' and deferred['revision'] == 3
        with pytest.raises(FlowError) as active_child:
            _status(snapshot, 'root', 1, 'done', outcome='Finished.')
        assert active_child.value.details['children'] == ['child']
        with pytest.raises(FlowError) as stale:
            _status(snapshot, 'child', 2, 'in_progress')
        assert stale.value.code == 'stale_revision'
        kept = work_tree.update_work(snapshot, 'alpha', 'child', revision=3, input={'current_state': 'Waiting for data.'})
        assert kept['deferred'] is True
        resumed = _status(snapshot, 'child', 4, 'in_progress', note='Data arrived.')
        assert 'deferred' not in resumed and resumed['current_state'] == 'Data arrived.'
        assert resumed['revision'] == 5
        _status(snapshot, 'child', 5, 'deferred', note='No more data.')
        cancelled = _status(snapshot, 'child', 6, 'cancelled', outcome='No input.')
        assert 'deferred' not in cancelled
        _status(snapshot, 'root', 1, 'done', outcome='Finished.')


def test_overview_and_context_fragment_are_compact_with_live_roadmap_next(compact):
    registry, project = compact
    plan_path = project / 'plans/release.yaml'
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        _create(snapshot, 'root')
        _create(snapshot, 'child', parent='root')
        _create(snapshot, 'ready')
        _status(snapshot, 'root', 1, 'in_progress')
        _status(snapshot, 'child', 1, 'in_progress')
        _status(snapshot, 'child', 2, 'deferred', note='Waiting on a sample.')
        roadmaps.update_item(snapshot, 'alpha', 'release', 'blue', revision=1, value={'work': 'root'})
        roadmaps.update_item(snapshot, 'alpha', 'release', 'green', revision=2, value={'work': 'child'})
    before = plan_path.read_bytes()
    snapshot = Snapshot(registry)
    value = work_tree.overview(snapshot, 'alpha')
    assert [row['id'] for row in value['current']] == ['root']
    assert [row['id'] for row in value['open']] == ['ready']
    assert value['deferred'] == [{'id': 'child', 'title': 'Work child', 'revision': 3,
                                  'current_state': 'Waiting on a sample.', 'parent': 'root'}]
    plan = next(row for row in value['plans'] if row['id'] == 'release')
    assert (plan['id'], plan['revision'], plan['next']) == ('release', 3, None)
    assert [(row['id'], row['status'], row.get('work')) for row in plan['items']] == [
        ('blue', 'active', 'root'), ('green', 'active', 'child'), ('release-gate', 'planned', None),
    ]
    fragment = work_tree.context_fragment(snapshot, 'alpha', Scope('alpha', 'alpha'))
    assert fragment['overview'] == value and fragment['text'] == work_tree.markdown_overview(value)
    assert 'Waiting on a sample.' in fragment['text'] and 'Full work details.' not in str(fragment)
    assert fragment['origin']['digest']
    assert roadmaps.list_plans(snapshot, 'alpha')['plans'][0]['active'] == 2
    assert roadmaps.get_plan(snapshot, 'alpha', 'release', 'green')['value']['status'] == 'active'
    assert roadmaps.next_item(snapshot, 'alpha', 'release')['blocked'] == [
        {'id': 'release-gate', 'depends_on': ['blue', 'green']},
    ]
    assert load(before)['items']['green']['status'] == 'planned'

    with registry.store.transaction():
        snapshot = Snapshot(registry)
        _status(snapshot, 'child', 3, 'done', outcome='Sample checked.')
        _status(snapshot, 'root', 2, 'done', outcome='Check complete.')
    snapshot = Snapshot(registry)
    assert roadmaps.get_plan(snapshot, 'alpha', 'release')['items']['blue']['status'] == 'done'
    assert roadmaps.next_item(snapshot, 'alpha', 'release')['item'] == 'release-gate'
    value = work_tree.overview(snapshot, 'alpha')
    assert not value['current'] and not value['deferred']
    plan = next(row for row in value['plans'] if row['id'] == 'release')
    assert plan['revision'] == 3 and plan['next'] == 'release-gate'
    assert [row['id'] for row in plan['items']] == ['release-gate']
    assert plan_path.read_bytes() == before


def test_roadmap_cancelled_link_blocks_dependents_and_allows_explicit_unlink(compact):
    registry, _ = compact
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        _create(snapshot, 'root')
        roadmaps.update_item(snapshot, 'alpha', 'release', 'blue', revision=1, value={'work': 'root'})
        with pytest.raises(FlowError) as managed:
            roadmaps.update_item(snapshot, 'alpha', 'release', 'blue', revision=2, value={'status': 'done'})
        assert managed.value.code == 'managed_plan_item'
        _status(snapshot, 'root', 1, 'cancelled', outcome='Not needed.')
        assert roadmaps.get_plan(snapshot, 'alpha', 'release', 'blue')['value']['status'] == 'cancelled'
        assert roadmaps.next_item(snapshot, 'alpha', 'release')['item'] == 'green'
        assert roadmaps.next_item(snapshot, 'alpha', 'release')['blocked'] == [
            {'id': 'release-gate', 'depends_on': ['blue', 'green']},
        ]
        roadmaps.update_item(snapshot, 'alpha', 'release', 'blue', revision=2, value={'work': None})
        assert roadmaps.next_item(snapshot, 'alpha', 'release')['item'] == 'blue'


def test_prepare_binding_uses_live_work_dependencies_without_saving_status(compact, tmp_path):
    registry, _ = compact
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        _create(snapshot, 'root')
        roadmaps.update_item(snapshot, 'alpha', 'release', 'blue', revision=1, value={'work': 'root'})
        roadmaps.update_item(snapshot, 'alpha', 'release', 'green', revision=2, value={'depends_on': ['blue']})
        with pytest.raises(FlowError) as blocked:
            roadmaps.prepare_binding(snapshot, 'alpha', 'release', 'green', 3, 'create-marker', 'legacy')
        assert blocked.value.code == 'plan_item_blocked'
        _status(snapshot, 'root', 1, 'done', outcome='Ready.')
        doc, updated = roadmaps.prepare_binding(snapshot, 'alpha', 'release', 'green', 3, 'create-marker', 'legacy')
        assert updated['items']['green']['status'] == 'active' and updated['revision'] == 4
        assert updated['items']['blue']['status'] == doc.value['items']['blue']['status'] == 'planned'
        create_legacy_work(snapshot, 'alpha', workflow='create-marker', skill='create-marker',
                           work_id='legacy', state_id='mark-green', revision=1,
                           input={'path': str(tmp_path / 'green.txt'), 'marker': 'GREEN'},
                           plan='release', item='green', plan_revision=3)
    with registry.store.transaction():
        started = mutate_work(Snapshot(registry), 'alpha', 'legacy', operation='work.begin', revision=2, argument={})
    assert started['status'] == 'executing'


def test_format_2_legacy_import_is_explicit_and_format_1_stays_inline(compact, tmp_path):
    registry, project = compact
    with registry.store.transaction():
        create_legacy_work(Snapshot(registry), 'alpha', workflow='create-marker', skill='create-marker',
                           work_id='blue-1', state_id='mark-blue', revision=1,
                           input={'path': str(tmp_path / 'blue.txt'), 'marker': 'BLUE'},
                           plan='release', item='blue', plan_revision=1)
    assert not work_tree.overview(Snapshot(registry), 'alpha')['open']
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        assert work_tree.migrate_works(snapshot, 'alpha')['imported'] == ['blue-1']
        assert work_tree.work_history(snapshot, 'alpha', 'blue-1')['revisions'][0]['action'] == 'migrate'
        assert roadmaps.get_plan(snapshot, 'alpha', 'release', 'blue')['value']['status'] == 'active'
    assert isinstance(load((project / 'work/tree.yaml').read_bytes())['works']['blue-1'], dict)

    write(project, 'work/tree.yaml', {'format': 1, 'works': {}})
    with registry.store.transaction():
        snapshot = Snapshot(registry)
        _create(snapshot, 'root')
        _status(snapshot, 'root', 1, 'in_progress')
        _status(snapshot, 'root', 2, 'deferred', note='Waiting.')
    path = project / 'work/tree.yaml'
    before = path.read_bytes()
    tree = load(before)
    assert tree['format'] == 1
    assert tree['works']['root'] == work_tree.work_history(Snapshot(registry), 'alpha', 'root')['revisions']
    assert 'previous' not in tree['works']['root'][-1]
    assert 'works' in work_tree.context_fragment(Snapshot(registry), 'alpha', Scope('alpha', 'alpha'))
    assert path.read_bytes() == before
