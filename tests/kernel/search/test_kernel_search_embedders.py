from dataclasses import replace
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
from threading import Thread

import pytest

from flowkit.kernel import api
from flowkit.kernel.config import SearchConfig, merge_search
from flowkit.kernel.errors import KernelError
from flowkit.kernel.search.embedders import HttpEmbedder, local_embedder
from flowkit.kernel.search.models import DEFAULT_MODEL, FORMER_DEFAULT, PRESETS, RERANKER, LocalModel, ModelFiles, choose_model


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
    [forbidden] = remote.ok("search", instance="a", query="delay")["unavailable"]
    assert forbidden["code"] == "external_not_allowed" and "enable" not in forbidden
    assert "flowkit.yaml" in forbidden["message"], "The settings of the user cannot help"
    assert service.requests == []
    remote.write("flowkit.yaml", text)
    result = remote.ok("search", instance="a", query="delay")
    assert result["results"][0]["found_by"] == ["semantic"] and set(service.keys) == {"Bearer secret"}


def test_the_service_reports_one_setup_step_at_a_time(one, note, user, monkeypatch):
    def unexpected_request(*args):
        pytest.fail("Incomplete settings must not send a request")

    monkeypatch.setattr(HttpEmbedder, "_ask", unexpected_request)
    monkeypatch.delenv("MY_KEY", raising=False)
    note(one, "a", "n.md", "delay")
    one.ok("config", key="search", value={"semantic": "http", "http": {"key_env": "MY_KEY"}})

    def problem():
        result = one.ok("search", instance="a", query="delay")
        assert result["methods"] == ["lexical"] and result["results"][0]["ref"] == "n"
        [unavailable] = result["unavailable"]
        return unavailable

    assert problem()["enable"] == "flowkit config search.external true"
    one.ok("config", key="search.external", value=True)
    assert problem()["enable"] == "flowkit config search.http.url <address>"
    address = "https://embeddings.example.invalid/v1"
    one.ok("config", key="search.http.url", value=address)
    assert problem()["enable"] == "flowkit config search.http.model <name>"
    one.ok("config", key="search.http.model", value="small")
    missing = problem()
    assert missing["code"] == "embedding_not_configured" and "MY_KEY" in missing["message"]
    user.config_file.write_text(user.config_file.read_text().replace(address, "file:///not-an-endpoint"))
    assert problem()["enable"] == "flowkit config search.http.url <address>"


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
    assert merge_search({}, {}) == SearchConfig("local", None, {}, False, 4)
    assert merge_search({"threads": 2}, {"threads": 9}).threads == 2
    assert merge_search(user, {}) == SearchConfig("http", "mine", http, True)
    assert merge_search(user, {"semantic": "local", "model": "theirs"}) == SearchConfig("local", "theirs", http, True, decided_by_project=frozenset({"semantic", "model"}))
    forbidden = merge_search(user, {"external": False})
    assert forbidden.external is False and forbidden.decided_by_project == {"external"}
    assert merge_search({"semantic": "http"}, {"external": True, "http": {"url": "x"}}) == SearchConfig("http")


def test_the_local_model_must_be_installed_and_fetched(one, note, without, user):
    without("onnxruntime")
    result = one.ok("search", instance="a", query="x")["unavailable"][0]
    assert result["code"] == "semantic_not_installed" and result["enable"].endswith(" && flowkit fetch-model")
    without()
    result = one.ok("search", instance="a", query="x")["unavailable"][0]
    assert (result["code"], result["enable"]) == ("model_not_fetched", "flowkit fetch-model")
    assert PRESETS[DEFAULT_MODEL].name in result["message"] and not user.models.exists()
    one.write("flowkit.yaml", one.read("flowkit.yaml") + "search: {model: other}\n")
    assert reason(one) == "unknown_model"
    one.fails("fetch-model", "unknown_model")


@pytest.fixture
def tiny(parts, service) -> LocalModel:
    """A model whose files come from the local server."""
    files = {"config.json": b"{}", "onnx/model.onnx": b"weights"}
    service.files = {f"/{name}": body for name, body in files.items()}
    model = LocalModel("maker/tiny", "0123456789abcdef", service.url + "/", "MIT", 1,
                       {name: sha256(body).hexdigest() for name, body in files.items()}, "onnx/model.onnx", 512, 3,
                       "mean", 0.1)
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


def test_the_reranker_is_fetched_only_when_asked_for(one, parts, service):
    service.files = {"/tokenizer.json": b"{}", "/model.onnx": b"weights"}
    parts.reranker_model = ModelFiles("maker/judge", "0123456789abcdef", service.url + "/", "MIT", 1, {
        name[1:]: sha256(body).hexdigest() for name, body in service.files.items()}, "model.onnx", 512)
    done = one.ok("fetch-model", reranker=True)
    assert (done["model"], done["fetched"]) == ("maker/judge", True)
    assert {request["path"] for request in service.requests} == set(service.files)


def test_the_presets_can_be_fetched_by_anybody_and_are_pinned():
    for model in (*PRESETS.values(), RERANKER):
        assert model.licence in ("Apache-2.0", "MIT") and re.fullmatch("[0-9a-f]{40}", model.revision)
        assert model.url.startswith("https://") and model.revision in model.url
        assert {"tokenizer.json", model.weights} <= set(model.files)
        assert all(re.fullmatch("[0-9a-f]{64}", digest) for digest in model.files.values())
    assert len({model.id for model in PRESETS.values()}) == len(PRESETS)


