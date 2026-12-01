"""Offline JSON Schema evaluation with ontology-document-relative references."""
from __future__ import annotations

from typing import TYPE_CHECKING

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError
from referencing import Registry as SchemaRegistry, Resource as SchemaDocument
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT202012

from .contracts import Data, Owner, Resource, Scope
from .errors import FlowError
from .registry import Registry
from .resolver import Resolver, selector, select as get_pointer, pointer
from .yamlio import load

if TYPE_CHECKING:
    from .state import Snapshot


_MAP_OF_SCHEMAS = {'$defs', 'definitions', 'dependentSchemas', 'patternProperties', 'properties'}
_LIST_OF_SCHEMAS = {'allOf', 'anyOf', 'oneOf', 'prefixItems'}
_SCHEMA = {'additionalItems', 'additionalProperties', 'contains', 'contentSchema', 'else', 'if',
           'items', 'not', 'propertyNames', 'then', 'unevaluatedItems', 'unevaluatedProperties'}


def _address(resource: Resource, path: tuple[str, ...]) -> str:
    location, has_fragment, fragment = resource.address.partition('#')
    parent = pointer(fragment) if has_fragment else ()
    return location + '#' + selector((*parent, *path))


class _Schemas:
    def __init__(self, registry: Registry, scope: Scope, snapshot: Snapshot | None) -> None:
        self.resolver = Resolver(registry)
        self.scope = scope
        self.snapshot = snapshot
        self.documents: dict[str, Data] = {}
        self.visited: set[str] = set()

    def check(self, resource: Resource) -> None:
        if resource.address in self.visited:
            return
        self.visited.add(resource.address)
        location = resource.address.partition('#')[0]
        if location not in self.documents:
            self.documents[location] = (
                self.resolver.registry.parse_yaml(resource.raw, source=location)
                if resource.owner.kind == 'package' else load(resource.raw, source=location)
            )
        try:
            Draft202012Validator.check_schema(resource.value)
        except SchemaError as exc:
            raise FlowError('invalid_schema', f'Invalid schema at {resource.address}: {exc.message}',
                            schema=resource.address, pointer=selector(tuple(map(str, exc.absolute_path)))) from exc
        schema_path = pointer(resource.address.partition('#')[2])
        version = self._normalize(resource.value, resource, ())
        if not schema_path:
            self.documents[location] = version
            return
        parent = get_pointer(self.documents[location], schema_path[:-1], resource.address)
        index = int(schema_path[-1]) if isinstance(parent, list) else schema_path[-1]
        parent[index] = version

    def _normalize(self, value: Data, resource: Resource, path: tuple[str, ...]) -> Data:
        if not isinstance(value, dict):
            return value
        result = {}
        for key, item in value.items():
            current = (*path, key)
            if key in {'$ref', '$dynamicRef'}:
                result[key] = self._reference(item, resource, current)
            elif key in _MAP_OF_SCHEMAS and isinstance(item, dict):
                result[key] = {name: self._normalize(schema, resource, (*current, name))
                               for name, schema in item.items()}
            elif key in _LIST_OF_SCHEMAS and isinstance(item, list):
                result[key] = [self._normalize(schema, resource, (*current, str(index)))
                               for index, schema in enumerate(item)]
            elif key in _SCHEMA:
                result[key] = self._normalize(item, resource, current)
            else:
                result[key] = item
        return result

    def _reference(self, value: str, resource: Resource, path: tuple[str, ...]) -> str:
        if not isinstance(value, str) or not value.startswith(('#', 'pkg:')):
            raise FlowError('invalid_schema_reference', f'Unsupported offline schema reference: {value!r}',
                            schema=resource.address, address=_address(resource, path), reference=value)
        try:
            ref = self.resolver.resolve(value, resource.owner, self.scope, self.snapshot)
        except FlowError as exc:
            raise FlowError(exc.code, f'Invalid reference {value!r} in {resource.address}: {exc.message}',
                            **{**exc.details, 'schema': resource.address,
                               'reference': value, 'reference_at': _address(resource, path)}) from exc
        self.check(ref)
        return ref.address

    def validator(self, address: str) -> Draft202012Validator:
        registry = SchemaRegistry().with_resources(
            (key, SchemaDocument.from_contents(value, default_specification=DRAFT202012))
            for key, value in self.documents.items()
        )
        return Draft202012Validator({'$ref': address}, registry=registry, format_checker=FormatChecker(formats=['uuid']))


def check_schema(resource: Resource, registry: Registry, scope: Scope | None = None,
                 snapshot: Snapshot | None = None) -> None:
    _Schemas(registry, scope or Scope(), snapshot).check(resource)


def validate(value: Data, address: str, owner: Owner | None, scope: Scope, snapshot: Snapshot) -> None:
    resource = Resolver(snapshot.registry).resolve(address, owner, scope, snapshot)
    validate_schema(value, resource, scope, snapshot)


def validate_schema(value: Data, resource: Resource, scope: Scope, snapshot: Snapshot) -> None:
    engine = _Schemas(snapshot.registry, scope, snapshot)
    engine.check(resource)
    try:
        error = next(engine.validator(resource.address).iter_errors(value), None)
    except Unresolvable as exc:
        raise FlowError('invalid_schema_reference', f'Cannot resolve schema {resource.address}: {exc}',
                        schema=resource.address) from exc
    except RecursionError as exc:
        raise FlowError('schema_validation', f'Schema recursion did not terminate for {resource.address}',
                        schema=resource.address, reason='recursion_limit') from exc
    if error is not None:
        raise FlowError('schema_validation', f'{resource.address}: {error.message}', schema=resource.address,
                        pointer=selector(tuple(map(str, error.absolute_path))))
