"""Public FlowKit command line and Python facade."""
from .runtime.cli import execute, main

__all__ = ['execute', 'main']


if __name__ == '__main__':
    raise SystemExit(main())
