"""A deterministic local Responses endpoint for Codex integration tests."""

import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Lock, Thread


MODEL = "offline-flowkit-fixture"
FINAL_MESSAGE = "FLOWKIT_OFFLINE_TURN_COMPLETE"
CALL_ID = "call_flowkit_fixture"
SPAWN_CALL_ID = "call_flowkit_spawn"
WAIT_CALL_ID = "call_flowkit_wait"
CHILD_IDENTITY_CALL_ID = "call_flowkit_child_identity"
CHILD_MESSAGE = "FLOWKIT_OFFLINE_CHILD_COMPLETE"
GRANDCHILD_MESSAGE = "FLOWKIT_OFFLINE_GRANDCHILD_COMPLETE"


def _response(index, status, output):
    return {
        "id": f"resp_flowkit_{index}",
        "object": "response",
        "created_at": 1700000000,
        "model": MODEL,
        "status": status,
        "output": output,
        "usage": {
            "input_tokens": 1,
            "output_tokens": 1,
            "total_tokens": 2,
            "input_tokens_details": {"cached_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        },
    }


def _tool_events(request, name, arguments, call_id=CALL_ID):
    # Codex 0.179.0 groups plugin MCP tools under a namespace. A flat tool
    # definition is also possible when a client uses older tool serialization.
    candidates = []
    for tool in request["tools"]:
        if tool["type"] == "namespace":
            candidates.extend((nested["name"], tool["name"]) for nested in tool["tools"])
        elif tool["type"] == "function":
            candidates.append((tool["name"], None))
    matching = [candidate for candidate in candidates if candidate[0] == name]
    if not matching:
        matching = [candidate for candidate in candidates if candidate[0].endswith(f"__{name}")]
    assert len(matching) == 1, f"Expected one advertised {name} tool, got {matching!r} in {candidates!r}"
    function_name, namespace = matching[0]
    item = {
        "id": f"fc_{call_id}",
        "type": "function_call",
        "call_id": call_id,
        "name": function_name,
        "arguments": "",
        "status": "in_progress",
    }
    if namespace is not None:
        item["namespace"] = namespace
    encoded = json.dumps(arguments)
    completed = {**item, "arguments": encoded, "status": "completed"}
    events = [
        ("response.output_item.added", {"output_index": 0, "item": item}),
        ("response.function_call_arguments.delta", {"output_index": 0, "item_id": item["id"], "delta": encoded}),
        ("response.function_call_arguments.done", {"output_index": 0, "item_id": item["id"], "arguments": encoded, "name": function_name}),
        ("response.output_item.done", {"output_index": 0, "item": completed}),
    ]
    return events, completed


def _message_events(text=FINAL_MESSAGE):
    item = {
        "id": "msg_flowkit_fixture" if text == FINAL_MESSAGE else "msg_flowkit_child_fixture",
        "type": "message",
        "role": "assistant",
        "content": [],
        "status": "in_progress",
    }
    part = {"type": "output_text", "text": text, "annotations": []}
    completed = {**item, "content": [part], "status": "completed"}
    position = {"output_index": 0, "item_id": item["id"], "content_index": 0}
    events = [
        ("response.output_item.added", {"output_index": 0, "item": item}),
        ("response.content_part.added", {**position, "part": {**part, "text": ""}}),
        ("response.output_text.delta", {**position, "delta": text, "logprobs": []}),
        ("response.output_text.done", {**position, "text": text}),
        ("response.content_part.done", {**position, "part": part}),
        ("response.output_item.done", {"output_index": 0, "item": completed}),
    ]
    return events, completed


class ResponsesFixture:
    def __init__(self, tool_name=None, arguments=None):
        self.tool_name = tool_name
        self.arguments = arguments or {}
        self.requests = []
        self.errors = []
        self.url = ""

    def reply(self, request):
        self.requests.append(request)
        index = len(self.requests)
        assert request["model"] == MODEL
        if self.tool_name is not None and index == 1:
            events, item = _tool_events(request, self.tool_name, self.arguments)
        else:
            assert index == (2 if self.tool_name is not None else 1), "Unexpected model request"
            events, item = _message_events()
        return _encode_reply(index, events, item)


def _encode_reply(index, events, item):
    sequence = [
        ("response.created", {"response": _response(index, "in_progress", [])}),
        *events,
        ("response.completed", {"response": _response(index, "completed", [item])}),
    ]
    chunks = []
    for number, (kind, fields) in enumerate(sequence):
        payload = {"type": kind, "sequence_number": number, **fields}
        chunks.append(f"event: {kind}\ndata: {json.dumps(payload)}\n\n")
    return "".join(chunks).encode()


def call_result(request, call_id):
    outputs = [
        item["output"] for item in request["input"]
        if item.get("type") == "function_call_output" and item.get("call_id") == call_id
    ]
    assert len(outputs) == 1, f"Expected output for {call_id}: {outputs}"
    output = outputs[0]
    texts = [output] if isinstance(output, str) else [part["text"] for part in output if part.get("type") == "input_text"]
    for text in texts:
        if text.startswith("Wall time:") and "\nOutput:\n" in text:
            text = text.partition("\nOutput:\n")[2]
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            continue
    raise AssertionError(f"Expected a JSON tool result for {call_id}: {output!r}")


class WorkerResponsesFixture(ResponsesFixture):
    """Run a native unforked chain and pass each registered ID to the intended worker."""

    def __init__(self):
        super().__init__()
        self.by_thread = {}
        self.lock = Lock()
        self.assignment = {}
        self.ready = [Event(), Event(), Event()]

    def reply(self, request):
        assert request["model"] == MODEL, "Worker must inherit the loopback model"
        thread = request["client_metadata"]["thread_id"]
        with self.lock:
            self.requests.append(request)
            index = len(self.requests)
            turns = self.by_thread.setdefault(thread, [])
            turns.append(request)
            level = list(self.by_thread).index(thread)
            step = len(turns)
        assert level <= 2, "Unexpected additional worker"
        # Registration needs spawn_agent's result. The host can start the child
        # first. Keep its second model reply pending until the parent has an ID.
        if level and step == 1:
            events = _tool_events(request, "flowkit_identity", {}, CHILD_IDENTITY_CALL_ID)
        elif level and step == 2:
            assert self.ready[level].wait(15), f"Missing level {level} assignment"
            events = _tool_events(request, "flowkit_open", {
                "assignment_id": self.assignment[level]["id"]
            }, "open_assigned")
        else:
            local_step = step - (2 if level else 0)
            events = self._action(request, level, local_step)
        return _encode_reply(index, *events)

    def _action(self, request, level, step):
        if level < 2:
            if step == 1:
                return _tool_events(request, "spawn_agent", {
                    "message": "Identify this thread and wait for its assigned method.",
                    "fork_context": False,
                }, SPAWN_CALL_ID)
            if step == 2:
                args = {
                    "address": "host.work",
                    "inputs": {"label": f"assigned-to-level-{level + 1}"},
                    "request_id": f"create-{level + 1}",
                    "child_session": call_result(request, SPAWN_CALL_ID)["agent_id"],
                }
                if level:
                    args["parent_id"] = self.assignment[level]["id"]
                return _tool_events(request, "flowkit_assignments_create", args, "create_assigned")
            if step == 3:
                receipt = call_result(request, "create_assigned")
                assert receipt["ok"], receipt
                self.assignment[level + 1] = receipt
                self.ready[level + 1].set()
                return _tool_events(request, "wait_agent", {
                    "targets": [receipt["session"]], "timeout_ms": 30000,
                }, WAIT_CALL_ID)
            step -= 3
        if not level:
            if step == 1:
                return _tool_events(request, "flowkit_assignments_get", {
                    "id": self.assignment[1]["id"]
                }, "get_assigned")
            assert step == 2, "Unexpected parent turn"
            return _message_events()
        if step == 1:
            return _tool_events(request, "flowkit_assignments_complete", {
                "id": self.assignment[level]["id"],
                "expected_revision": self.assignment[level]["revision"],
                "request_id": f"complete-{level}",
                "outputs": {"outcome": f"done-by-level-{level}"},
            }, "complete_assigned")
        assert step == 2, "Unexpected child turn"
        return _message_events(CHILD_MESSAGE if level == 1 else GRANDCHILD_MESSAGE)


@contextmanager
def responses_server(tool_name=None, arguments=None, *, worker=False):
    fixture = WorkerResponsesFixture() if worker else ResponsesFixture(tool_name, arguments)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, _format, *args):
            pass

        def do_GET(self):
            self.send_error(404)

        def do_POST(self):
            try:
                assert self.path == "/v1/responses", f"Unexpected POST {self.path}"
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                body = fixture.reply(request)
            except Exception as error:
                fixture.errors.append(str(error))
                self.send_error(400, "Fixture request rejected")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    fixture.url = f"http://127.0.0.1:{server.server_port}/v1"
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield fixture
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)
