"""Packages that only semantic search needs."""

from __future__ import annotations

from importlib.util import find_spec
from shlex import quote
import sys

from ..errors import KernelError

# The same as the extra ``semantic`` in ``pyproject.toml``.
PACKAGES = ("fastembed>=0.9,<1", "numpy>=1.26,<3")


def require_packages(*names: str) -> None:
    """Refuse to go on without optional packages."""
    if any(find_spec(name) is None for name in names):
        command = f"uv pip install --python {quote(sys.executable)} {' '.join(map(quote, PACKAGES))}"
        raise KernelError("semantic_not_installed", "The optional packages for semantic search are not installed.",
                          enable=command)
