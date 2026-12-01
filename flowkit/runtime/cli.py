"""Runtime 0.2 command line and Python facade."""
from __future__ import annotations

import os
from pathlib import Path
import sqlite3
import sys
from typing import Literal, Sequence

from . import journal
from .database import Database
from .dispatch import operation_catalog, dispatch, response
from .errors import FlowError
from .journal import CallEvent, ExecutionResult
from .operations import BY_NAME, BY_PATH, DisplayHelp, Request, command_parser, root_help
from .yamlio import dump


def _globals(argv: tuple[str, ...], default_format: str) -> tuple[Path, str, tuple[str, ...]]:
    workspace = Path.cwd()
    format = default_format
    index = 0
    while index < len(argv):
        arg, separator, value = argv[index].partition('=')
        if arg not in {'--workspace', '--format'}:
            break
        if not separator:
            index += 1
            if index >= len(argv):
                raise FlowError('invalid_arguments', f'{arg} requires a value', field=arg)
            value = argv[index]
        if not value:
            raise FlowError('invalid_arguments', f'{arg} requires a nonempty value', field=arg)
        if arg == '--format':
            format = value
        else:
            workspace = Path(value)
        index += 1
    if format not in {'markdown', 'yaml'}:
        raise FlowError('invalid_format', f'Unknown response format: {format}', format=format)
    return workspace, format, argv[index:]


def _facade_arguments(command: str, argv: Sequence[str]) -> tuple[str, ...]:
    args = tuple(argv)
    if command == 'flowkit':
        return args
    path = BY_NAME[command].path if command in BY_NAME else tuple(command.split())
    index = 0
    while index < len(args):
        option, separator, _ = args[index].partition('=')
        if option not in {'--workspace', '--format'}:
            break
        index += 1 if separator else 2
    return (*args[:index], *path, *args[index:])


def _session_options(operation, argv: tuple[str, ...]) -> dict[str, str]:
    """Recover only explicit transport flags when the rest of the syntax was rejected."""
    fields = {field.flag: field for field in operation.arguments() if field.flag}
    selected = {}
    index = 0
    while index < len(argv):
        arg, separator, value = argv[index].partition('=')
        if arg == '--' and not separator:
            break
        field = fields.get(arg)
        index += 1
        if field is None or field.kind == 'flag':
            continue
        if not separator:
            if index >= len(argv) or argv[index].startswith('--'):
                continue
            value = argv[index]
            index += 1
        if field.name in {'session', 'parent', 'parent_call', 'request_id'} and value:
            selected[field.name] = value
    return selected


def _request(argv: tuple[str, ...], workspace: Path, format: str, command: tuple[str, ...],
             program: str, core_directory: Path | None) -> Request:
    if command == ('--version',):
        from flowkit import __version__
        raise DisplayHelp(f'FlowKit {__version__}\n')
    if not command or command in {('-h',), ('--help',)}:
        raise DisplayHelp(root_help())
    choices = [path for path in BY_PATH if command[:len(path)] == path]
    if not choices:
        family = (command[0],)
        if any(path[:1] == family for path in BY_PATH):
            if len(command) == 1 or command[1:] in {('-h',), ('--help',)}:
                raise DisplayHelp(root_help(family))
            raise FlowError('unknown_operation', f'Unknown command: {" ".join(command[:2])}',
                            command=' '.join(command[:2]))
        raise FlowError('unknown_operation', f'Unknown command: {command[0]}', command=command[0])
    path = max(choices, key=len)
    operation = BY_PATH[path]
    tail = command[len(path):]
    parse_error = None
    try:
        supplied = vars(command_parser(operation).parse_args(tail))
    except FlowError as exc:
        supplied = _session_options(operation, tail)
        if 'session' not in supplied and not (operation.name == 'session.open' and 'parent' in supplied):
            raise
        parse_error = exc
    session = supplied.pop('session', None) if operation.session else None
    if operation.name == 'workspace.init':
        workspace = Path(supplied['path'])
    parent = supplied.pop('parent_call', None)
    request_id = supplied.pop('request_id', None)
    if request_id == '':
        raise FlowError('invalid_arguments', 'Request ID must be nonempty', field='request_id')
    return Request(operation, (program, *argv), workspace.resolve(), format, Path.cwd(), supplied,
                   session=session, parent_call=parent, request_id=request_id, core_directory=core_directory,
                   parse_error=parse_error)


