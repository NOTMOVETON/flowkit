from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from threading import Thread

import pytest

from flowkit.kernel import api
from flowkit.kernel.config import SearchConfig, merge_search
from flowkit.kernel.errors import KernelError
from flowkit.kernel.search.embedders import HttpEmbedder
from flowkit.kernel.search.models import DEFAULT_MODEL, LocalModel


class Service(HTTPServer):
    """A local embedding service and file server that remembers its requests."""

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.requests: list[dict] = []
        self.keys: list[str | None] = []
        self.answer = None
        self.status = 200
        self.files: dict[str, bytes] = {}

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(request)
        self.server.keys.append(self.headers["Authorization"])
        data = [{"index": index, "embedding": [float("latency" in text or "delay" in text), 0.5]}
                for index, text in enumerate(request["input"])]
        body = self.server.answer if self.server.answer is not None else {"data": data[::-1]}
        self._send(self.server.status, json.dumps(body).encode())

    def do_GET(self):
        self.server.requests.append({"path": self.path})
        body = self.server.files.get(self.path)
        self._send(200 if body is not None else 404, body or b"")

    def _send(self, status, body):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        if status == 302:
            self.send_header("Location", self.server.url + "/elsewhere")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setenv("no_proxy", "*")
    server = Service()
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    thread.join()
    server.server_close()


@pytest.fixture
def remote(one, service):
    """A user who has configured the service but not allowed it yet."""
    one.ok("config", key="search.semantic", value="http")
    one.ok("config", key="search.http", value={"url": service.url + "/v1", "model": "small", "key_env": "MY_KEY"})
    return one


def reason(workspace):
    result = workspace.ok("search", instance="a", query="delay")
    return result["unavailable"][0]["code"] if "unavailable" in result else None


def test_requests_are_batched_and_answers_put_in_order(service):
    embedder = HttpEmbedder(service.url, "small", "secret", batch=2)
    vectors = embedder.embed_documents(["latency", "soup", "delay"])
    assert vectors == [[1.0, 0.5], [0.0, 0.5], [1.0, 0.5]] and embedder.dim == 2
    assert [request["input"] for request in service.requests] == [["latency", "soup"], ["delay"]]
    assert service.requests[0]["model"] == "small" and service.keys == ["Bearer secret"] * 2


@pytest.mark.parametrize("answer", [{}, [], {"data": []}, {"data": [{"index": 0, "embedding": []}]},
                                    {"data": [{"index": 0, "embedding": ["x"]}]}, {"data": [{"embedding": [1]}]}])
def test_malformed_answers_are_refused(service, answer):
    service.answer = answer
    with pytest.raises(KernelError) as error:
        HttpEmbedder(service.url, "small").embed_query("x")
    assert error.value.code == "embedding_failed"


@pytest.mark.parametrize("status", [302, 401, 500])
def test_a_failure_does_not_reveal_the_key_or_follow_redirects(service, status):
    service.status = status
    with pytest.raises(KernelError) as error:
        HttpEmbedder(service.url, "small", "secret").embed_query("x")
    assert error.value.code == "embedding_failed" and str(status) in error.value.message
    assert "secret" not in str(error.value.as_dict()) and len(service.requests) == 1


def test_an_unreachable_service():
    with pytest.raises(KernelError) as error:
        HttpEmbedder("http://127.0.0.1:1/v1", "small").embed_query("x")
    assert error.value.code == "embedding_failed"


def test_nothing_is_sent_before_a_person_allows_it(remote, note, service, monkeypatch):
    monkeypatch.setenv("MY_KEY", "secret")
    note(remote, "a", "n.md", "latency")
    assert reason(remote) == "external_not_allowed"
    remote.ok("index", action="sync")
    remote.fails("config", "human_required", human=False, key="search.external", value=True)
    remote.ok("config", key="search.external", value=True)
    text = remote.read("flowkit.yaml")
    remote.write("flowkit.yaml", text + "search: {external: false}\n")
    assert reason(remote) == "external_not_allowed"
    assert service.requests == []
    remote.write("flowkit.yaml", text)
    result = remote.ok("search", instance="a", query="delay")
    assert result["results"][0]["found_by"] == ["semantic"] and set(service.keys) == {"Bearer secret"}


def test_the_service_must_be_configured(remote, note, service, monkeypatch):
    monkeypatch.delenv("MY_KEY", raising=False)
    remote.ok("config", key="search.external", value=True)
    assert reason(remote) == "embedding_not_configured"
    monkeypatch.setenv("MY_KEY", "secret")
    remote.ok("config", key="search.http.url", value="file:///etc/passwd")
    assert reason(remote) == "embedding_not_configured"


