import pytest


def test_config_is_set_shown_and_unset(project, flowkit_home):
    assert project.ok("config")["config"] == {}
    assert project.ok("config", key="search.external", value=True)["value"] is True
    file = flowkit_home / "config/config.yaml"
    file.write_text("# mine\n" + file.read_text())
    project.ok("config", key="search.semantic", value="local")
    assert file.read_text() == "# mine\nsearch:\n  external: true\n  semantic: local\n"
    assert project.ok("config")["config"] == {"search": {"external": True, "semantic": "local"}}
    project.ok("config", key="search.external", unset=True)
    assert project.ok("config", key="search.external")["value"] is None


def test_config_hides_the_key(project):
    project.ok("config", key="search.http.key", value="secret")
    shown = [project.ok("config"), project.ok("config", key="search.http"), project.ok("config", key="search.http.key")]
    assert "secret" not in str(shown) and "hidden" in str(shown[2])


@pytest.mark.parametrize(("args", "code"), [
    ({"key": "search.external", "value": "yes"}, "schema_validation"),
    ({"key": "unknown", "value": 1}, "schema_validation"),
    ({"key": "search.semantic.deep", "value": 1}, "invalid_value"),
    ({"key": "search.model", "value": "unheard-of"}, "unknown_model"),
    ({"key": "search", "value": {"model": "unheard-of"}}, "unknown_model"),
    ({"key": "search.http.url", "value": "ftp://example.org/v1"}, "invalid_value"),
    ({"key": "search.http", "value": {"url": "example.org/v1"}}, "invalid_value"),
    ({"key": "search.http.url", "value": "http://[example.org"}, "invalid_value"),
    ({"key": "search.http.url", "value": "https://example.org:port/v1"}, "invalid_value"),
    ({"key": "search.http.url", "value": "https://user:pass@example.org/v1"}, "invalid_value"),
    ({"key": "search.http.url", "value": "https://example.org/вектор"}, "invalid_value"),
    ({"value": 1}, "invalid_request"),
    ({"unset": True}, "invalid_request"),
    ({"key": "search.external", "value": True, "unset": True}, "invalid_request"),
])
def test_invalid_config_changes_nothing(project, flowkit_home, args, code):
    project.ok("config", key="search.semantic", value="off")
    before = (flowkit_home / "config/config.yaml").read_text()
    project.fails("config", code, **args)
    assert (flowkit_home / "config/config.yaml").read_text() == before


def test_a_value_stored_earlier_does_not_stop_other_changes(project, flowkit_home):
    project.ok("config", key="search.semantic", value="off")
    file = flowkit_home / "config/config.yaml"
    file.write_text("search:\n  model: unheard-of\n  http: {url: 'ftp://example.org'}\n")
    project.ok("config", key="search.threads", value=2)
    project.ok("config", key="search.model", value="multilingual-e5-small")
    project.ok("config", key="search.http.url", unset=True)
    assert project.ok("config")["config"]["search"] == {"model": "multilingual-e5-small", "http": {}, "threads": 2}


@pytest.mark.parametrize(("text", "code", "named"), [
    ("search: {semantic: fast}\n", "schema_validation", "search.semantic: 'fast' is not one of"),
    ("serch: {}\n", "schema_validation", "'serch' was unexpected"),
    ("search: [\n", "invalid_yaml", "line 2"),
    ("", "invalid_yaml", "mapping"),
])
@pytest.mark.parametrize(("command", "args"), [
    ("config", {}), ("config", {"key": "search.semantic", "value": "local"}), ("fetch-model", {})])
def test_an_unusable_file_is_named_with_the_field_and_the_way_out(
        project, flowkit_home, text, code, named, command, args):
    project.ok("config", key="search.semantic", value="off")
    file = flowkit_home / "config/config.yaml"
    file.write_text(text)
    error = project.fails(command, code, **args)
    assert error["message"].startswith(str(file)) and named in error["message"] and "editor" in error["message"]
    assert error["details"]["source"] == str(file) and file.read_text() == text


@pytest.mark.parametrize("text", [
    "search: {http: {key: [sk-hidden]}}\n", "search: {http: 'key: sk-hidden'}\n", "search: [sk-hidden]\n",
    "search: {http: {key: !sk-hidden x}}\n",
    "search:\n  http:\n    key: 'sk-hidden\n"])
def test_a_key_in_an_unusable_file_is_not_repeated(project, flowkit_home, text):
    project.ok("config", key="search.semantic", value="off")
    (flowkit_home / "config/config.yaml").write_text(text)
    for command in ("config", "search"):
        answer = project.call(command, **({"query": "x"} if command == "search" else {}))
        assert not answer["ok"] and "sk-hidden" not in str(answer) and "editor" in answer["error"]["message"]


def test_a_settings_file_that_is_a_link_is_named(project, flowkit_home, tmp_path):
    project.ok("config", key="search.semantic", value="off")
    file = flowkit_home / "config/config.yaml"
    file.rename(tmp_path / "elsewhere.yaml")
    file.symlink_to(tmp_path / "elsewhere.yaml")
    error = project.fails("config", "invalid_path")
    assert error["message"].startswith(str(file)) and "not a link" in error["message"]


def test_a_choice_of_the_project_is_named_as_such(project):
    config = project.read("flowkit.yaml")
    project.write("flowkit.yaml", config + "search: {model: unheard-of}\n")
    assert "flowkit.yaml names" in project.fails("fetch-model", "unknown_model")["message"]
    project.write("flowkit.yaml", config + "search: {semantic: off}\n")
    assert project.ok("config", key="search.semantic", value="local")["unavailable"][0]["code"] == "semantic_off"


def test_instance_settings(sample):
    sample.ok("connect", extension="sample", folder="a")
    sample.write("a/instance.yaml", "format: 1\nextension: sample  # method\n")
    shown = sample.ok("settings", human=False, address="a")
    assert shown["settings"] == {"depth": {"defaults": {"investigate": "normal"}}}
    changed = sample.ok("settings", human=False, address="a", name="depth", value="deep")
    assert changed["settings"]["depth"]["value"] == "deep"
    assert sample.read("a/instance.yaml") == "format: 1\nextension: sample  # method\nsettings:\n  depth: deep\n"
    sample.fails("settings", "schema_validation", address="a", name="depth", value="abyssal")
    sample.fails("settings", "unknown_setting", address="a", name="width", value=1)
    sample.fails("settings", "unknown_setting", address="a", name="width")
    sample.fails("settings", "unknown_instance", address="b")
    sample.ok("settings", address="a", name="depth", unset=True)
    assert sample.read("a/instance.yaml") == "format: 1\nextension: sample  # method\n"
