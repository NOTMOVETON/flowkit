"""Execution helpers for compiled, scoped skill catalogues."""
from pathlib import Path

from . import packages, materials
from .storage_error import FlowError
from .yamlio import load


def process(engine, settings):
    return settings.get('process', engine.store.get('package', settings['package'])['manifest']['process'])


def is_catalog(value):
    return isinstance(value, dict) and 'definitions' in value and 'skills' in value


def pin(engine, settings, config=None, base=None):
    value = process(engine, settings)
    if config and 'process' in config:
        from .catalog import compile_process
        package = engine.store.get('package', settings['package'])
        def read(path):
            if path.startswith('package:'):
                name = path[len('package:'):]
                if name not in package['files']:
                    raise FlowError(f'Unknown package resource: {name}')
                return package['files'][name]
            target = (base / path).resolve()
            if Path(path).is_absolute() or not target.is_relative_to(base.resolve()):
                raise FlowError('Process resources must remain within the instance directory')
            return target.read_text(encoding='utf-8')
        value = compile_process(load(read(config['process'])), read)
        settings['process_origin'] = {'kind': 'local', 'directory': str((base / config['process']).parent.resolve())}
    if is_catalog(value):
        settings['process'] = value
    return settings


def select(value, skill=None):
    if skill is None:
        if len(value['skills']) != 1:
            raise FlowError('Select a skill explicitly')
        skill = value['skills'][0]
    if skill not in value['definitions'] or skill not in value['skills']:
        raise FlowError(f'Unknown or unavailable skill: {skill}')
    return skill


def definition(engine, settings, skill):
    value = process(engine, settings)
    if not is_catalog(value):
        raise FlowError('Skill call source must provide a process catalogue')
    if skill not in value['definitions']:
        raise FlowError(f'Unknown skill: {skill}')
    return value['definitions'][skill]


def edge(engine, settings, instance, skill, alias):
    item = definition(engine, settings, skill).get('calls', {}).get(alias)
    if item is None:
        raise FlowError(f'Connection is not enabled for skill {skill}: {alias}')
    source = item.get('source')
    target_instance = instance
    if source and 'instance' in source:
        target_instance = source['instance']
        target = engine._instance_settings(target_instance)
    elif source:
        target_instance = None
        target = packages.configure(engine.store, source['package'], {}, Path.cwd())
        pin(engine, target)
    else:
        target = settings
    name = item['use']
    target_definition = definition(engine, target, name)
    unknown = set(item.get('bind', {})) - target_definition['contract']['inputs'].keys()
    if unknown:
        raise FlowError(f'Bindings name undeclared skill inputs: {sorted(unknown)}')
    return target, target_instance, name, item


def card(engine, settings, instance, skill, alias, *, detail=True):
    target, target_instance, name, item = edge(engine, settings, instance, skill, alias)
    result = public_definition(definition(engine, target, name), detail=detail)
    result.update(skill=name, use=name, extension=target['package'], instance=target_instance, available=True)
    if detail and 'caller' in item:
        result['instructions'] = [instruction_layer(engine, settings, instance, item['caller'])]
    return result


def public_definition(item, *, detail):
    result = {key: item[key] for key in ('description', 'contract')}
    if not detail:
        result['contract'] = {side: {name: {'required': field['required']}
                                    for name, field in fields.items()}
                              for side, fields in item['contract'].items()}
        result['calls'] = {alias: {'use': call['use']} for alias, call in item.get('calls', {}).items()}
    return result


def cards(engine, settings, instance, skill):
    result = {}
    for alias in definition(engine, settings, skill).get('calls', {}):
        try:
            result[alias] = card(engine, settings, instance, skill, alias, detail=False)
            result[alias].pop('calls')
            if instance:
                result[alias]['describe'] = {'operation': 'connection.describe', 'args': {'instance': instance, 'caller_skill': skill, 'connection': alias}}
        except (FlowError, OSError, UnicodeError) as exc:
            result[alias] = {'available': False, 'error': str(exc)}
    return result


def context(engine, settings, instance, skill):
    item = definition(engine, settings, skill)
    package = engine.store.get('package', settings['package'])
    ontology = {name: value.get('description', name) for name, value in package['manifest']['material_types'].items()}
    layers = [{'source': f"{package['id']}/{path}", 'text': package['files'][path]} for path in package['manifest'].get('instructions', [])]
    layers.extend({'source': item['path'], 'text': item['content'], 'digest': item['digest']} for item in settings['instructions'].get('worker', []))
    layers.append(instruction_layer(engine, settings, instance, item['instructions']))
    return {'package': settings['package'], 'skill': skill, 'description': item['description'],
            'contract': item['contract'], 'instructions': layers,
            'connections': cards(engine, settings, instance, skill), 'material_types': ontology,
            'material_describe': {'operation': 'material.describe', 'args': {'extension': settings['package']}, 'required': ['type']},
            'parameters': settings['parameters'], 'parameter_files': settings['files'],
            'instance_directory': engine._instance_directory(instance), 'instance_files': engine._instance_files(instance)}


def instruction_layer(engine, settings, instance, layer):
    source = layer['source'].split('#', 1)[0]
    if not source.startswith('package:') and settings.get('process_origin', {}).get('kind') == 'local':
        path = Path(engine._instance_directory(instance)) / source
    else:
        name, version = settings['package'].split('@', 1)
        path, source_kind = packages.source_file(engine.store, settings['package'], source.removeprefix('package:'))
        return {**layer, 'file': str(path), 'source_kind': source_kind, 'package_source': settings['package'] + '/' + source.removeprefix('package:')}
    return {**layer, 'file': str(path), 'source_kind': 'original source'}