def _error_result(error: dict, format: str) -> ExecutionResult:
    envelope = {'ok': False, 'error': error}
    if format == 'yaml':
        return ExecutionResult(1, dump(envelope), '', envelope)
    stderr = f"Error [{error['code']}] — {error['message']}\n"
    if error.get('usage'):
        stderr += error['usage'] + '\n'
    return ExecutionResult(1, '', stderr, envelope)


def _execute(argv: tuple[str, ...], format: str, core_directory: Path | None,
             *, program: str = 'flowkit') -> ExecutionResult:
    try:
        # Keep raw argv distinct from the normalized operation and payload.
        for value in argv:
            if not isinstance(value, str):
                raise FlowError('invalid_arguments', 'All command arguments must be strings')
            value.encode('utf-8')
        workspace, format, command = _globals(argv, format)
        request = _request(argv, workspace, format, command, program, core_directory)
        if request.operation.name == 'operations':
            return response(request, CallEvent(result=operation_catalog(request)))
        if request.operation.name in {'workspace.inspect', 'workspace.adopt'}:
            from .workspace_format import adopt, inspect

            if request.parse_error is not None:
                raise request.parse_error
            workspace = request.workspace.resolve()
            result = (inspect(workspace) if request.operation.name == 'workspace.inspect'
                      else adopt(workspace, request.supplied['expected_schema']))
            return response(request, CallEvent(result=result))
        database = Database(request.workspace, create=request.operation.name == 'workspace.init')
        try:
            return dispatch(request, database)
        finally:
            database.close()
    except DisplayHelp as help:
        return ExecutionResult(0, str(help), '', {'ok': True, 'result': {'help': str(help)}})
    except FlowError as exc:
        return _error_result(exc.as_dict(), format)
    except UnicodeEncodeError:
        return _error_result({'code': 'invalid_arguments', 'message': 'Command arguments must be valid UTF-8'}, format)
    except (OSError, sqlite3.Error) as exc:
        code = 'storage_error' if isinstance(exc, sqlite3.Error) else 'filesystem_error'
        return _error_result({'code': code, 'message': str(exc)}, format)


def execute(
    command: str, argv: Sequence[str], format: Literal['markdown', 'yaml'] = 'markdown',
    *, core_directory: str | Path | None = None,
) -> ExecutionResult:
    """Execute the same operation as the CLI without writing stdout or stderr."""
    return _execute(_facade_arguments(command, argv), format,
                    Path(core_directory) if core_directory is not None else None)


def _write_stream(stream, text: str) -> None:
    if not text:
        return
    binary = getattr(stream, 'buffer', None)
    if binary is None:
        if stream.write(text) != len(text):
            raise OSError('Incomplete text stream write')
        stream.flush()
    else:
        raw = text.encode('utf-8')
        if binary.write(raw) != len(raw):
            raise OSError('Incomplete byte stream write')
        binary.flush()


def _record_delivery(result: ExecutionResult, outcome: dict) -> None:
    if result._call_id is None:
        return
    database = Database(result._workspace)
    try:
        with database.transaction(write=True, recover=False):
            journal.record_delivery(database, result._call_id, outcome)
    finally:
        database.close()


def main(argv: Sequence[str] | None = None) -> int:
    result = _execute(tuple(sys.argv[1:] if argv is None else argv), 'markdown', None,
                      program=os.fsdecode(sys.argv[0]) if argv is None else 'flowkit')
    delivery = {'status': 'written'}
    stream_name = 'stdout'
    try:
        _write_stream(sys.stdout, result.stdout)
        stream_name = 'stderr'
        _write_stream(sys.stderr, result.stderr)
    except (OSError, ValueError, UnicodeError) as exc:
        delivery = {'status': 'write_error', 'stream': stream_name, 'message': str(exc)}
    try:
        _record_delivery(result, delivery)
    except (OSError, FlowError, sqlite3.Error):
        # The final response is already stored. Its delivery remains unknown if this record cannot be added.
        return 1
    return 1 if delivery['status'] == 'write_error' else result.exit_code


if __name__ == '__main__':
    sys.exit(main())
