"""YAML documents with unambiguous string keys and textual dates."""

import yaml
from .storage_error import FlowError


class Loader(yaml.SafeLoader):
    yaml_implicit_resolvers = {
        key: [(tag, pattern) for tag, pattern in values if tag != "tag:yaml.org,2002:timestamp"]
        for key, values in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }


def mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str) or key in result:
            raise FlowError(f"YAML keys must be unique strings: {key!r}")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)


class Dumper(yaml.SafeDumper):
    pass


def multiline_string(dumper, value):
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


Dumper.add_representer(str, multiline_string)


def load(text):
    try:
        return yaml.load(text, Loader=Loader)
    except yaml.YAMLError as exc:
        raise FlowError(f"Invalid YAML: {exc}") from exc


def dump(value, canonical=False):
    return yaml.dump(value, Dumper=Dumper, allow_unicode=True, sort_keys=canonical, width=100)
