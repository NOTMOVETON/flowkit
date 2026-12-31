"""Serve a page with the works and the queue of the instance, read anew for every request."""

import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import subprocess

INSTANCE = os.environ["FLOWKIT_INSTANCE"]


def read_state():
    """Ask FlowKit for the state, as an agent would."""
    command = [os.environ["FLOWKIT_BIN"], "state", INSTANCE, "--root", os.environ["FLOWKIT_PROJECT_ROOT"], "--json"]
    answer = json.loads(subprocess.run(command, capture_output=True, text=True, check=False).stdout)
    if not answer["ok"]:
        raise RuntimeError(answer["error"]["message"])
    return answer["state"]


def page(state):
    """Return the page as HTML."""
    parts = [f"<!doctype html><meta charset=utf-8><meta http-equiv=refresh content=10><title>{escape(INSTANCE)}</title>"]
    for name in ("works", "queue"):
        items = "".join(f"<li>{escape(item['title'])}: {escape(item['status'])}" for item in state[name].values())
        parts.append(f"<h1>{name.capitalize()}</h1><ul>{items or '<li>nothing'}</ul>")
    return "\n".join(parts)


class Handler(BaseHTTPRequestHandler):
    """Answers every request with the page."""

    def do_GET(self):
        """Send the page, or what went wrong."""
        try:
            status, text = 200, page(read_state())
        except (RuntimeError, ValueError) as problem:
            status, text = 500, f"<!doctype html><meta charset=utf-8><p>{escape(str(problem))}"
        body = text.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    """Serve until Ctrl-C."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8321)
    server = ThreadingHTTPServer(("127.0.0.1", parser.parse_args().port), Handler)
    print(f"http://127.0.0.1:{server.server_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


main()
