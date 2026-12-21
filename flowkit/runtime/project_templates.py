"""Compile project templates from immutable package files, without registering a project."""
from __future__ import annotations

from pathlib import Path
import re

from .definitions import keys, string, unique
from .errors import FlowError
from .ownership import overlaps
from .paths import local_path, utf8
from .protected import protected_paths
from .registry import PackageRecord, Registry, mapping, name
from .state import Snapshot
from .yamlio import dump, load


_RESERVED = {'.git', '.flowkit'}


def _path(value: str) -> str:
    path = local_path(value)
    if str(path) != value or _RESERVED.intersection(path.parts):
        raise FlowError('invalid_path', f'Expected a canonical project path: {value!r}', path=value)
    return value


def _merge(config: dict, fragment: dict, label: str) -> None:
    for key, value in fragment.items():
        if key not in config:
            config[key] = value
        elif isinstance(value, dict) and isinstance(config[key], dict):
            _merge(config[key], value, f'{label}.{key}')
        else:
            raise FlowError('invalid_declaration', f'Conflicting project settings: {label}.{key}')


def _language(spec: dict, value: str | None) -> str | None:
    question = spec.get('language_question')
    if question is None:
        if value is not None:
            raise FlowError('invalid_arguments', 'This template does not accept --language', field='language')
        return None
    language = value.strip(' ') if value else ''
    if len(language) > 64 or not re.fullmatch(r'[^\W_]+(?:[ -][^\W_]+)*', language):
        raise FlowError('invalid_arguments', f'{question} (--language)', field='language')
    return language


def _compile(registry: Registry, package: str, template: str, spec: dict, project_id: str,
             language: str | None = None) -> dict[str, bytes]:
    label = f'project_templates.{template}'
    keys(spec, {'description', 'config', 'files', 'language_question'}, label)
    if 'language_question' in spec:
        string(spec['language_question'], f'{label}.language_question')
    string(spec.get('description'), f'{label}.description')
    sources = unique(spec.get('config'), f'{label}.config')
    if not sources:
        raise FlowError('invalid_declaration', f'{label}.config requires at least one source')
    config = {}
    for source in sources:
        raw = registry.package_file(package, _path(source))
        fragment = mapping(load(raw, source=f'{package}/{source}'), source)
        reserved = {'id', 'extension', 'parent', 'connections'} & fragment.keys()
        if reserved:
            raise FlowError('invalid_declaration', f'{source} cannot preset {min(reserved)}')
        _merge(config, fragment, label)

    files = {}

    def add(path: str, content: str) -> None:
        destination = _path(path)
        if any(overlaps(Path(destination), Path(other)) for other in files):
            raise FlowError('resource_overlap', f'Overlapping template destination: {path}', path=path)
        files[destination] = content.encode('utf-8')

    add('instance.yaml', dump({'id': project_id, 'extension': package, **config}))
    uses_language = False
    for path, entry in mapping(spec.get('files'), f'{label}.files').items():
        item = mapping(entry, path)
        keys(item, {'source', 'description'}, path)
        string(item.get('description'), f'{path}.description')
        source = _path(item.get('source'))
        text = utf8(registry.package_file(package, source), source)
        if '{{language}}' in text:
            uses_language = True
            if language is not None:
                text = text.replace('{{language}}', language)
        add(path, text.replace('{{project}}', project_id))
    if uses_language != ('language_question' in spec):
        raise FlowError('invalid_declaration', label + ' requires both language_question and {{language}} or neither')

    resources = mapping(config.get('resources', {}), 'resources')
    if 'material_map' in resources:
        add(resources['material_map'], dump({'format_version': 2, 'revision': 1, 'files': []}))
    if 'work_tree' in resources:
        add(resources['work_tree'], dump({'format': 2, 'works': {}}))
    for key, plan in mapping(resources.get('roadmaps', {}), 'resources.roadmaps').items():
        name(key, 'roadmap ID')
        add(mapping(plan, key).get('path'), dump({'revision': 1, 'order': [], 'items': {}}))
    return files


def _templates(package: PackageRecord) -> dict:
    return mapping(package['manifest'].get('project_templates', {}), 'project_templates')


def validate_templates(registry: Registry, package: PackageRecord) -> None:
    for key, value in _templates(package).items():
        _compile(registry, package['id'], name(key, 'project template'), mapping(value, key), 'preview')


def templates(registry: Registry, package: str) -> dict:
    return {'package': package, 'templates': _templates(registry.package(package))}


def create(snapshot: Snapshot, package: str, template: str, project_id: str, path: str,
           language: str | None = None) -> dict:
    registry = snapshot.registry
    choices = _templates(registry.package(package))
    if template not in choices:
        raise FlowError('unknown_template', f'No project template {template!r} in {package}', template=template)
    language = _language(choices[template], language)
    files = _compile(registry, package, template, choices[template], name(project_id, 'project ID'), language)
    root = Path(path)
    if (not root.name or _RESERVED.intersection(root.parts) or not root.parent.is_dir()
            or any(p.is_symlink() for p in (root, *root.parents)) or root.exists() and not root.is_dir()):
        raise FlowError('invalid_path', f'Expected a project directory under an existing directory: {root}', path=path)
    for record in registry.instances():
        if record['id'] == project_id or Path(record['root']) == root:
            raise FlowError('instance_conflict', f'Project ID or root already registered by {record["id"]}',
                            instance=record['id'], path=path)
    targets = [root / relative for relative in files]
    protected = protected_paths(snapshot, targets)
    for target in targets:
        if any(overlaps(target, reserved) for reserved in protected):
            raise FlowError('resource_overlap', f'Protected workspace path: {target}', path=str(target))
    # The parent also exists when the project directory is new. The outbox checks
    # the whole set before commit, confines subdirectories and never replaces an existing file.
    for relative, content in files.items():
        registry.store.stage(root.parent, f'{root.name}/{relative}', None, content)
    return {'package': package, 'template': template, 'id': project_id, 'path': path,
            'files': list(files), 'registered': False, **({'language': language} if language else {})}
