import pytest

from flowkit.runtime.errors import FlowError
from flowkit.runtime.template import render


@pytest.mark.parametrize('work', [None, False, 0, 0.0, '', [], {}])
def test_conditional_uses_slot_scope_and_skips_unselected_fields(work):
    template = ('{{#each slots}}{{id}}: {{#if work}}{{work.id}}'
                '{{else}}Free{{/if}}\n{{/each}}')
    slots = [{'id': 'blue', 'work': work}, {'id': 'red', 'work': {'id': 'W-1'}}]
    assert render(template, {'slots': slots}, 'slots.md') == 'blue: Free\nred: W-1\n'


@pytest.mark.parametrize('value', [True, -1, 'false', [None], {'key': None}])
def test_conditional_selects_true_branch(value):
    assert render('{{#if value}}yes{{else}}{{missing}}{{/if}}',
                  {'value': value}, 'conditional.md') == 'yes'
    assert render('{{#if value}}{{missing}}{{/if}}',
                  {'value': False}, 'conditional.md') == ''


@pytest.mark.parametrize('template', [
    '{{#if missing}}ok{{/if}}',
    '{{#if enabled}}{{missing}}{{/if}}',
    '{{#if disabled}}ok{{else}}{{missing}}{{/if}}',
    '{{#if enabled}}ok{{else}}fallback{{else}}again{{/if}}',
    '{{#if enabled}}ok',
    '{{#if enabled}}ok{{else}}fallback',
    '{{#if enabled}}ok{{/each}}',
    '{{#each items}}{{else}}{{/each}}',
    '{{else}}',
    '{{#if enabled..bad}}ok{{/if}}',
])
def test_invalid_conditionals_are_strict(template):
    with pytest.raises(FlowError) as raised:
        render(template, {'enabled': True, 'disabled': False, 'items': []}, 'invalid.md')
    assert raised.value.code == 'invalid_template'


def test_each_and_if_share_a_template_depth_limit():
    pairs = '{{#each items}}{{#if skip}}bad{{else}}'
    stops = '{{/if}}{{/each}}'
    item = {}
    for _ in range(50):
        item = {'items': [{'skip': False, **item}]}
    assert render(pairs * 50 + 'ok' + stops * 50, item, 'deep.md') == 'ok'
    with pytest.raises(FlowError, match='supported depth'):
        render(pairs * 50 + '{{#if skip}}ok{{/if}}' + stops * 50, item, 'deep.md')
