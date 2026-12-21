"""Public operation passports and command argument normalization."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
from typing import Sequence

from .contracts import Data
from .errors import FlowError
from .yamlio import load

_MAX_REVISION = 2 ** 63 - 1
_POSITIVE = re.compile(r'[1-9][0-9]{0,18}\Z')
_ADDRESSES = (
    'relative/file', '#/JSON/Pointer', 'pkg:ID@VERSION/FILE#/POINTER',
    'instance:/FILE', 'project:/FILE', 'context:project/VIEW[#/POINTER]',
    'connection:ALIAS[>ALIAS]/FILE', 'resource:states/ID', 'resource:roadmaps/ID',
    'skill:/VIEW', 'parent:/VIEW', 'space:/ancestors',
)


def positive(raw: str) -> int:
    if not _POSITIVE.fullmatch(raw) or int(raw) > _MAX_REVISION:
        raise argparse.ArgumentTypeError('expected a positive decimal revision')
    return int(raw)


def reference(raw: str, *, instance: bool = False) -> dict[str, Data]:
    if instance and raw.startswith('instance:') and len(raw) > len('instance:'):
        return {'kind': 'instance', 'id': raw.removeprefix('instance:')}
    name, separator, version = raw.rpartition('@')
    if not name or not separator:
        raise FlowError('invalid_reference', 'Expected a material reference ID@VERSION', reference=raw)
    try:
        version_number = positive(version)
    except argparse.ArgumentTypeError as exc:
        raise FlowError('invalid_reference', 'Expected a positive version in ID@VERSION', reference=raw) from exc
    return {'kind': 'note', 'id': name, 'version': version_number}


@dataclass(frozen=True)
class Field:
    name: str
    description: str
    flag: str | None = None
    required: bool = True
    kind: str = 'string'
    choices: tuple[str, ...] = ()


def positional(name: str, description: str, *, required: bool = True) -> Field:
    return Field(name, description, required=required)


def option(flag: str, description: str, *, name: str | None = None,
           required: bool = False, kind: str = 'string', choices: tuple[str, ...] = ()) -> Field:
    return Field(name or flag.removeprefix('--').replace('-', '_'), description,
                 flag, required, kind, choices)


INSTANCE = positional('instance', 'Registered instance ID')
TARGET = positional('target', 'Instance owning the work state')
WORK_PROJECT = positional('target', 'Project owning the work; defaults to the current project', required=False)
WORK_PROJECT_OPTION = option('--project', 'Select a registered project')
WORK = positional('work', 'Saved work ID')
PLAN = positional('plan', 'Registered roadmap ID')
ITEM = positional('item', 'Stable item ID')
STATE = option('--state', 'Select one state resource by ID', name='state_id')
STATE_ID = positional('state_id', 'State resource ID')
SESSION = option('--session', 'Append the call to this explicit session')
PARENT_CALL = option('--parent-call', 'Link this call to an explicit earlier call ID')
REQUEST_ID = option('--request-id', 'Replay the same mutation safely')
POINTER = option('--pointer', 'Select part of the effective full view with JSON Pointer')
REVISION = option('--revision', 'Expected current document revision', required=True, kind='revision')
PLAN_REVISION = option('--plan-revision', 'Expected revision of the affected roadmap', kind='revision')
MAP_REVISION = option('--map-revision', 'Expected current material map revision',
                      name='expected_map_revision', required=True, kind='revision')
INPUT = option('--input-file', 'Read the complete input value from a YAML document',
               required=True, kind='yaml')
OPTIONAL_INPUT = option('--input-file', 'Read the transition input value from YAML', kind='yaml')
RESULT = option('--result', 'Supply a complete result as an inline YAML value', kind='inline-yaml')
RESULT_FILE = option('--result-file', 'Read the complete result from a YAML document', kind='yaml')
ROLE = option('--role', 'Exact registered placement role', required=True)
TYPE = option('--type', 'Exact material type ID including its package version', required=True)
DESTINATION = option('--to', 'Destination path relative to the recipient instance', required=True)
MATERIAL = positional('reference', 'Exact material reference ID@VERSION')

WORK_INPUT = option('--input-file', 'Read the work fields from a YAML mapping', kind='yaml')
WORK_NAME = option('--name', 'Work name used in its path')
WORK_FIELDS = (
    option('--title', 'Work title'),
    option('--description', 'Work description'),
    option('--question', 'Main question', name='main_question'),
    option('--questions', 'Complete ordered list of questions as a YAML sequence', kind='inline-yaml'),
    option('--situation', 'Current situation in one line', name='current_state'),
)
WORK_START_FIELDS = (
    option('--revision', 'Expected current work revision', kind='revision'),
    option('--note', 'Note to save with the status change'),
)
WORK_STATUS_FIELDS = (
    *WORK_START_FIELDS,
    option('--outcome-file', 'Read the outcome text and exact material references from YAML', kind='yaml'),
)


@dataclass(frozen=True)
class Operation:
    path: tuple[str, ...]
    name: str
    description: str
    fields: tuple[Field, ...]
    outputs: str
    errors: tuple[str, ...]
    example: str
    write: bool = False
    session: bool = True
    constraints: tuple[str, ...] = ()
    instructions: bool = False

    def arguments(self) -> tuple[Field, ...]:
        fields = self.fields
        if self.session:
            fields += (SESSION, PARENT_CALL)
        if self.write and self.name != 'workspace.adopt':
            fields += (REQUEST_ID,)
        return fields

    def passport(self) -> dict[str, Data]:
        fields = self.arguments()
        def public(f: Field) -> dict[str, Data]:
            item = {'name': f.name, 'type': f.kind, 'description': f.description}
            if f.flag:
                item['flag'] = f.flag
            if f.choices:
                item['choices'] = list(f.choices)
            return item
        result = {
            'name': self.name,
            'command': 'flowkit ' + ' '.join(self.path),
            'description': self.description,
            'mode': 'write' if self.write else 'read',
            'required': [public(f) for f in fields if f.required],
            'optional': [public(f) for f in fields if not f.required],
            'outputs': self.outputs,
            'errors': list(dict.fromkeys(('invalid_arguments', *self.errors,
                                           *(('request_id_conflict', 'busy', 'publication_pending')
                                             if self.write else ())))),
            'example': f'flowkit {self.example}',
        }
        if self.constraints:
            result['constraints'] = list(self.constraints)
        if self.instructions:
            result['addresses'] = list(_ADDRESSES)
        return result


def operation(path, name, description, fields, outputs, errors, example, **options) -> Operation:
    return Operation(tuple(path.split()), name, description, tuple(fields), outputs, tuple(errors.split()),
                     example, **options)


OPERATIONS = tuple([
    operation('init', 'workspace.init', 'Initialize a workspace and install the bundled core',
              [positional('path', 'Workspace directory')], 'Workspace path, default core and installed exact releases',
              'invalid_declaration invalid_yaml source_unavailable', 'init ./workspace', write=True, session=False),
    operation('workspace inspect', 'workspace.inspect', 'Inspect the runtime and workspace format without writing',
              [], 'Runtime version, format classification, schema digest and pending paths if recognized',
              'workspace_missing', 'workspace inspect', session=False),
    operation('workspace adopt', 'workspace.adopt', 'Back up and mark the supported legacy workspace',
              [option('--expected-schema', 'Expected legacy schema SHA-256', required=True)],
              'Adoption status, format and durable backup path and digest',
              'unsupported_workspace_format stale_workspace_schema workspace_projection_pending workspace_backup_failed',
              'workspace adopt --expected-schema DIGEST', write=True, session=False),
    *[
        operation(f'upgrade {mode}', f'upgrade.{mode}', description, [
            option('--from', 'Exact currently selected package key', name='from_package'),
            option('--to', 'Exact installed target package key', name='to_package'),
            option('--instance', 'Selected registered project; repeat to select more', name='instances', kind='repeat'),
            option('--candidate', 'Full replacement manifest as ID=FILE; repeat for more',
                   name='candidates', kind='repeat'),
            option('--rollback', 'Prepare or apply an inverse plan from this receipt ID'),
            *([option('--expected-plan', 'Exact plan digest returned by preview', required=True)] if mode == 'apply' else []),
        ], outputs, 'unknown_package unknown_instance unknown_upgrade_receipt source_changed '
                   'stale_upgrade_plan upgrade_blocked session_scope',
            f'upgrade {mode} --from code-process@0.2.0 --to code-process@0.2.1 --instance project' +
            (' --expected-plan DIGEST' if mode == 'apply' else ''),
            write=mode == 'apply',
            constraints=('Use --rollback alone, or supply both exact package keys and selected instances.',))
        for mode, description, outputs in (
            ('preview', 'Preview a coordinated package update', 'Affected projects, changes, blockers and exact plan digest'),
            ('apply', 'Apply a previously previewed package update', 'Upgrade receipt and applied project and native changes'),
        )
    ],
    operation('install', 'extension.install', 'Install an exact, immutable package snapshot',
              [positional('path', 'Authoring package directory', required=False),
               option('--bundled', 'Exact package key from the bundled catalog')], 'Package ID, authoring path and installed snapshot path',
              'immutable_package_conflict unknown_package unknown_bundled_package invalid_yaml',
              'install ./packages/example', write=True, constraints=('Use a package directory or --bundled, exclusively.',)),
    operation('project templates', 'project.templates', 'List project templates and file guidance',
              [positional('package', 'Exact installed package key')], 'Templates, destinations and descriptions',
              'invalid_package_id unknown_package', 'project templates code-process@0.7.3'),
    operation('project create', 'project.create', 'Create project files without registration or replacement',
              [positional('package', 'Exact installed package key'), positional('template', 'Project template'),
               positional('project_id', 'New project ID'), positional('path', 'Project directory'),
               option('--language', 'Language for responses and new materials, if requested by the template')],
              'Package, template, project ID, language if requested, root, created files and registration status',
              'invalid_package_id unknown_package unknown_template invalid_arguments invalid_name invalid_path '
              'instance_conflict resource_overlap source_changed',
              'project create code-process@0.7.3 development atlas ./atlas --language Russian', write=True),
    operation('register', 'instance.register', 'Register an instance from its manifest or directory',
              [positional('path', 'Instance directory or instance.yaml'),
               option('--expected-config', 'Expected prior registered config SHA-256')],
              'Instance ID, exact package, root, parent and config digest',
              'instance_conflict stale_config config_changed explicit_move_required unknown_instance ancestry_cycle', 'register ./project', write=True),
    operation('instances', 'instance.list', 'List registered instances and their entry commands', [],
              'Registered ID, exact package, path, parent, config digest and entry command for each instance',
              '', 'instances'),
    operation('instance move', 'instance.move', 'Explicitly change the parent of an instance',
              [INSTANCE, option('--parent', 'Assign this registered parent'),
               option('--root', 'Remove the parent and make this instance a root', kind='flag'),
               option('--expected-config', 'Expected current config SHA-256', required=True)],
              'Updated instance registration and config digest',
              'unknown_instance stale_config config_changed ancestry_cycle', 'instance move alpha --parent branch --expected-config DIGEST',
              write=True, constraints=('Use exactly one of --parent and --root.',)),
    operation('workspace sync', 'workspace.sync', 'Resume publication of previously committed file changes',
              [], 'Count and paths of recovered file projections',
              'publication_pending busy', 'workspace sync', write=True, session=False),
    operation('native-skills preview', 'native_skills.preview', 'Preview selected local agent skill files',
              [INSTANCE, option('--recursive', 'Include all registered descendants', kind='flag')],
              'Plan digest, applicability and ordered file actions',
              'unknown_instance invalid_native_skill_policy', 'native-skills preview alpha'),
    operation('native-skills sync', 'native_skills.sync', 'Apply a previewed native skill file plan',
              [INSTANCE, option('--recursive', 'Include all registered descendants', kind='flag'),
               option('--expected-plan', 'Digest returned by preview for the same scope', required=True)],
              'Applied plan and managed file actions',
              'unknown_instance stale_native_skill_plan native_skill_conflict publication_pending',
              'native-skills sync alpha --expected-plan DIGEST', write=True),
    operation('operations', 'operations', 'List operations or read one complete passport',
              [positional('name', 'Operation name or quoted command path', required=False)], 'Operation passports',
              'unknown_operation', 'operations work.create', session=False),
    operation('session open', 'session.open', 'Open a local session and read its mandatory project instructions',
              [INSTANCE, option('--skill', 'Also read the full instructions for this occurrence in the source project'),
               option('--context', 'Also assemble the configured project entry', kind='flag'),
               option('--parent', 'Link the session to this explicit parent session'), PARENT_CALL],
              'New session key, source project route, executor, mandatory instructions and optional entry or skill',
              'unknown_instance unknown_session unknown_call session_scope unknown_view source_unavailable '
              'selection_owner_mismatch selection_changed unknown_skill connection_unbound assembly_cycle', 'session open alpha --skill create-marker.check',
              write=True, session=False),
    operation('processes', 'processes', 'Choose a local process or read its effective rules',
              [INSTANCE, positional('process', 'Name of the active process', required=False)],
              'Package, project, conditions for choosing a process or the selected process description',
              'unknown_instance unknown_process invalid_declaration', 'processes cards discuss'),
    operation('context', 'context', 'Assemble a registered project context view',
              [INSTANCE, option('--view', 'Select a view; defaults to entry')], 'Rendered Markdown view',
              'unknown_instance unknown_view source_unavailable invalid_address assembly_cycle', 'context alpha --view baseline',
              instructions=True),
    operation('instructions', 'instructions', 'Read an exact package assembly or source selection',
              [positional('package', 'Exact package key as pkg:ID@VERSION'),
               positional('address', 'File with an optional JSON Pointer')],
              'Rendered Markdown at the selected address',
              'unknown_package invalid_address invalid_pointer', "instructions pkg:core@0.2.0 'extension.yaml#/context/views/ontology'",
              instructions=True),
    *[
        operation(f'skill {mode}', f'skill.{mode}', description,
                  [INSTANCE, positional('skill', 'Definition, qualified export or use path'),
                   *([POINTER] if mode == 'instructions' else [])], output,
                  'unknown_skill unknown_skill_occurrence unknown_skill_export connection_unbound invalid_pointer',
                  f'skill {mode} alpha create-marker.marker', instructions=True)
        for mode, description, output in (
            ('children', 'List the available immediate skill occurrences', 'Immediate child metadata and commands'),
            ('header', 'Read the effective skill header', 'Rendered metadata and navigation'),
            ('brief', 'Read the effective skill contract', 'Rendered input, output and applicability rules'),
            ('describe', 'Read the effective skill header and brief', 'Rendered metadata and contract'),
            ('instructions', 'Read effective full instructions or a selected part', 'Rendered complete instructions or pointer selection'),
        )
    ],
    operation('skill view', 'skill.view', 'Read a named view of a skill occurrence',
              [INSTANCE, positional('skill', 'Definition, qualified export or use path'),
               positional('view', 'Name declared in views, for example contract')],
              'Rendered view with the effective local binding',
              'unknown_skill unknown_skill_occurrence unknown_view connection_unbound',
              'skill view cards discuss.architecture contract', instructions=True),
    operation('diagnostic report', 'diagnostic.report', 'Write an explicit report from stored session events',
              [positional('session', 'Root session key'), option('--output', 'Output Markdown path', required=True),
               option('--summary', 'Only operation names, outcomes and error codes; omit project data', kind='flag')],
              'Report path and counts', 'unknown_session output_write_failed snapshot_missing',
              'diagnostic report SESSION --output report.md', session=False),
    operation('state', 'state.read', 'List state resources or read one exact document',
              [INSTANCE, STATE], 'Selected state or state catalog, allowed workflows and available new state types',
              'unknown_instance unknown_resource resource_missing', 'state alpha --state mark-blue'),
    operation('state replace', 'state.replace', 'Replace an entire ordinary typed state at its expected revision',
              [INSTANCE, STATE_ID, REVISION, INPUT], 'New document and revision',
              'unknown_resource managed_state stale_revision schema_validation',
              'state replace alpha verification-checkpoint --revision 2 --input-file state.yaml', write=True),
    operation('roadmap list', 'roadmap.list', 'List registered roadmaps and their revisions', [INSTANCE],
              'Roadmap catalog', 'unknown_instance', 'roadmap list alpha'),
    operation('roadmap show', 'roadmap.show', 'Read one roadmap or item', [INSTANCE, PLAN, option('--item', 'Select one item')],
              'Roadmap value or item details', 'unknown_resource unknown_plan_item', 'roadmap show alpha release'),
    operation('roadmap next', 'roadmap.next', 'Select the next eligible item or report blocking dependencies', [INSTANCE, PLAN],
              'Eligible item, completion or remaining blockers', 'unknown_resource', 'roadmap next alpha release'),
    operation('roadmap add', 'roadmap.add', 'Add an item at the expected roadmap revision',
              [INSTANCE, PLAN, REVISION, INPUT, option('--before', 'Insert before this existing item')],
              'New item ID and revised roadmap', 'unknown_resource invalid_roadmap roadmap_cycle stale_revision',
              'roadmap add alpha release --revision 1 --input-file item.yaml', write=True),
    operation('roadmap update', 'roadmap.update', 'Update an item while retaining its ID',
              [INSTANCE, PLAN, ITEM, REVISION, INPUT], 'Updated item and roadmap revision',
              'unknown_plan_item invalid_roadmap roadmap_cycle managed_plan_item stale_revision', 'roadmap update alpha release blue --revision 1 --input-file changes.yaml',
              write=True),
    operation('roadmap reorder', 'roadmap.reorder', 'Move one item without replacing its dependencies',
              [INSTANCE, PLAN, ITEM, REVISION, option('--before', 'Move before this existing item'),
               option('--after', 'Move after this existing item'), option('--first', 'Move to the start', kind='flag'),
               option('--last', 'Move to the end', kind='flag')],
              'New order and roadmap revision', 'unknown_plan_item invalid_roadmap roadmap_cycle managed_plan_item stale_revision',
              'roadmap reorder alpha release blue --revision 1 --first', write=True,
              constraints=('Use exactly one of --before, --after, --first and --last.',)),
    operation('roadmap replace', 'roadmap.replace', 'Replace a roadmap atomically at its expected revision',
              [INSTANCE, PLAN, REVISION, INPUT], 'New roadmap value and revision',
              'unknown_resource invalid_roadmap roadmap_cycle stale_revision', 'roadmap replace alpha release --revision 1 --input-file plan.yaml',
              write=True),
    operation('work create', 'work.create', 'Save work at the project root or under an existing work item',
              [WORK_PROJECT, WORK_NAME, *WORK_FIELDS, WORK_INPUT, option('--parent', 'Parent work ID'),
               option('--workflow', 'Registered legacy workflow ID'),
               option('--project', 'Project owning the work or source project for a legacy occurrence'),
               option('--skill', 'Exact legacy occurrence path in the source project'), STATE,
               option('--revision', 'Expected revision of an existing empty state', kind='revision'),
               option('--new-state', 'Create an independent state of this declared type'),
               option('--id', 'Request this work ID', name='work_id'),
               option('--plan', 'Roadmap ID'), option('--item', 'Roadmap item ID'), PLAN_REVISION],
              'Stable work ID, fields, status and revision',
              'ambiguous_instance unknown_instance unknown_work invalid_work invalid_assignment assignment_input_missing invalid_material_ref material_missing '
              'work_tree_not_configured work_migration_required',
              'work create alpha --title "Prepare the blue marker" --situation "Checks are pending"',
              write=True, constraints=('Supply work fields as flags or in --input-file.',
                                       'Legacy workflow creation accepts --workflow, --skill and --input-file with a state selection.')),
    operation('work overview', 'work.overview', 'Summarize ongoing, planned and deferred work with roadmaps',
              [WORK_PROJECT, WORK_PROJECT_OPTION], 'Current positions and plan links without history',
              'ambiguous_instance unknown_instance invalid_roadmap', 'work overview cards'),
    operation('work defer', 'work.defer', 'Pause ongoing work with its next question',
              [WORK_PROJECT, WORK, WORK_PROJECT_OPTION, REVISION, option('--note', 'Current situation', required=True)],
              'Paused work and new revision; use work start to resume',
              'ambiguous_instance unknown_work stale_revision invalid_work_status work_closed',
              'work defer cards fonts --revision 2 --note "Awaiting display dimensions"', write=True),
    operation('work list', 'work.list', 'List the project work tree',
              [WORK_PROJECT, WORK_PROJECT_OPTION, option('--all', 'Include completed and cancelled roots', name='include_closed', kind='flag'),
               option('--type', 'Filter legacy work by state type'), option('--status', 'Filter legacy work by current stage')],
              'Active roots and their descendants, including completed and cancelled children',
              'ambiguous_instance unknown_instance', 'work list alpha'),
    operation('work show', 'work.show', 'Read work fields, status and children',
              [WORK_PROJECT, WORK, WORK_PROJECT_OPTION, STATE],
              'Work details and current revision', 'ambiguous_instance unknown_work ambiguous_work', 'work show alpha w17'),
    operation('work update', 'work.update', 'Update fields of an existing work item',
              [WORK_PROJECT, WORK, WORK_PROJECT_OPTION, REVISION, *WORK_FIELDS, WORK_INPUT],
              'Work fields and new revision', 'ambiguous_instance unknown_work stale_revision invalid_work work_migration_required '
              'invalid_assignment assignment_input_missing invalid_material_ref material_missing',
              'work update alpha w17 --revision 2 --situation "Checks are in progress"', write=True),
    operation('work history', 'work.history', 'Read the saved revisions of a work item',
              [WORK_PROJECT, WORK, WORK_PROJECT_OPTION], 'Work revisions in order',
              'ambiguous_instance unknown_work', 'work history alpha w17'),
    operation('work migrate', 'work.migrate', 'Import legacy workflow work into the project work tree',
              [WORK_PROJECT, WORK_PROJECT_OPTION], 'Imported IDs and project work tree',
              'ambiguous_instance unknown_instance work_tree_not_configured', 'work migrate alpha', write=True),
    *[
        operation(f'work {action}', f'work.{action}', description,
                  [WORK_PROJECT, WORK, WORK_PROJECT_OPTION,
                   *(WORK_START_FIELDS if action == 'start' else WORK_STATUS_FIELDS)], 'Work status and new revision',
                  'ambiguous_instance unknown_work stale_revision invalid_work invalid_work_status work_closed active_work_children work_migration_required',
                  f'work {action} alpha w17' + (' --note "Record the outcome"' if action != 'start' else ''), write=True)
        for action, description in (
            ('start', 'Start a planned work item'),
            ('close', 'Complete a work item'),
            ('cancel', 'Cancel a work item'),
        )
    ],
    *[
        operation(action, action, description,
                  [WORK, WORK_PROJECT_OPTION, *WORK_STATUS_FIELDS], 'Work status and new revision',
                  'ambiguous_instance unknown_work stale_revision invalid_work invalid_work_status work_closed active_work_children work_migration_required',
                  example, write=True)
        for action, description, example in (
            ('close', 'Complete a work item in the selected project', 'close w17 --note "Checks passed"'),
            ('cancel', 'Cancel a work item in the selected project', 'cancel w17 --note "Scope changed"'),
        )
    ],
    operation('work instructions', 'work.instructions', 'Read the saved task, effective skill, filled inputs and expected result',
              [TARGET, WORK, STATE, POINTER], 'Complete Markdown assignment or a legacy workflow instruction',
              'unknown_work work_assignment_missing selection_changed invalid_pointer invalid_arguments '
              'assignment_input_missing material_missing session_scope source_unavailable',
              'work instructions alpha check-blue',
              constraints=('Tree assignments are delivered in full. --state and --pointer select legacy workflow instructions.',),
              instructions=True),
    *[
        operation(f'work {mode}', f'work.{mode}', description,
                  [TARGET, WORK, *([positional('action', 'Exact workflow transition name')] if mode == 'advance' else []),
                   REVISION, STATE, PLAN_REVISION,
                   *([OPTIONAL_INPUT] if mode != 'finish' else []),
                   *([RESULT, RESULT_FILE] if mode != 'begin' else []),
                   *([option('--publish-file', 'Read an atomic publication request and its draft', kind='yaml')] if mode == 'finish' else [])],
                  'Status, work and plan revisions, accepted result and optional exact material reference',
                  'unknown_work work_migrated transition_unavailable schema_validation guard_failed stale_revision',
                  example, write=True, constraints=constraints)
        for mode, description, example, constraints in (
            ('begin', 'Apply the begin transition for the current stage', 'work begin alpha blue-1 --revision 2', ()),
            ('advance', 'Apply a named transition for the current stage', 'work advance beta-local green-check read-again --revision 3 --input-file first-read.yaml',
             ('--result and --result-file are mutually exclusive.',)),
            ('finish', 'Apply the finish transition and optionally publish its report in the same commit',
             'work finish alpha blue-1 --revision 3 --plan-revision 3 --result-file result.yaml',
             ('Supply exactly one of --result and --result-file.',
              '--publish-file contains draft, to, role, type, expected_map_revision and result_field.')),
        )
    ],
    operation('placement context', 'placement.context', 'Read placement permissions, template and current map revision',
              [INSTANCE, ROLE, TYPE], 'Selected role and exact type, template or null, map_revision',
              'unknown_role placement_not_allowed placement_type_not_allowed',
              'placement context alpha --role evidence --type mock-alpha.evidence@0.2.0', instructions=True),
    operation('place', 'material.place', 'Publish a Markdown draft at the expected map revision',
              [INSTANCE, positional('draft', 'Draft Markdown file'), DESTINATION, ROLE, TYPE, MAP_REVISION],
              'Published material ID, exact version, destination and new map revision',
              'unknown_role placement_not_allowed placement_type_not_allowed stale_revision schema_validation',
              'place alpha evidence.md --to materials/evidence.md --role evidence --type mock-alpha.evidence@0.2.0 --map-revision 1',
              write=True),
    operation('read', 'material.read', 'Read the exact version of a published material',
              [INSTANCE, MATERIAL, option('--wiki', 'Resolve an exact edition within the enclosing wiki', kind='flag')],
              'Exact material identity, full Markdown and historical placement',
              'invalid_reference invalid_material_ref material_missing wiki_unavailable', 'read alpha ID@1'),
    operation('graph', 'material.graph', 'Read graph edges pinned to exact material versions',
              [INSTANCE, positional('reference', 'ID@VERSION or instance:ID'),
               option('--scope', 'Choose current graph or full history', choices=('current', 'history')),
               option('--direction', 'Choose which directed edges to include', choices=('incoming', 'outgoing', 'both')),
               option('--relation', 'Filter by exact relation type')],
              'Nodes and edges with exact identities and historical targets',
              'invalid_reference invalid_material_ref material_missing unknown_instance', 'graph alpha ID@1 --direction outgoing'),
    operation('material open', 'material.open', 'Remember a plain Markdown file before editing (map format 2)',
              [INSTANCE, positional('path', 'Instance-relative Markdown path'),
               option('--role', 'Resolve an ambiguous role for a new file'),
               option('--type', 'Resolve an ambiguous type for a new file')],
              'Selected placement, saved reference and any external difference',
              'invalid_path session_required invalid_material_map placement_not_allowed material_missing',
              'material open cards docs/card.md --session KEY', constraints=('Requires --session.',)),
    operation('material save', 'material.save', 'Register an opened Markdown file without rewriting it',
              [INSTANCE, positional('path', 'Path opened in this session'),
               option('--metadata-file', 'Set relations, attributes or human_accepted', kind='yaml'),
               option('--accept-external', 'Accept the exact external change shown by open', kind='flag')],
              'Saved or unchanged reference, path and map revision',
              'session_required material_not_open source_changed stale_revision invalid_material schema_validation',
              'material save cards docs/card.md --session KEY', write=True,
              constraints=('Requires an earlier material open for this path and --session.',)),
    operation('material find', 'material.find', 'Search published paths, titles and text; show external changes separately',
              [INSTANCE, positional('query', 'Literal case-insensitive substring'),
               option('--wiki', 'Include members of the enclosing wiki', kind='flag')],
              'Instance, map revision, matching notes and unpublished differences',
              'invalid_arguments map_missing material_missing material_map_mismatch wiki_unavailable',
              'material find cards book'),
    operation('material impact', 'material.impact', 'Inspect direct incoming and outgoing relations by path',
              [INSTANCE, positional('path', 'Published note path relative to the instance root'),
               option('--wiki', 'Include members of the enclosing wiki', kind='flag')],
              'Published note, exact targets, current placements and unpublished differences',
              'invalid_path map_missing material_missing material_map_mismatch wiki_unavailable',
              'material impact cards docs/card.md'),
    operation('material move', 'material.move', 'Change the placement of an exact material',
              [INSTANCE, MATERIAL, DESTINATION, ROLE, MAP_REVISION], 'Same material reference and new path and map revision',
              'invalid_reference material_missing stale_revision placement_not_allowed',
              'material move alpha ID@1 --to materials/new.md --role evidence --map-revision 2', write=True),
    operation('material rename', 'material.rename', 'Publish a new titled revision of an exact material',
              [INSTANCE, MATERIAL, option('--title', 'New title of the note', required=True), MAP_REVISION],
              'Same material ID with its new version and map revision',
              'invalid_reference material_missing stale_revision',
              'material rename alpha ID@1 --title "New title" --map-revision 2', write=True),
    operation('material restore', 'material.restore', 'Restore the material index from the current map and exact archived snapshots',
              [INSTANCE, option('--archive', 'Directory of published ID/vVERSION Markdown snapshots', required=True),
               MAP_REVISION, option('--include-ref', 'Additional exact ID@VERSION; repeat for more',
                                    name='include_refs', kind='repeat')],
              'Instance, map revision and counts of selected versions, restored versions and restored placements',
              'stale_revision invalid_reference invalid_material_ref invalid_archive material_missing source_changed '
              'archive_conflict material_import_conflict material_map_mismatch schema_validation',
              'material restore alpha --archive archive --map-revision 2', write=True),
    operation('material lineage', 'material.lineage', 'Record explicit ancestry between exact materials',
              [INSTANCE, option('--kind', 'Relationship of the revisions', required=True, choices=('split', 'merge', 'replacement')),
               option('--from', 'Exact predecessor ID@VERSION; repeat for more', name='from_refs', required=True, kind='repeat'),
               option('--to', 'Exact successor ID@VERSION; repeat for more', name='to_refs', required=True, kind='repeat'),
               option('--reason', 'Reason for the recorded change', required=True)],
              'New lineage event and exact references', 'invalid_reference material_missing invalid_lineage',
              'material lineage alpha --kind replacement --from ID@1 --to OTHER@1 --reason "Replaced the draft"', write=True),
])
BY_PATH = {o.path: o for o in OPERATIONS}
BY_NAME = {o.name: o for o in OPERATIONS}


def find_operation(name: str) -> Operation:
    path = tuple(name.removeprefix('flowkit ').split())
    result = BY_NAME.get(name) or BY_PATH.get(path)
    if result is None:
        raise FlowError('unknown_operation', f'Unknown operation: {name}', operation=name)
    return result


class DisplayHelp(Exception):
    pass


class _Help(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        raise DisplayHelp(parser.format_help())


class Parser(argparse.ArgumentParser):
    def __init__(self, **kwargs):
        super().__init__(add_help=False, allow_abbrev=False, **kwargs)
        self.add_argument('-h', '--help', action=_Help, nargs=0, help='Show this help')

    def error(self, message):
        raise FlowError('invalid_arguments', message, usage=self.format_usage().strip())


def command_parser(op: Operation) -> Parser:
    epilog = '\n'.join((*op.constraints, 'Example: flowkit ' + op.example))
    parser = Parser(prog='flowkit ' + ' '.join(op.path), description=op.description, epilog=epilog,
                    formatter_class=argparse.RawDescriptionHelpFormatter)
    for f in op.arguments():
        kwargs = {'help': f.description, 'default': argparse.SUPPRESS}
        if f.flag:
            kwargs.update(dest=f.name, required=f.required)
        elif not f.required:
            kwargs['nargs'] = '?'
        if f.kind == 'flag':
            kwargs['action'] = 'store_true'
        elif f.kind == 'revision':
            kwargs['type'] = positive
        elif f.kind == 'repeat':
            kwargs['action'] = 'append'
        if f.choices:
            kwargs['choices'] = f.choices
        if f.kind == 'yaml':
            kwargs['metavar'] = 'FILE'
        parser.add_argument(f.flag or f.name, **kwargs)
    return parser


def root_help(prefix: Sequence[str] = ()) -> str:
    root = 'flowkit' + (' ' + ' '.join(prefix) if prefix else '')
    entries = [o for o in OPERATIONS if o.path[:len(prefix)] == tuple(prefix)]
    if not prefix:
        heading = 'Usage: flowkit [--workspace DIR] [--format markdown|yaml] COMMAND ...\n'
    else:
        heading = f'Usage: {root} COMMAND ...\n'
    lines = [heading, 'Commands:']
    lines.extend(f'  {" ".join(o.path[len(prefix):]):24} {o.description}' for o in entries)
    if not prefix:
        lines.extend(('', 'Options:', '  --workspace DIR          Initialized workspace (default: current directory)',
                      '  --format markdown|yaml   Response format (default: Markdown)',
                      '  --version                Show the distribution version'))
    return '\n'.join(lines) + '\n'


@dataclass(frozen=True)
class InputFile:
    role: str
    path: str
    raw: bytes


@dataclass
class Request:
    operation: Operation
    argv: tuple[str, ...]
    workspace: Path
    format: str
    cwd: Path
    supplied: dict[str, Data]
    session: str | None = None
    parent_call: str | None = None
    request_id: str | None = None
    core_directory: Path | None = None
    parse_error: FlowError | None = None
    arguments: dict[str, Data] = field(default_factory=dict)
    files: list[InputFile] = field(default_factory=list)
    package_sources: list[Path] = field(default_factory=list)
    default_core: str | None = None
    # Compare-and-swap against the observation before input capture, not a later session update.
    edit_basis: str | None = None

    def capture(self, role: str, path: str | Path, raw: bytes | None = None) -> bytes:
        location = self.cwd / path
        if raw is None:
            try:
                raw = location.read_bytes()
            except OSError as exc:
                raise FlowError('input_file_error', f'Cannot read {location}: {exc.strerror or exc}',
                                path=str(location), field=role) from exc
        self.files.append(InputFile(role, str(location), raw))
        return raw

    def file(self, role: str) -> InputFile:
        return next(f for f in self.files if f.role == role)


def _normalize_work_fields(arguments: dict[str, Data]) -> None:
    fields = {field.name: arguments.pop(field.name) for field in (WORK_NAME, *WORK_FIELDS)
              if field.name in arguments}
    if 'input' in arguments and fields:
        raise FlowError('invalid_arguments', 'Use work field options or --input-file')
    if 'input' not in arguments:
        arguments['input'] = fields


def normalize(request: Request) -> None:
    """Capture input bytes once and leave only effect-determining arguments."""
    op = request.operation
    arguments = request.arguments
    name = op.name
    for f in op.fields:
        if f.name not in request.supplied or f.name == 'parent_call':
            continue
        value = request.supplied[f.name]
        if f.kind == 'yaml':
            path = str(request.cwd / value)
            loaded = load(request.capture(f.name, path), source=path)
            arguments[f.name.removesuffix('_file')] = loaded
        elif f.kind == 'inline-yaml':
            arguments[f.name] = load(value, source=f.flag or f.name)
        else:
            arguments[f.name] = value

    if name.startswith('work.') and {'result', 'result_file'} <= request.supplied.keys():
        raise FlowError('invalid_arguments', 'Use exactly one of --result and --result-file')
    if name == 'work.finish' and 'result' not in arguments:
        raise FlowError('invalid_arguments', 'Provide --result or --result-file')
    if name == 'work.create' and {'workflow', 'skill', 'state_id', 'new_state', 'revision',
                                  'plan', 'item', 'plan_revision'} & arguments.keys():
        if not {'target', 'workflow', 'skill', 'input'} <= arguments.keys():
            raise FlowError('invalid_arguments', 'Legacy work creation requires TARGET, --workflow, --skill and --input-file')
        if 'parent' in arguments or any(field.name in arguments for field in (WORK_NAME, *WORK_FIELDS)):
            raise FlowError('invalid_arguments', 'Legacy work creation accepts assignment data through --input-file')
        existing = 'state_id' in arguments and 'revision' in arguments
        new = 'new_state' in arguments and not ({'state_id', 'revision'} & arguments.keys())
        if not (existing ^ new) or (existing and 'new_state' in arguments):
            raise FlowError('invalid_arguments', 'Use --state plus --revision, or use --new-state')
        plan_fields = {'plan', 'item', 'plan_revision'} & arguments.keys()
        if plan_fields and len(plan_fields) != 3:
            raise FlowError('invalid_arguments', 'Use --plan, --item and --plan-revision together')
        arguments.setdefault('project', arguments['target'])
    elif name in {'work.create', 'work.update'}:
        _normalize_work_fields(arguments)
    if name in {'close', 'cancel', 'work.close', 'work.cancel'}:
        if 'note' in arguments:
            if 'outcome' in arguments:
                raise FlowError('invalid_arguments', 'Use --note or --outcome-file')
            arguments['outcome'] = arguments.pop('note')
    if name == 'instance.move' and len({'parent', 'root'} & arguments.keys()) != 1:
        raise FlowError('invalid_arguments', 'Use exactly one of --parent or --root')
    if name.startswith('upgrade.'):
        _upgrade_input(request)
    if name == 'roadmap.reorder' and len({'before', 'after', 'first', 'last'} & arguments.keys()) != 1:
        raise FlowError('invalid_arguments', 'Use exactly one of --before, --after, --first and --last')
    if name in {'material.read', 'material.graph', 'material.move', 'material.rename'}:
        arguments['reference'] = reference(arguments['reference'], instance=name == 'material.graph')
    if name == 'material.lineage':
        for side in ('from_refs', 'to_refs'):
            arguments[side] = [reference(x) for x in arguments[side]]
    if name == 'material.restore':
        arguments['archive'] = os.path.abspath(request.cwd / arguments['archive'])
        if 'include_refs' in arguments:
            arguments['include_refs'] = [reference(x) for x in arguments['include_refs']]
    if name == 'instructions':
        if not arguments['package'].startswith('pkg:') or '@' not in arguments['package']:
            raise FlowError('invalid_arguments', 'Choose a package with pkg:ID@VERSION')
        arguments['package'] = arguments['package'].removeprefix('pkg:')
    if name == 'project.create' and (not arguments['path'] or '..' in Path(arguments['path']).parts):
        raise FlowError('invalid_path', 'Give a project directory without parent traversal', path=arguments['path'])
    if name in {'workspace.init', 'extension.install', 'instance.register', 'project.create'} and 'path' in arguments:
        arguments['path'] = os.path.abspath(request.cwd / arguments['path'])
    if name == 'instance.register':
        path = Path(arguments['path'])
        if path.is_dir():
            path /= 'instance.yaml'
        arguments['path'] = str(path)
        request.capture('manifest', path)
    if name in {'workspace.init', 'extension.install'}:
        from .bundled import releases
        from .registry import capture_package

        if name == 'extension.install' and ('path' in arguments) == ('bundled' in arguments):
            raise FlowError('invalid_arguments', 'Use a package directory or --bundled, exclusively')
        if name == 'workspace.init' and request.core_directory is not None:
            directory = (request.cwd / request.core_directory).resolve()
            packages = [(None, directory, capture_package(directory))]
        elif 'path' in arguments and name == 'extension.install':
            directory = Path(arguments['path'])
            packages = [(None, directory, capture_package(directory))]
        else:
            request.default_core, packages = releases(selected=arguments.get('bundled'))
        for index, (_, directory, captured) in enumerate(packages):
            request.package_sources.append(directory)
            for relative, raw in sorted(captured.items()):
                request.capture(f'package:{index}:{relative}', directory / relative, raw)
    if name in {'material.open', 'material.save'}:
        from .paths import local_path
        if request.session is None:
            raise FlowError('session_required', 'Open a session and supply --session for file edits')
        arguments['path'] = local_path(arguments['path']).as_posix()
    if name == 'material.place':
        arguments['draft'] = os.path.abspath(request.cwd / arguments['draft'])
        request.capture('draft', arguments['draft'])
    if name == 'work.finish' and 'publish' in arguments:
        publication = arguments['publish']
        if not isinstance(publication, dict) or not isinstance(publication.get('draft'), str) or not publication['draft']:
            raise FlowError('invalid_arguments', 'Publication request must include a draft path', field='publish.draft')
        request.capture('draft', publication['draft'])
    if name == 'diagnostic.report':
        arguments['output'] = os.path.abspath(request.cwd / arguments['output'])


def _upgrade_input(request: Request) -> None:
    from .registry import exact, name

    arguments = request.arguments
    fields = {'from_package', 'to_package', 'instances', 'candidates'} & arguments.keys()
    if 'rollback' in arguments:
        if fields or not arguments['rollback']:
            raise FlowError('invalid_arguments', '--rollback must be used alone with an exact receipt ID')
        return
    if not {'from_package', 'to_package', 'instances'} <= fields:
        raise FlowError('invalid_arguments', 'Provide --from, --to and at least one --instance')
    old, new = (exact(arguments[key]) for key in ('from_package', 'to_package'))
    if old == new or old.split('@', 1)[0] != new.split('@', 1)[0]:
        raise FlowError('invalid_arguments', '--from and --to must be different versions of the same package')
    instances = sorted(name(value, 'instance ID') for value in arguments['instances'])
    if len(instances) != len(set(instances)):
        raise FlowError('invalid_arguments', 'Each selected instance may appear only once')
    arguments['instances'] = instances
    selected = set()
    for candidate in arguments.pop('candidates', []):
        identifier, separator, path = candidate.partition('=')
        if not separator or identifier not in instances or not path or identifier in selected:
            raise FlowError('invalid_arguments', 'Each --candidate must name a different selected instance as ID=FILE',
                            candidate=candidate)
        selected.add(identifier)
        request.capture(f'candidate:{identifier}', os.path.abspath(request.cwd / path))
