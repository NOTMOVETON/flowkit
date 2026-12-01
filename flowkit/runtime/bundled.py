"""Read and capture explicitly catalogued package snapshots."""
from __future__ import annotations

from pathlib import Path

from .errors import FlowError
from .paths import local_path, read_file
from .registry import capture_package, dependencies, exact, mapping
from .yamlio import load


ROOT = Path(__file__).parent.parent / 'bundled'


def releases(*, selected: str | None = None) -> tuple[str, list[tuple[str, Path, dict[str, bytes]]]]:
    catalog = mapping(load(read_file(ROOT, 'catalog.yaml'), source=str(ROOT / 'catalog.yaml')), 'bundled catalog')
    paths = mapping(catalog.get('packages'), 'bundled packages')
    default = exact(catalog.get('default'))
    if default not in paths:
        raise FlowError('invalid_declaration', 'Bundled default does not name a catalogued package', package=default)
    if selected is not None and exact(selected) not in paths:
        raise FlowError('unknown_bundled_package', f'No bundled release {selected}', package=selected, available=sorted(paths))

    ordered = {}
    visiting = set()

    def capture(key: str) -> None:
        if key in ordered:
            return
        if key in visiting:
            raise FlowError('invalid_dependencies', f'Bundled dependency cycle at {key}', package=key)
        visiting.add(key)
        relative = local_path(paths[key])
        source = ROOT.resolve() / relative
        if source.resolve() != source:
            raise FlowError('invalid_path', f'Bundled package path is a symbolic link: {source}', path=str(source))
        files = capture_package(source)
        manifest = mapping(load(files.get('extension.yaml', b''), source=str(source / 'extension.yaml')), 'extension.yaml')
        observed = f"{manifest.get('id')}@{manifest.get('version')}"
        if observed != key:
            raise FlowError('invalid_declaration', f'Bundled manifest identity differs from {key}', package=key, actual=observed)
        if selected is None:
            for dependency in dependencies(manifest.get('dependencies', [])):
                if dependency in paths:
                    capture(dependency)
        ordered[key] = (key, source, files)
        visiting.remove(key)

    for key in [selected] if selected is not None else paths:
        capture(exact(key))
    return default, list(ordered.values())
