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
    ({"value": 1}, "invalid_request"),
    ({"unset": True}, "invalid_request"),
    ({"key": "search.external", "value": True, "unset": True}, "invalid_request"),
])
def test_invalid_config_changes_nothing(project, flowkit_home, args, code):
    project.ok("config", key="search.semantic", value="off")
    before = (flowkit_home / "config/config.yaml").read_text()
    project.fails("config", code, **args)
    assert (flowkit_home / "config/config.yaml").read_text() == before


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
