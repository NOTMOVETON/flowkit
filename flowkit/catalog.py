"""Compile portable process catalogues and their Markdown contracts."""
from pathlib import PurePosixPath
import re
import unicodedata

from .storage_error import FlowError
from .yamlio import load


def resource(reference, read_resource):
    if not isinstance(reference, str) or not reference.strip():
        raise FlowError("Catalogue resource must be a nonempty path")
    path, _, anchor = reference.partition('#')
    checked = path.removeprefix('package:')
    if (not checked or PurePosixPath(checked).is_absolute() or '..' in PurePosixPath(checked).parts
            or '\\' in checked or ':' in checked):
        raise FlowError(f"Unsafe catalogue resource: {reference}")
    try:
        text = read_resource(path)
    except (KeyError, OSError) as exc:
        raise FlowError(f"Missing catalogue resource: {path}") from exc
    if not isinstance(text, str):
        raise FlowError(f"Catalogue resource is not text: {path}")
    if anchor:
        headings = []
        counts = {}
        fence = False
        for match in re.finditer(r'(?m)^.*$', text):
            line = match.group()
            if re.match(r'^\s*(```|~~~)', line):
                fence = not fence
            heading = re.match(r'^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$', line)
            if heading and not fence:
                title = heading[2]
                slug = unicodedata.normalize('NFC', title.lower())
                slug = re.sub(r'[^\w\s-]', '', slug)
                slug = re.sub(r'\s', '-', slug)
                count = counts.get(slug, 0)
                counts[slug] = count + 1
                if count:
                    slug += f'-{count}'
                headings.append((slug, len(heading[1]), match.start(), match.end()))
        selected = next((h for h in headings if h[0] == anchor), None)
        if selected is None:
            raise FlowError(f"Missing Markdown heading: {reference}")
        end = next((h[2] for h in headings if h[2] > selected[2] and h[1] <= selected[1]), len(text))
        text = text[selected[3]:end].strip()
    if not text.strip():
        raise FlowError(f"Empty catalogue resource: {reference}")
    return {'source': reference, 'text': text}


def names(value, label):
    if (not isinstance(value, list) or any(not isinstance(n, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', n) for n in value)
            or len(set(value)) != len(value)):
        raise FlowError(f"{label} must be a list of unique names")
    return value


def compile_process(document, read_resource):
    """Resolve instructions and prose contracts, retaining private call declarations."""
    if not isinstance(document, dict):
        raise FlowError('Process catalogue must be an object')
    entries = names(document.get('skills'), 'Process skills')
    if not entries:
        raise FlowError('Process catalogue must declare skills')
    if set(document) != {'skills', *entries}:
        raise FlowError('Process catalogue definitions must match declared skills')
    if 'skills' in entries:
        raise FlowError('Reserved skill name: skills')
    definitions = {}
    for name in entries:
        block = document[name]
        if not isinstance(block, dict):
            raise FlowError(f'Skill {name} must be an object')
        instruction = resource(block.get('instructions'), read_resource)
        description = block.get('description', name)
        if instruction['text'].startswith('---'):
            parts = re.split(r'(?m)^---[ \t]*\r?$', instruction['text'], maxsplit=2)
            if len(parts) == 3:
                metadata = load(parts[1])
                if isinstance(metadata, dict):
                    description = block.get('description', metadata.get('description', name))
                instruction['text'] = parts[2].strip()
        if not isinstance(description, str) or not description.strip() or not instruction['text']:
            raise FlowError(f'Skill {name} requires nonempty description and instructions')
        contract = {}
        fields = set()
        for side in ('inputs', 'outputs'):
            contract[side] = {}
            for field in names(block.get(side, []), f'{name}.{side}'):
                if field in fields or field in {'instructions', 'description', 'inputs', 'outputs', 'skills'}:
                    raise FlowError(f'Duplicate or reserved field name: {name}.{field}')
                fields.add(field)
                declaration = block.get(field)
                if (not isinstance(declaration, dict) or set(declaration) != {'required', 'meaning', 'format'}
                        or not isinstance(declaration['required'], bool)):
                    raise FlowError(f'{name}.{field} requires required, meaning and format')
                contract[side][field] = {'required': declaration['required'], **{
                    key: resource(declaration[key], read_resource)['text'] for key in ('meaning', 'format')}}
        calls = {}
        aliases = names(block.get('skills', []), f'{name}.skills')
        if set(aliases).intersection({'instructions', 'description', 'inputs', 'outputs', 'skills'}):
            raise FlowError(f'Skill {name} has reserved call names')
        if fields.intersection(aliases):
            raise FlowError(f'Skill {name} has overlapping field and call names')
        for alias in aliases:
            call = block.get(alias)
            if not isinstance(call, dict) or not set(call) <= {'use', 'source', 'caller', 'bind'}:
                raise FlowError(f'Invalid nested skill: {name}.{alias}')
            use = call.get('use')
            if not isinstance(use, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', use):
                raise FlowError(f'Nested skill {name}.{alias} requires use')
            compiled = {'use': use}
            if 'source' in call:
                source = call['source']
                if not isinstance(source, dict) or len(source) != 1 or not set(source) <= {'package', 'instance'}:
                    raise FlowError(f'Invalid skill source: {name}.{alias}')
                kind, target = next(iter(source.items()))
                pattern = r'[a-z][a-z0-9-]*@(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)' if kind == 'package' else r'[a-zA-Z0-9][a-zA-Z0-9_-]*'
                if not isinstance(target, str) or not re.fullmatch(pattern, target):
                    raise FlowError(f'Invalid skill source: {name}.{alias}')
                compiled['source'] = dict(source)
            elif use not in entries:
                raise FlowError(f'Unknown local skill: {use}')
            if 'caller' in call:
                compiled['caller'] = resource(call['caller'], read_resource)
            if 'bind' in call:
                bindings = call['bind']
                if not isinstance(bindings, dict):
                    raise FlowError(f'Invalid bindings: {name}.{alias}')
                names(list(bindings), f'{name}.{alias}.bind')
                for destination, binding in bindings.items():
                    if isinstance(binding, dict) and ({'from_file', 'from_layout'} & binding.keys()):
                        if len(binding) != 1:
                            raise FlowError(f'Invalid binding: {name}.{alias}.{destination}')
                        key, reference = next(iter(binding.items()))
                        if not isinstance(reference, str) or not reference.strip():
                            raise FlowError('Binding source must be a nonempty string')
                        if key == 'from_file':
                            # Validate paths now, but read their current contents at invocation.
                            resource(reference, lambda path: 'binding')
                    compiled.setdefault('bind', {})[destination] = binding
            calls[alias] = compiled
        if set(block) - {'instructions', 'description', 'inputs', 'outputs', 'skills', *fields, *aliases}:
            raise FlowError(f'Unknown declarations in skill {name}')
        definitions[name] = {'description': description, 'instructions': instruction, 'contract': contract, 'calls': calls}
    return {'skills': list(entries), 'definitions': definitions}
