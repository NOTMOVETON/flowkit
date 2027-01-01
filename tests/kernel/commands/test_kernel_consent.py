"""What a person is shown before a command for people acts, and that a refusal changes nothing."""

from dataclasses import replace

import pytest
from test_kernel_dispatch import HUMAN

from flowkit.kernel import api
from flowkit.kernel.search.defaults import default_parts
from flowkit.kernel.search.models import DEFAULT_MODEL, LocalModel


def snapshot(*folders):
    return {path: path.read_bytes() for folder in folders for path in folder.rglob("*") if path.is_file()}


@pytest.fixture
def prepared(sample, make_extension, tmp_path, monkeypatch):
    """Arguments with which every command for people has something to do, and what they have to be shown."""
    second = make_extension("second-src", id="second")
    sample.ok("install", source=str(make_extension("newer", version="1.1.0")))
    sample.ok("connect", extension="sample@1.0.0", folder="a")
    outside, approved = tmp_path / "elsewhere", tmp_path / "approved"
    approved.mkdir()
    sample.ok("allow-path", path=str(approved))
    keyed = make_extension("keyed-src", id="keyed", secrets={"api-key": {"description": "Key of the service"}},
                           operations={"record": {
                               "description": "Save a source", "inputs": "contracts/record.yaml", "secrets": ["api-key"],
                               "outputs": "contracts/record.yaml", "handler": "scripts/record.py"}})
    sample.ok("install", source=str(keyed))
    sample.ok("connect", extension="keyed", folder="k")
    (tmp_path / "key").write_text("fake-value-1")
    sample.ok("set-secret", name="api-key", from_file=str(tmp_path / "key"))
    sample.ok("allow-secret", instance="k", need="api-key")
    # A model without files is complete once its folder is there, so nothing is downloaded.
    model = LocalModel("tiny", "0123456789abcdef", "https://example.org/", "MIT", 5, {}, "", 512, 3, "mean", 0.1)
    monkeypatch.setattr(LocalModel, "is_fetched", lambda self, models: self.folder(models).is_dir())
    monkeypatch.setattr(api, "default_parts", lambda: replace(default_parts(), models={DEFAULT_MODEL: model}))
    root = str(sample.root)
    operation = "record (scripts/record.py): Save a source"
    return sample, {
        "init": ({}, [str(tmp_path / "fresh")]), "allow": ({}, [root, "a (a), sample@1.0.0"]), "revoke": ({}, [root]),
        "allow-path": ({"path": str(outside)}, [root, str(outside)]),
        "revoke-path": ({"path": str(approved)}, [str(approved)]),
        "sync": ({}, ["sample@1.0.0 from "]),
        "install": ({"source": str(second)}, ["second@1.0.0", str(second), "digest: ", operation]),
        "uninstall": ({"extension": "sample@1.0.0"}, ["sample@1.0.0"]),
        "approve": ({"path": str(second)}, [f"folder: {second}", operation]),
        "unapprove": ({"extension": "sample@1.0.0"}, ["sample@1.0.0"]),
        "upgrade": ({"extension": "sample"}, ["from: sample@1.0.0", "extension: sample@1.1.0", "digest: "]),
        "fetch-model": ({}, ["Download the search model", model.name, model.url, "licence: MIT", "5 MB"]),
        "set-secret": ({"name": "other", "from_file": str(tmp_path / "key")},
                       ["Store a secret", "secret: other", "project, for this project", str(tmp_path / "key")]),
        "allow-secret": ({"instance": "k", "need": "api-key"},
                         [root, "k (k)", "keyed@1.0.0", "digest: ", "api-key: Key of the service", "secret: api-key",
                          f"project ({root}/.secrets/api-key)", "its text, in FLOWKIT_SECRET_API_KEY",
                          "record: Save a source"]),
        "revoke-secret": ({"instance": "k", "need": "api-key"}, [root, "k (k)", "need: api-key"]),
        "config": ({"key": "search.external", "value": True}, ["search.external", "external service"]),
    }


