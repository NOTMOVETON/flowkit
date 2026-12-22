"""Read and capture explicitly catalogued package snapshots."""
from __future__ import annotations

from pathlib import Path

from .contracts import Data
from .errors import FlowError
from .paths import local_path, read_file
from .registry import capture_package, exact, mapping
from .yamlio import load


ROOT = Path(__file__).parent.parent / 'bundled'


def catalog() -> tuple[str, dict[str, Data]]:
    declaration = mapping(load(read_file(ROOT, 'catalog.yaml'), source=str(ROOT / 'catalog.yaml')), 'bundled catalog')
    paths = mapping(declaration.get('packages'), 'bundled packages')
    default = exact(declaration.get('default'))
    if default not in paths:
        raise FlowError('invalid_declaration', 'Bundled default does not name a catalogued package', package=default)
    return default, paths


def capture_release(key: str, paths: dict[str, Data]) -> tuple[Path, dict[str, bytes]]:
    if exact(key) not in paths:
        raise FlowError('unknown_bundled_package', f'No bundled release {key}', package=key, available=sorted(paths))
    relative = local_path(paths[key])
    source = ROOT.resolve() / relative
    if source.resolve() != source:
        raise FlowError('invalid_path', f'Bundled package path is a symbolic link: {source}', path=str(source))
    files = capture_package(source)
    manifest = mapping(load(files.get('extension.yaml', b''), source=str(source / 'extension.yaml')), 'extension.yaml')
    observed = f"{manifest.get('id')}@{manifest.get('version')}"
    if observed != key:
        raise FlowError('invalid_declaration', f'Bundled manifest identity differs from {key}', package=key, actual=observed)
    return source, files
