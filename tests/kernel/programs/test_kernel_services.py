"""Keeping a program running with the service manager of the user."""

from __future__ import annotations

import pytest

WHERE = {"instance": "a", "program": "show"}


def test_a_service_is_written_started_and_removed(lab, agent, systemctl, flowkit_home):
    done = lab.ok("service-enable", **WHERE)
    [unit] = systemctl.units.iterdir()
    assert done["unit"] == str(unit) and unit.name == f"{done['service']}.service"
    assert done["command"].endswith(f"/flowkit run a show --root {lab.root}")
    text = unit.read_text()
    assert f'/flowkit" "run" "a" "show" "--root" "{lab.root}"\n' in text and "KillMode=mixed" in text
    assert f'Environment="FLOWKIT_HOME={flowkit_home}"' in text
    assert systemctl.calls() == ["--user show-environment", "--user daemon-reload", f"--user enable {unit.name}",
                                 f"--user restart {unit.name}"]
    assert agent("programs")["programs"][0]["service"] is True
    assert lab.ok("service-disable", **WHERE)["changed"] is True
    assert not unit.exists() and f"--user disable --now {unit.name}" in systemctl.calls()
    assert lab.ok("service-disable", **WHERE)["changed"] is False


def test_only_what_a_person_enabled_starts_without_one(lab, agent, systemctl):
    assert agent("run", **WHERE)["error"]["code"] == "human_required"
    lab.ok("service-enable", **WHERE)
    assert agent("run", **WHERE)["exit_code"] == 0
    assert agent("run", **WHERE, arguments=["x"])["error"]["code"] == "human_required"
    assert agent("run", instance="a", program="stay")["error"]["code"] == "human_required"
    lab.ok("service-disable", **WHERE)
    assert agent("run", **WHERE)["error"]["code"] == "human_required"


@pytest.mark.parametrize("command", ["service-enable", "service-disable"])
def test_agents_do_not_manage_services(agent, systemctl, command):
    assert agent(command, **WHERE)["error"]["code"] == "human_required" and systemctl.calls() == []


def test_without_a_service_manager_the_command_names_the_way_by_hand(lab, systemctl):
    systemctl.refuse("show-environment")
    refused = lab.fails("service-enable", "service_unavailable", **WHERE)
    assert refused["message"].endswith("flowkit run a show") and not systemctl.units.exists()


def test_a_refused_service_leaves_nothing(lab, agent, systemctl):
    systemctl.refuse("restart")
    assert "no bus" in lab.fails("service-enable", "service_failed", **WHERE)["message"]
    assert list(systemctl.units.iterdir()) == [] and agent("run", **WHERE)["error"]["code"] == "human_required"


def test_a_program_that_runs_by_hand_is_not_doubled(lab, systemctl, staying):
    lab.fails("service-enable", "program_running", instance="a", program="stay")
    assert systemctl.calls() == ["--user show-environment"]


@pytest.fixture
def nested(lab):
    """An instance whose address is not the path of its folder."""
    lab.ok("connect", extension="sample", folder="area/lab", name="bench")
    return lab


def words(command):
    """Return the arguments of a command line for a service."""
    _, _, instance, program = command.split()
    return {"instance": instance, "program": program}


def test_disconnect_names_the_services_it_leaves(nested, agent, systemctl):
    assert "services_left" not in agent("disconnect", address="a")
    nested.ok("service-enable", instance="bench", program="show")
    left = agent("disconnect", address="bench")["services_left"]
    assert left["programs"] == ["show"] and left["commands"] == ["flowkit service-disable area/lab show"]
    assert len(list(systemctl.units.iterdir())) == 1 and not any("disable" in call for call in systemctl.calls())
    assert nested.ok("service-disable", **words(left["commands"][0]))["changed"] is True
    assert list(systemctl.units.iterdir()) == []


@pytest.mark.parametrize("given", ["bench", "area/lab", "./area/lab/"])
def test_the_service_of_a_disconnected_instance_can_be_removed(nested, systemctl, flowkit_home, given):
    nested.ok("service-enable", instance="bench", program="show")
    nested.ok("disconnect", address="bench")
    done = nested.ok("service-disable", instance=given, program="show")
    assert (done["path"], done["changed"]) == ("area/lab", True) and list(systemctl.units.iterdir()) == []
    assert not list((flowkit_home / "config/approvals").glob("service-*"))


def test_a_service_that_is_not_there_is_not_passed_over(nested, systemctl):
    nested.ok("service-enable", instance="bench", program="show")
    nested.ok("disconnect", address="bench")
    for given, program, code in (("workbench", "show", "unknown_instance"), ("bench", "stay", "unknown_instance"),
                                 ("a", "shwo", "unknown_program")):
        refused = nested.fails("service-disable", code, instance=given, program=program)
        assert refused["details"]["commands"] == ["flowkit service-disable area/lab show"]
        assert "flowkit service-disable area/lab show" in refused["message"]
    assert len(list(systemctl.units.iterdir())) == 1
    nested.ok("service-disable", instance="bench", program="show")
    assert "None is noted for this project" in nested.fails("service-disable", "unknown_instance", instance="bench",
                                                   program="show")["message"]