def test_a_model_is_chosen_by_its_preset_or_its_own_name():
    former = PRESETS[FORMER_DEFAULT]
    assert choose_model(PRESETS, None) is PRESETS[DEFAULT_MODEL]
    assert choose_model(PRESETS, FORMER_DEFAULT) is former is choose_model(PRESETS, "intfloat/multilingual-e5-small")
    with pytest.raises(KernelError) as error:
        choose_model(PRESETS, "other")
    assert error.value.details["known"] == sorted(PRESETS)


@pytest.fixture
def downloaded(user):
    """Pretend that the files of a model were downloaded."""
    def add(model) -> None:
        for name in model.files:
            (model.folder(user.models) / name).parent.mkdir(parents=True, exist_ok=True)
            (model.folder(user.models) / name).touch()
    return add


@pytest.mark.parametrize("command, args", [("status", {}), ("search", {"query": "x"})])
def test_a_new_default_is_announced_once(one, without, downloaded, command, args):
    without()
    assert "search_hint" not in one.ok(command, **args), "Nobody has used a model here"
    downloaded(PRESETS[FORMER_DEFAULT])
    hint = one.ok(command, **args)["search_hint"]
    assert "flowkit fetch-model" in hint and "flowkit index sync" in hint
    assert f"flowkit config search.model {FORMER_DEFAULT}" in hint
    assert "search_hint" not in one.ok("status") and "search_hint" not in one.ok("search", query="x")


def test_nothing_is_announced_to_those_who_chose_or_have_the_new_model(one, without, downloaded):
    without()
    downloaded(PRESETS[FORMER_DEFAULT])
    one.ok("config", key="search.model", value=FORMER_DEFAULT)
    assert "search_hint" not in one.ok("status")
    one.ok("config", key="search.model", unset=True)
    downloaded(PRESETS[DEFAULT_MODEL])
    assert "search_hint" not in one.ok("status")


def test_changing_the_model_tells_what_is_needed(one, note, without, parts, embedder):
    note(one, "a", "n.md", "latency")
    one.ok("index", action="sync")
    parts.models["other"] = replace(PRESETS[FORMER_DEFAULT], name="maker/other")
    other = type(embedder)("fake-2")
    parts.embedders["local"] = lambda context: other if context.config.model == "other" else embedder
    changed = one.ok("config", key="search.model", value="other")
    assert changed["waiting"]["chunks"] == 1 and "flowkit index sync" in changed["waiting"]["message"]
    assert "waiting" not in one.ok("config", key="search.model", unset=True)
    del parts.embedders["local"]
    parts.embedders["local"] = local_embedder
    without()
    [missing] = one.ok("config", key="search.model", value=DEFAULT_MODEL)["unavailable"]
    assert (missing["method"], missing["enable"]) == ("semantic", "flowkit fetch-model")
    assert "unavailable" not in one.ok("config", key="search.semantic", value="off")


@pytest.mark.parametrize("value", [0, 257, "many"])
def test_threads_are_a_sensible_number(one, value):
    one.fails("config", "schema_validation", key="search.threads", value=value)


def test_a_look_without_a_session_does_not_use_up_the_announcement(one, without, downloaded):
    """Hooks look at the status only to learn whether the project is approved."""
    without()
    downloaded(PRESETS[FORMER_DEFAULT])
    assert "search_hint" not in api.dispatch("status", {}, root=one.root)
    assert "search_hint" in one.ok("status")


def test_unusable_user_settings_do_not_break_the_status(one, user):
    user.config_file.parent.mkdir(parents=True, exist_ok=True)
    user.config_file.write_text("search: {nonsense: 1}\n")
    assert one.ok("status")["approved"]


def test_status_warns_of_an_unknown_project_model_without_preparing_search(one, note, user, index_folder):
    config = one.read("flowkit.yaml")
    one.write("flowkit.yaml", config + "search: {semantic: off, model: unheard-of}\n")
    user.config_file.parent.mkdir(parents=True, exist_ok=True)
    user.config_file.write_text("search: {nonsense: 1}\n")
    result = api.dispatch("status", {}, root=one.root)
    assert result["ok"] and result["approved"] and result["broken"] == []
    [warning] = result["warnings"]
    assert warning["code"] == "unknown_model"
    assert "flowkit.yaml names under search.model" in warning["message"]
    assert not index_folder.exists() and not user.models.exists()

    user.config_file.unlink()
    one.write("flowkit.yaml", config + "search: {model: unheard-of}\n")
    note(one, "a", "n.md", "delay")
    result = one.ok("search", instance="a", query="delay")
    assert result["methods"] == ["lexical"] and result["results"][0]["ref"] == "n"
    assert result["unavailable"][0]["message"] == warning["message"]
    assert one.fails("fetch-model", "unknown_model")["message"] == warning["message"]

    model = PRESETS[DEFAULT_MODEL].name
    one.write("flowkit.yaml", config + f"search: {{model: {model}}}\n")
    assert "warnings" not in one.ok("status")


def test_a_stored_setting_is_no_failure_when_the_project_is_broken(one, user):
    one.write("flowkit.yaml", one.read("flowkit.yaml") + "\nbogus: 1\n")
    result = one.ok("config", key="search.threads", value=2)
    assert result["value"] == 2 and result["unavailable"][0]["method"] == "index"