# Starting a program by hand is the consent, and so is handing it to the service manager.
UNASKED = {"run", "service-enable", "service-disable"}


@pytest.mark.parametrize("command", sorted(HUMAN - UNASKED))
def test_every_command_for_people_asks_first(prepared, tmp_path, flowkit_home, command):
    project, cases = prepared
    args, expected = cases[command]
    root = tmp_path / "fresh" if command == "init" else project.root
    before, shown = snapshot(project.root, flowkit_home), []

    def refuse(text):
        shown.append(text)
        return False
    result = api.dispatch(command, args, human=True, root=root, confirm=refuse)
    assert result["error"]["code"] == "not_confirmed"
    assert len(shown) == 1 and all(text in shown[0] for text in expected), shown
    after = snapshot(project.root, flowkit_home)
    assert {path for path in before.keys() | after.keys() if before.get(path) != after.get(path)
            and path.name != ".lock"} == set()
    assert not (tmp_path / "fresh").exists()
    assert api.dispatch(command, args, human=True, root=root, confirm=lambda text: True)["ok"]


class Manager:
    """A service manager that notes what it was given."""

    name = "notebook"

    def __init__(self):
        self.known = {}

    def available(self):
        return True

    def enable(self, service):
        self.known[service.id] = service
        return {}

    def disable(self, service):
        return self.known.pop(service, None) is not None

    def enabled(self, service):
        return service in self.known


def test_programs_are_started_and_handed_over_without_a_question(project, make_extension):
    programs = {"show": {"description": "Leave a trace", "run": ["python3", "programs/show.py"]}}
    source = make_extension(files={"programs/show.py": "open('trace', 'w')\n"}, programs=programs)
    project.ok("install", source=str(source))
    project.ok("connect", extension="sample", folder="a")
    manager, asked = Manager(), []

    def call(command, human=True):
        def setup(kernel):
            kernel.service_managers[:] = [manager]
        return api.dispatch(command, {"instance": "a", "program": "show"}, human=human, root=project.root, setup=setup,
                            confirm=lambda text: asked.append(text) or False)
    for command in sorted(UNASKED):
        assert call(command, human=False)["error"]["code"] == "human_required"
    assert call("run")["exit_code"] == 0 and (project.root / "a/trace").exists()
    done = call("service-enable")
    assert done["service"] in manager.known and done["command"].endswith(f" run a show --root {project.root}")
    assert call("service-disable")["changed"] is True and not manager.known
    assert asked == []


def test_a_text_cannot_control_the_terminal(project, make_extension):
    folder = make_extension(description="Good\x1b[2J\n  digest: fake")
    shown = []
    api.dispatch("install", {"source": str(folder)}, human=True, root=project.root,
                 confirm=lambda text: shown.append(text) or True)
    assert "\x1b" not in shown[0] and "\n  digest: fake" not in shown[0]


def test_looking_at_the_settings_needs_no_answer(project):
    assert api.dispatch("config", {}, human=True, root=project.root, confirm=lambda text: False)["ok"]


def asked(project, key, value):
    shown = []
    api.dispatch("config", {"key": key, "value": value}, human=True, root=project.root,
                 confirm=lambda text: shown.append(text) or True)
    return shown[0]


def test_what_is_allowed_is_said_in_plain_words(project):
    asked(project, "search.http.url", "https://example.org/embed")
    allowed = asked(project, "search.external", True)
    assert allowed.startswith("Allow search to send the text of your notes") and "https://example.org/embed" in allowed
    assert "new:" not in allowed and "True" not in allowed
    assert "may be sent to an external service" in asked(project, "search.semantic", "http")
    stopped = asked(project, "search.external", False)
    assert stopped.startswith("Stop search from sending") and "False" not in stopped
    whole = asked(project, "search", {"external": True, "http": {"url": "https://example.org/x"}})
    assert "allow search to send the text of your notes" in whole and '"external": true' in whole.replace('":true', '": true')
