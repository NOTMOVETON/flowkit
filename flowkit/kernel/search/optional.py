"""Packages that only search with local models or vectors needs."""

from __future__ import annotations

from importlib.util import find_spec
from shlex import quote
import sys

from ..errors import KernelError

# The same as the extra ``semantic`` in ``pyproject.toml``.
PACKAGES = ("numpy>=1.26,<3", "onnxruntime>=1.23,<2", "tokenizers>=0.21,<1")


def require_packages(*names: str, then: str | None = None) -> None:
    """Refuse to go on without optional packages. ``then`` is a command for a person that is needed after them."""
    if any(find_spec(name) is None for name in names):
        command = f"uv pip install --python {quote(sys.executable)} {' '.join(map(quote, PACKAGES))}"
        next_step = f" After installing them a person has to run: {then}" if then else ""
        raise KernelError("semantic_not_installed", "The optional packages for semantic search are not installed."
                          f"{next_step}", enable=f"{command} && {then}" if then else command)