def test_the_folder_of_an_instance_with_a_service_moves(lab, agent, systemctl):
    lab.ok("service-enable", **WHERE)
    (lab.root / "a").rename(lab.root / "moved")
    left = agent("disconnect", address="a")["services_left"]
    assert left["commands"] == ["flowkit service-disable ./a show"]
    lab.ok("connect", extension="sample", folder="moved", name="a")
    assert agent("run", **WHERE)["error"]["code"] == "human_required"
    lab.ok("service-enable", **WHERE)
    assert lab.ok("service-disable", **WHERE)["path"] == "moved"
    # The address means the connected instance, so what the former one left is only named.
    refused = lab.fails("service-disable", "invalid_request", **WHERE)
    assert refused["details"]["commands"] == left["commands"] and len(list(systemctl.units.iterdir())) == 1
    assert lab.ok("service-disable", **words(left["commands"][0]))["path"] == "a"
    assert list(systemctl.units.iterdir()) == [] and lab.ok("service-disable", **WHERE)["changed"] is False


def test_an_address_never_means_the_service_of_another_connected_instance(lab, systemctl):
    lab.ok("disconnect", address="a")
    lab.ok("connect", extension="sample", folder="a", name="x")
    lab.ok("connect", extension="sample", folder="b", name="a")
    lab.ok("service-enable", instance="x", program="show")
    refused = lab.fails("service-disable", "invalid_request", **WHERE)
    assert refused["details"]["commands"] == ["flowkit service-disable ./a show"]
    assert len(list(systemctl.units.iterdir())) == 1
    assert lab.ok("service-disable", instance="x", program="show")["path"] == "a"


def test_an_address_that_two_gone_folders_had_is_not_guessed(nested, systemctl):
    nested.ok("service-enable", instance="bench", program="show")
    nested.ok("disconnect", address="bench")
    nested.ok("connect", extension="sample", folder="area/other", name="bench")
    nested.ok("service-enable", instance="bench", program="show")
    nested.ok("disconnect", address="bench")
    refused = nested.fails("service-disable", "invalid_request", instance="bench", program="show")
    assert refused["details"]["commands"] == [
        "flowkit service-disable area/lab show", "flowkit service-disable area/other show"]


@pytest.mark.parametrize("damage", ["address", "program", "all"])
def test_a_damaged_permission_harms_only_its_own_service(nested, agent, systemctl, flowkit_home, damage):
    nested.ok("service-enable", instance="bench", program="show")
    [record] = (flowkit_home / "config/approvals").glob("service-*")
    record.write_text("[" if damage == "all" else "".join(
        line for line in record.read_text().splitlines(True) if not line.startswith(f"{damage}:")))
    assert "services_left" not in agent("disconnect", address="a")
    assert nested.ok("service-disable", instance="bench", program="show")["changed"] is True
    assert not record.exists() and list(systemctl.units.iterdir()) == []


def test_a_permission_without_a_note_of_the_folder_still_holds(lab, agent, systemctl, flowkit_home):
    lab.ok("service-enable", **WHERE)
    [record] = (flowkit_home / "config/approvals").glob("service-*")
    lines = [line for line in record.read_text().splitlines(True) if not line.startswith(("instance:", "address:"))]
    record.write_text("".join(lines))
    assert agent("run", **WHERE)["exit_code"] == 0
    assert agent("disconnect", address="a")["services_left"]["programs"] == ["show"]
    assert lab.ok("service-disable", instance="./a", program="show")["changed"] is True


def test_the_unit_holds_no_secret(lab, systemctl, monkeypatch):
    monkeypatch.setenv("API_TOKEN", "fake-of-the-shell")
    lab.ok("service-enable", **WHERE)
    [unit] = systemctl.units.iterdir()
    names = {line.split("=")[1].strip('"') for line in unit.read_text().splitlines() if line.startswith("Environment")}
    assert names == {"PATH", "FLOWKIT_HOME"} and "fake-of-the-shell" not in unit.read_text()


def test_another_service_manager_joins_through_the_registry(lab):
    from flowkit.kernel import api

    class Notebook:
        name, known = "notebook", []

        def available(self):
            return True

        def enable(self, service):
            self.known.append(service)
            return {"note": service.description}

        def disable(self, service):
            return False

        def enabled(self, service):
            return service in {item.id for item in self.known}
    mine = Notebook()

    def setup(kernel):
        kernel.service_managers[:] = [mine]
    done = api.dispatch("service-enable", WHERE, human=True, root=lab.root, setup=setup)
    assert done["manager"] == "notebook" and mine.known[0].command[1:4] == ("run", "a", "show")
    assert api.dispatch("programs", {}, root=lab.root, setup=setup)["programs"][0]["service"] is True