def validate_contract(value, fields, label):
    # Prose contracts guide the executor; they do not imply a JSON schema.
    if label == 'Result' and any(item.get('required') for item in fields.values()) and value is None:
        raise FlowError('Result is required by the skill contract')


def relative_path(value):
    from pathlib import PurePosixPath
    if (not isinstance(value, str) or not value or PurePosixPath(value).is_absolute()
            or '..' in PurePosixPath(value).parts or '\\' in value or ':' in value
            or any(char in value for char in '*?[]')):
        raise FlowError(f'Unsafe binding resource: {value}')
    return value


def compile_layout(source, files):
    relative_path(source)
    if source not in files:
        raise FlowError(f'Missing layout resource: {source}')
    document = load(files[source])
    if not isinstance(document, dict) or not isinstance(document.get('roles'), dict):
        raise FlowError('Layout requires a roles mapping')
    # Existing descriptive layout roles may contain patterns; bound roles are
    # validated more strictly when selected.
    return {'source': source, 'roles': document['roles']}


def safe_target(base, name):
    relative_path(name)
    root = Path(base).resolve()
    target = (root / name).resolve()
    if not target.is_relative_to(root):
        raise FlowError(f'Binding resource escapes its directory: {name}')
    return target


def instance_layout(package, config, base):
    layout = package['manifest'].get('layout', {})
    if 'layout' not in config:
        return layout
    source = config['layout']
    overrides = compile_layout(source, {source: safe_target(base, source).read_text(encoding='utf-8')})['roles']
    roles = dict(layout.get('roles', {}))
    for name, override in overrides.items():
        original = roles.get(name)
        if not isinstance(original, dict) or not isinstance(override, dict):
            raise FlowError(f'Unknown or invalid instance layout role: {name}')
        fields = original.keys() & {'directory', 'reference'}
        if len(fields) != 1 or override.keys() != fields:
            raise FlowError(f'Instance layout role must override its existing path: {name}')
        safe_target(base, override[next(iter(fields))])
        roles[name] = {**original, **override}
    return {**layout, 'roles': roles}


def bound_input(engine, settings, instance, item, supplied):
    import copy
    bindings = item.get('bind', {})
    if not bindings:
        return supplied
    if supplied is None:
        supplied = {}
    if not isinstance(supplied, dict):
        supplied = {'input': supplied}
    overlap = set(bindings) & supplied.keys()
    if overlap:
        raise FlowError(f'Explicit inputs cannot override bound inputs: {sorted(overlap)}')
    package = engine.store.get('package', settings['package'])
    result = copy.deepcopy(supplied)
    for name, binding in bindings.items():
        if not isinstance(binding, dict) or not ({'from_file', 'from_layout'} & binding.keys()):
            result[name] = copy.deepcopy(binding)
            continue
        if 'from_file' in binding:
            reference = binding['from_file']
            if reference.startswith('package:'):
                path = relative_path(reference.removeprefix('package:'))
                files = package['files']
                if path not in files:
                    raise FlowError(f'Missing binding resource: {path}')
                result[name] = files[path]
            elif settings.get('process_origin', {}).get('kind') == 'local':
                base = settings['process_origin']['directory']
                target = safe_target(base, reference)
                try:
                    result[name] = target.read_text(encoding='utf-8')
                except (OSError, UnicodeError) as exc:
                    raise FlowError(f'Missing binding resource: {reference}') from exc
            else:
                base = Path(package['manifest'].get('process_source', '')).parent
                path = (base / relative_path(reference)).as_posix()
                if path not in package['files']:
                    raise FlowError(f'Missing binding resource: {path}')
                result[name] = package['files'][path]
            continue
        role_name = binding['from_layout']
        if instance is None:
            raise FlowError('Layout bindings require a caller instance')
        config, base, _ = engine._config(instance)
        layout = instance_layout(package, config, base)
        role = layout.get('roles', {}).get(role_name)
        if not isinstance(role, dict) or ('reference' in role) == ('directory' in role):
            raise FlowError(f'Missing or invalid layout role: {role_name}')
        field = 'reference' if 'reference' in role else 'directory'
        target = safe_target(base, role[field])
        value = {'instance': instance}
        if field == 'reference':
            try:
                text = target.read_text(encoding='utf-8')
                content = load(text) if target.suffix.lower() in {'.yaml', '.yml'} else text
            except (OSError, UnicodeError) as exc:
                raise FlowError(f'Missing layout reference: {role[field]}') from exc
            value.update(path=role[field], content=content)
        else:
            if target.exists() and not target.is_dir():
                raise FlowError(f'Layout directory is not a directory: {role[field]}')
            folders = []
            if target.exists():
                for child in sorted(target.iterdir()):
                    if not child.resolve().is_relative_to(Path(base).resolve()):
                        raise FlowError('Layout subfolder escapes instance directory')
                    if child.is_dir():
                        folders.append(child.name)
            value.update(directory=role[field], subfolders=folders)
        if 'instructions' in role:
            path = (Path(layout['source']).parent / relative_path(role['instructions'])).as_posix()
            if path not in package['files']:
                raise FlowError(f'Missing layout instructions: {path}')
            value['instructions'] = {'source': f"{package['id']}/{path}", 'text': package['files'][path]}
        result[name] = value
    return result
