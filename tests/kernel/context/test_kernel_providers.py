"""Sections and state that other areas add to answers."""

import pytest
from kernel_contexts import STUDY, STUDY_FILES, ordered

from flowkit.kernel.commands.context import COMMANDS
from flowkit.kernel.context.entry import default_providers
from flowkit.kernel.context.providers import Opened, Section
from flowkit.kernel.errors import KernelError
from flowkit.kernel.sessions.delivery import Delivery

OPEN = next(command for command in COMMANDS if command.name == "open")


@pytest.fixture
def kernel(lab):
    return lab.kernel()


def opened(kernel, *, session="s", **args):
    return OPEN.run(kernel, session, args)


def acked(kernel, **args):
    result = opened(kernel, **args)
    if "token" in result:
        Delivery(kernel.database).acknowledge("s", result["token"])
    return result["text"]


def test_registered_sections_appear_in_order_and_are_remembered(kernel):
    seen = []
    counts = {"value": "2 changed notes"}

    def attention(kernel, session, scope):
        seen.append((session, scope.kind, scope.requested, scope.instance and scope.instance.address))
        if scope.kind == "project" and scope.requested:
            yield Section("counts", "## Attention")
        if scope.kind == "instance":
            yield Section("counts", counts["value"])

    kernel.providers.register("attention", attention, order=300)
    kernel.providers.register("works", lambda *_: [Section("", "## Active works")], order=200)
    kernel.providers.register("first", lambda *_: [Section("", "Before all")], order=0)
    ordered(acked(kernel), "Before all", "# Working with FlowKit", "## Instances", "## Active works", "## Attention")
    ordered(acked(kernel, address="code"), "# code", "## Skills", "## Active works", "2 changed notes")
    assert "2 changed notes" not in acked(kernel, address="code.discuss")
    counts["value"] = "3 changed notes"
    ordered(acked(kernel, address="code.discuss"), "3 changed notes", "# code.discuss")
    assert seen[:3] == [("s", "project", True, None), ("s", "project", False, None), ("s", "instance", True, "code")]
    assert ("s", "skill", True, "code") in seen


def test_observers_learn_what_was_opened(kernel):
    seen = []
    kernel.open_observers.append(lambda kernel, session, opened: seen.append((session, opened)))
    opened(kernel)
    opened(kernel, address="code")
    opened(kernel, address="code.discuss")
    assert seen[:2] == [("s", Opened())] * 2
    assert (seen[2][1].skill.endpoint, seen[2][1].work) == ("code.discuss", None)

    def refuse(kernel, session, opened):
        raise KernelError("blocked", "Not now")

    kernel.open_observers.append(refuse)
    assert refusal(kernel) == "blocked"


def test_names_of_providers_are_unique(kernel):
    with pytest.raises(ValueError):
        kernel.providers.register("context", lambda *_: [], order=1)


def refusal(kernel, **args):
    with pytest.raises(KernelError) as caught:
        opened(kernel, **args)
    return caught.value.code


def test_work_needs_a_provider(kernel):
    kernel.providers, kernel.open_observers = default_providers(), []
    assert refusal(kernel, address="code.discuss", work="calc") == "not_implemented"
    assert refusal(kernel, address="code", work="calc") == "invalid_request"
    assert refusal(kernel, work="calc") == "invalid_request"

    def works(kernel, session, scope):
        if scope.kind == "skill" and scope.work:
            yield Section("record", f"## Work `{scope.work}` for {scope.skill.endpoint}")

    kernel.providers.register("works", works, order=200, handles_work=True)
    for _ in range(2):
        text = acked(kernel, address="code.discuss", work="calc")
        assert text.endswith("## Work `calc` for code.discuss\n")
    assert "## Work" not in acked(kernel, address="code.discuss")


@pytest.fixture
def stateful(bare, make_method):
    manifest = {**STUDY, "entry": "latest", "state": {"queue": {"kind": "records", "fields": "brief.yaml"}},
                "assemblies": {"latest": {"state_fields": ["queue.next"]}, "head": {"text": "Head"}},
                "skills": {"resume": {"description": "Resume", "instructions": ["latest", "latest"]},
                           "caller": {"description": "Call", "instructions": {"text": "Go."},
                                      "use": {"resume": {"target": "resume", "assemble": ["latest"]}}}}}
    bare.ok("install", source=str(make_method(manifest, STUDY_FILES)))
    bare.write("flowkit.yaml", "format: 2\nextensions: {study: {version: 1.0.0}}\ninstances: [a, b]\n")
    bare.instance("a", extension="study")
    bare.instance("b", "state: {queue: false}\n", extension="study")
    return bare


def test_state_fields_show_one_snapshot(stateful):
    kernel = stateful.kernel()
    kernel.providers = default_providers()
    assert refusal(kernel, address="a.resume") == "not_implemented"
    calls = []

    def read(kernel, instance, item):
        calls.append((instance.address, item))
        return {"value": f"snapshot-{len(calls)}", "text": "{{task.question}}"}

    kernel.providers.register_state_reader(read)
    text = opened(kernel, address="a.resume")["text"]
    assert calls == [("a", "queue.next")]
    assert text.count("value: snapshot-1") == 3 and text.count("'{{task.question}}'") == 3
    ordered(text, "instance: a", "state:", "queue.next:")
    # A part that is switched off is neither read nor shown.
    assert "snapshot" not in opened(kernel, address="b.resume")["text"] and len(calls) == 1
    # Only the skill that owns the state shows it; a one-off call has none.
    assert "snapshot" not in opened(kernel, address="ext:study.resume", **{"from": "a"})["text"]


def test_state_stays_out_of_texts_for_callers(stateful):
    kernel = stateful.kernel()
    kernel.providers.register_state_reader(lambda *_: "private")
    with pytest.raises(KernelError) as caught:
        opened(kernel, address="a.caller")
    assert caught.value.code == "invalid_assembly"
    assert "private" not in stateful.ok("brief", address="a.resume")["text"]
