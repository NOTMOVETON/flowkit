"""Report layers describe precisely the instruction texts printed by a focus query."""

from flowkit.instruction_report import instruction_sections
from flowkit.response_output import render_response


def test_common_instruction_report_excludes_unprinted_core_definitions():
    context = {
        'instance': 'sample', 'section': 'instructions',
        'instructions': [{'source': 'package/rules.md', 'text': 'Common package rule.'}],
        'core_ontology': {
            'instructions': {'source': 'core/materials.md', 'text': 'Common material rule.'},
            'note': {'relation_types': {'about': {'instructions': {
                'source': 'core/about.md', 'text': 'Hidden relation definition.'}}}}},
    }
    printed = render_response('instance.context', {'ok': True, 'result': context})
    layers = list(instruction_sections('instance.context', context))
    assert len(layers) == 2
    assert all(layer[3] in printed for layer in layers)
    assert 'Hidden relation definition.' not in printed
