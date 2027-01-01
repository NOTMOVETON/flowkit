"""Which parts of the kernel may know which others. The tables below are the rules."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import pytest

import flowkit
from flowkit.kernel import api

PACKAGE = Path(flowkit.__file__).resolve().parent
KERNEL = PACKAGE / "kernel"
ADAPTERS = PACKAGE / "adapters"

# An area is a folder or a module directly in flowkit/kernel. It may import only from lower layers;
# areas on one line do not know each other.
LAYERS = (
    {"errors"},
    {"io"},
    {"fields", "schema"},
    {"config"},
    {"extensions"},
    {"project"},
    {"storage", "secrets"},
    {"state", "search"},
    {"context"},
    {"sessions"},
    {"operations", "programs"},
    {"hooks", "feedback"},
    {"commands"},
    {"api"},
)
# These areas are replaced as a whole. The others see only their module ``api``.
REPLACEABLE = {"storage", "state", "search"}
# The composition root: it alone names the implementations of replaceable areas.
ROOT = "api"

LEVEL = {area: level for level, areas in enumerate(LAYERS) for area in areas}


@dataclass(frozen=True)
class Import:
    """One imported module or name, with the dotted path of the importing module."""

    importer: str
    module: str
    name: str | None
    typing_only: bool

    def __str__(self) -> str:
        return f"{self.importer} imports {self.module}{f': {self.name}' if self.name else ''}"


def sources(folder: Path) -> list[tuple[str, ast.Module]]:
    """Return every module below a folder by its dotted path."""
    return [(".".join(path.relative_to(PACKAGE.parent).with_suffix("").parts), ast.parse(path.read_text("utf-8")))
            for path in sorted(folder.rglob("*.py"))]


def is_module(dotted: str) -> bool:
    path = PACKAGE.parent.joinpath(*dotted.split("."))
    return path.is_dir() or path.with_suffix(".py").is_file()


def imports(importer: str, tree: ast.Module) -> Iterator[Import]:
    """Resolve the imports of a module, wherever in it they are."""
    typing_only = {id(inner) for node in ast.walk(tree)
                   if isinstance(node, ast.If) and ast.unparse(node.test) == "TYPE_CHECKING"
                   for statement in node.body for inner in ast.walk(statement)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield Import(importer, alias.name, None, id(node) in typing_only)
        elif isinstance(node, ast.ImportFrom):
            # ``__init__`` counts as a name here, so one dot is the folder of the file in both cases.
            package = importer.split(".")[:-node.level] if node.level else []
            module = ".".join([*package, *([node.module] if node.module else [])])
            for alias in node.names:
                inner = f"{module}.{alias.name}"
                found = (inner, None) if module.startswith("flowkit") and is_module(inner) else (module, alias.name)
                yield Import(importer, *found, id(node) in typing_only)


def kernel_path(module: str) -> list[str]:
    """Return the path inside the kernel, starting with the area; empty for any other module."""
    return module.split(".")[2:] if module.startswith("flowkit.kernel.") else []


def crossing(item: Import) -> tuple[str, list[str]] | None:
    """Return the importing area and the imported path when an import crosses the border of an area."""
    area, target = (kernel_path(item.importer) or ["__init__"])[0], kernel_path(item.module)
    return (area, target) if target and target[0] != area else None


def names_only_the_type_of_the_kernel(item: Import) -> bool:
    """Every area gets the kernel as an argument, so each may name its type."""
    return item.typing_only and (item.module, item.name) == ("flowkit.kernel.api", "Kernel")


KERNEL_IMPORTS = [item for name, tree in sources(KERNEL) for item in imports(name, tree)]


def test_every_area_has_a_layer():
    areas = {path.stem for path in KERNEL.iterdir() if path.is_dir() or path.suffix == ".py"}
    assert areas - {"__init__", "__pycache__"} == set(LEVEL)


def test_an_area_imports_only_lower_layers():
    wrong = [str(item) for item in KERNEL_IMPORTS if (crossed := crossing(item))
             and not names_only_the_type_of_the_kernel(item) and LEVEL[crossed[1][0]] >= LEVEL[crossed[0]]]
    assert not wrong


def test_the_kernel_knows_nothing_outside_itself():
    wrong = [str(item) for item in KERNEL_IMPORTS
             if item.module.split(".")[0] == "flowkit" and not kernel_path(item.module)]
    assert not wrong


def test_a_replaceable_area_is_known_only_by_its_public_module():
    wrong = [str(item) for item in KERNEL_IMPORTS if (crossed := crossing(item)) and crossed[0] != ROOT
             and crossed[1][0] in REPLACEABLE | {"secrets"} and crossed[1][1:] != ["api"]]
    assert not wrong


def test_private_names_stay_in_their_module():
    wrong = [str(item) for item in KERNEL_IMPORTS if item.module.startswith("flowkit")
             and any(part.startswith("_") for part in (*item.module.split("."), item.name or ""))]
    assert not wrong


def test_wrappers_import_only_the_boundary_of_the_kernel():
    allowed = ("flowkit.kernel.api", "flowkit.adapters")
    wrong = [str(item) for name, tree in sources(ADAPTERS) for item in imports(name, tree)
             if item.module.startswith("flowkit") and not f"{item.module}.".startswith(tuple(f"{x}." for x in allowed))
             and (item.module, item.name) != ("flowkit", "__version__")]
    assert not wrong


def test_wrappers_use_only_the_exported_names():
    used = {(name, node.attr) for name, tree in sources(ADAPTERS) for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "api"}
    assert used and not {(name, attribute) for name, attribute in used if attribute not in api.__all__}


# Module-level state: values are constants. A dictionary may be written down as it is, because JSON
# Schema needs one, but nothing may change it.
CONTAINERS = {"dict", "list", "set", "defaultdict", "deque", "Counter", "OrderedDict", "ChainMap", "count",
              "WeakKeyDictionary", "WeakValueDictionary"}
CHANGES = {"add", "append", "appendleft", "clear", "discard", "extend", "insert", "pop", "popitem", "remove",
           "setdefault", "sort", "update"}


def mutable(value: ast.expr) -> bool:
    if isinstance(value, ast.Call):
        return ast.unparse(value.func).rpartition(".")[2] in CONTAINERS
    return (isinstance(value, (ast.List, ast.Set, ast.ListComp, ast.SetComp, ast.DictComp))
            or isinstance(value, ast.Dict) and not value.keys)


def local_names(function: ast.AST) -> set[str]:
    """Return the names a function binds itself."""
    return ({node.arg for node in ast.walk(function) if isinstance(node, ast.arg)}
            | {node.id for node in ast.walk(function) if isinstance(node, ast.Name)
               and isinstance(node.ctx, ast.Store)})


def changed_names(tree: ast.AST) -> set[str]:
    """Return the plain names whose value is changed in place."""
    found = set()
    for node in ast.walk(tree):
        target = None
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in CHANGES:
            target = node.func.value
        elif isinstance(node, (ast.Subscript, ast.Attribute)) and isinstance(node.ctx, (ast.Store, ast.Del)):
            target = node.value
        while isinstance(target, (ast.Subscript, ast.Attribute)):
            target = target.value
        if isinstance(target, ast.Name):
            found.add(target.id)
    return found


def module_state(tree: ast.Module) -> list[str]:
    """Return what makes a module remember something between calls."""
    constants, wrong = {alias.asname or alias.name for node in tree.body
                        if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in node.names}, []
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            names = {inner.id for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
                     for inner in ast.walk(target) if isinstance(inner, ast.Name)}
            constants |= names
            if mutable(node.value) and names != {"__all__"}:
                wrong += [f"{name} is a mutable container" for name in names]
        elif isinstance(node, ast.AugAssign):
            wrong.append(f"{ast.unparse(node.target)} is assigned twice")
        elif not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            wrong += [f"{name} is changed" for name in changed_names(node)]
    for node in ast.walk(tree):
        if isinstance(node, ast.Global):
            wrong += [f"{name} is global" for name in node.names]
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            wrong += [f"{name} is changed in {node.name}"
                      for name in (changed_names(node) & constants) - local_names(node)]
    return wrong


def test_no_module_keeps_state():
    assert not {name: wrong for name, tree in sources(KERNEL) if (wrong := module_state(tree))}


@pytest.mark.parametrize("text", [
    "CACHE = {}", "CACHE: dict = dict()", "SEEN = set()", "ITEMS = [1]", "import itertools\nIDS = itertools.count()",
    "KNOWN = {'a': 1}\ndef learn(name):\n    KNOWN[name] = 1", "KNOWN = {'a': 1}\nKNOWN.update(b=2)",
    "_last = None\ndef keep(value):\n    global _last\n    _last = value",
    "from other import TABLE\ndef learn():\n    TABLE.setdefault('a', {})['b'] = 1",
])
def test_kept_state_is_noticed(text):
    assert module_state(ast.parse(text))


def test_imports_are_resolved():
    tree = ast.parse("from ..storage import links\nfrom ..storage.links import edges\nfrom .. import state\n"
                     "def late():\n    import flowkit.kernel.search.index\n")
    found = {(item.module, item.name) for item in imports("flowkit.kernel.commands.sample", tree)}
    assert found == {("flowkit.kernel.storage.links", None), ("flowkit.kernel.storage.links", "edges"),
                     ("flowkit.kernel.state", None), ("flowkit.kernel.search.index", None)}
