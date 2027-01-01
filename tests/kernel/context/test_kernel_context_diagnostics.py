"""Feedback sees only metadata of the context that arrived in a session."""

from hashlib import sha256

from flowkit.kernel import api
from flowkit.kernel.context.document import Document, TextOrigin
from flowkit.kernel.sessions.delivery import Delivery


def _digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def test_diagnostics_follow_the_confirmed_fragments_of_open(lab):
    delivery = Delivery(lab.kernel().database)
    opened = lab.ok("open", address="code.discuss", inputs={"question": "New design?"})
    assert delivery.diagnostics("main") == {"texts": []}
    assert lab.ok("ack", token=opened["token"], session="other")["acknowledged"] is False
    lab.ok("ack", token=opened["token"])

    snapshot = delivery.diagnostics("main")
    assert {key: snapshot[key] for key in ("instance", "skill", "extension")} == {
        "instance": "code", "skill": "discuss", "extension": "demo@1.0.0"}
    texts = {item["name"]: item for item in snapshot["texts"]}
    assert texts["code:context:entry:0"] == {
        "name": "code:context:entry:0", "extension": "demo@1.0.0", "instance": "code", "skill": None,
        "digest": _digest("Discuss before you design.")}
    assert texts["rules"]["digest"] == _digest("Record decisions in the lab documentation.")
    assert texts["talk"] == {
        "name": "talk", "extension": "demo@1.0.0", "instance": "code", "skill": "discuss",
        "digest": _digest("Compare the options with the user.")}
    brief = opened["text"].split("\n\n## Brief", 1)[1].split("\n\n## Inputs", 1)[0]
    assert texts["brief"]["digest"] == _digest("## Brief" + brief)
    assert "New design?" not in repr(snapshot)
    assert delivery.diagnostics("other") == {"texts": []}

    preview = lab.ok("brief", address="code.discuss")
    assert "token" not in preview and delivery.diagnostics("main") == snapshot
    warm = lab.ok("open", address="code.discuss", inputs={"question": "Different question?"})
    assert "Record decisions" not in warm["text"]
    lab.ok("ack", token=warm["token"])
    updated = {item["name"]: item for item in delivery.diagnostics("main")["texts"]}
    assert updated["brief"]["digest"] != texts["brief"]["digest"]
    assert updated["rules"] == texts["rules"]

    pending = lab.ok("open", address="code.discuss")
    lab.ok("reset")
    assert lab.ok("ack", token=pending["token"])["acknowledged"] is False
    assert delivery.diagnostics("main") == {"texts": []}


def test_budget_does_not_record_an_omitted_skill_or_replace_an_opening(lab):
    lab.text("code", ack=True)
    delivery = Delivery(lab.kernel().database)
    size = api.text_size(lab.ok("open", address="research.check", inputs={"question": "Why?"})["text"])
    part = lab.ok("open", address="research.check", inputs={"question": "Why?"}, budget=size - 1)
    assert part["omitted"] == ["research.check"]
    lab.ok("ack", token=part["token"])
    snapshot = delivery.diagnostics("main")
    assert snapshot["instance"] == "code" and snapshot["skill"] is None
    assert any(item["name"] == "research:context:description" for item in snapshot["texts"])
    assert all(item["skill"] is None for item in snapshot["texts"])

    lab.text("research.check", ack=True, inputs={"question": "Why?"})
    assert delivery.diagnostics("main")["skill"] == "check"
    lab.text(ack=True)
    snapshot = delivery.diagnostics("main")
    assert snapshot["instance"] is None and snapshot["skill"] is None and "extension" not in snapshot


def test_one_off_opening_records_the_skill_version_with_the_calling_instance(lab):
    lab.text("ext:study.check", ack=True, inputs={"question": "Why?"}, **{"from": "code"})
    snapshot = Delivery(lab.kernel().database).diagnostics("main")
    assert {key: snapshot[key] for key in ("instance", "skill", "extension")} == {
        "instance": "code", "skill": "check", "extension": "study@1.0.0"}
    texts = {item["name"]: item for item in snapshot["texts"]}
    assert texts["rules"]["extension"] == "demo@1.0.0"
    assert texts["rules"]["instance"] == "code"
    assert texts["ext:study.check instructions"]["extension"] == "study@1.0.0"


def test_assignment_opening_keeps_the_snapshot_in_the_executor_session(lab):
    assignment = lab.ok("assignments.create", address="code.architecture", inputs={"question": "Which design?"},
                        request_id="brief", child_session="worker", instructions="Review the alternative.")
    delivery = Delivery(lab.kernel().database)
    opened = lab.ok("open", session="worker", assignment=assignment["id"])
    assert delivery.diagnostics("worker") == {"texts": []}
    lab.ok("ack", session="worker", token=opened["token"])
    snapshot = delivery.diagnostics("worker")
    assert snapshot["instance"] == "code" and snapshot["skill"] == "architecture"
    texts = {item["name"]: item for item in snapshot["texts"]}
    assert texts["assignment instructions"]["digest"] == _digest("### From the assignment\n\nReview the alternative.")
    assert texts["brief"]["skill"] == "architecture"
    assert delivery.diagnostics("main") == {"texts": []}


def test_diagnostics_hash_the_text_that_was_shown_even_if_it_stands_for_another():
    origin = TextOrigin("demo@1.0.0", "a", "check")
    text = "Rules for an executor"
    entry = "## Rules\n\n" + text
    document = Document({})
    document.add("rules", text, slot="a:context:rules", stands_for=entry, origin=origin)
    answer = document.finish()
    assert answer.delivered == {"a:context:rules": _digest(entry)}
    assert answer.diagnostics[0]["digest"] == _digest(text)

    document = Document(answer.delivered)
    document.add("rules", text, slot="a:context:rules", stands_for=entry, origin=origin)
    assert document.finish().diagnostics == []
