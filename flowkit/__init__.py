"""FlowKit's local, declarative process runtime."""

__version__ = '0.10.0'
__all__ = ['execute']


def execute(command, argv, format='markdown'):
    """Execute a FlowKit command and return its response without writing streams."""
    from .runtime.cli import execute as run
    return run(command, argv, format)