def test_the_key_can_be_a_secret(remote, note, service, monkeypatch, tmp_path):
    monkeypatch.delenv("MY_KEY", raising=False)
    note(remote, "a", "n.md", "latency")
    remote.ok("config", key="search.external", value=True)
    remote.ok("config", key="search.http.key_secret", value="embedding/key")
    missing = remote.ok("search", instance="a", query="delay")["unavailable"][0]
    assert (missing["code"], missing["enable"]) == ("embedding_not_configured",
                                                    "flowkit set-secret embedding/key --user")
    file = tmp_path / "typed"

    def store(value, **where):
        file.write_text(value)
        remote.ok("set-secret", name="embedding/key", from_file=str(file), **where)
        remote.ok("search", instance="a", query="delay")
    store("two\nlines")
    assert reason(remote) == "embedding_not_configured" and service.requests == []
    store("fake-project\n")
    assert set(service.keys) == {"Bearer fake-project"}
    service.keys.clear()
    store("fake-user", user=True)
    # A project cannot put its own key in the place of the one of the user.
    assert set(service.keys) == {"Bearer fake-user"}
    service.keys.clear()
    monkeypatch.setenv("MY_KEY", "of-the-environment")
    remote.ok("search", instance="a", query="delay")
    assert set(service.keys) == {"Bearer of-the-environment"}


def test_a_project_can_choose_and_forbid_but_not_allow():
    http = {"url": "https://example.org", "model": "m"}
    user = {"semantic": "http", "external": True, "http": http, "model": "mine"}
    assert merge_search({}, {}) == SearchConfig("local", None, {}, False)
    assert merge_search(user, {}) == SearchConfig("http", "mine", http, True)
    assert merge_search(user, {"semantic": "local", "model": "theirs"}) == SearchConfig("local", "theirs", http, True)
    assert merge_search(user, {"external": False}).external is False
    assert merge_search({"semantic": "http"}, {"external": True, "http": {"url": "x"}}) == SearchConfig("http")


def test_the_local_model_must_be_installed_and_fetched(one, note, without, user):
    without("fastembed")
    assert reason(one) == "semantic_not_installed"
    without()
    result = one.ok("search", instance="a", query="x")["unavailable"][0]
    assert (result["code"], result["enable"]) == ("model_not_fetched", "flowkit fetch-model")
    assert DEFAULT_MODEL in result["message"] and not user.models.exists()
    one.write("flowkit.yaml", one.read("flowkit.yaml") + "search: {model: other}\n")
    assert reason(one) == "unknown_model"
    one.fails("fetch-model", "unknown_model")


@pytest.fixture
def tiny(parts, service) -> LocalModel:
    """A model whose files come from the local server."""
    files = {"config.json": b"{}", "onnx/model.onnx": b"weights"}
    service.files = {f"/{name}": body for name, body in files.items()}
    model = LocalModel(DEFAULT_MODEL, "0123456789abcdef", service.url + "/",
                       {name: sha256(body).hexdigest() for name, body in files.items()}, "onnx/model.onnx", 3, 512)
    parts.models[DEFAULT_MODEL] = model
    return model


def test_fetching_a_model(one, tiny, user, service):
    refused = one.fails("fetch-model", "human_required", human=False)
    assert refused["message"].endswith(": flowkit fetch-model") and not service.requests
    one.fails("index", "schema_validation", action="fetch-model")
    done = one.ok("fetch-model")
    assert done["fetched"] is True and done["folder"] == str(tiny.folder(user.models))
    assert (tiny.folder(user.models) / "onnx/model.onnx").read_bytes() == b"weights"
    assert one.ok("fetch-model")["fetched"] is False and len(service.requests) == 2


@pytest.mark.parametrize("damage", ["changed", "missing"])
def test_an_incomplete_download_leaves_nothing(one, tiny, user, service, damage):
    if damage == "changed":
        service.files["/onnx/model.onnx"] = b"other"
    else:
        del service.files["/onnx/model.onnx"]
    one.fails("fetch-model", "model_download_failed")
    assert list(user.models.iterdir()) == []


def test_a_model_is_fetched_outside_a_project_too(tiny, tmp_path, monkeypatch):
    shown = []
    done = api.dispatch("fetch-model", {}, human=True, confirm=lambda text: shown.append(text) or True)
    assert done["fetched"] is True and tiny.url in shown[0] and done["folder"] in shown[0]
    assert api.dispatch("fetch-model", {}, human=True, confirm=lambda text: False)["fetched"] is False
