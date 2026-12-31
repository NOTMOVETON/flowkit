"""Keeping a program running with the service manager of the user."""

from __future__ import annotations

import pytest

WHERE = {"instance": "a", "program": "show"}


def test_a_service_is_written_started_and_removed(lab, agent, systemctl, flowkit_home):
    done = lab.ok("service-enable", **WHERE)
    [unit] = systemctl.units.iterdir()
    assert done["unit"] == str(unit) and unit.name == f"{done['service']}.service"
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


def test_the_service_of_a_disconnected_instance_can_be_removed(lab, systemctl):
    lab.ok("service-enable", **WHERE)
    lab.ok("disconnect", address="a")
    assert lab.ok("service-disable", **WHERE)["changed"] is True and list(systemctl.units.iterdir()) == []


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
