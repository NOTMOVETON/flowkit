"""State in answers of ``open``: entries, ``open --work`` and ``state_fields``."""

from kernel_state import CONTRACTS, STATE, TODAY, Lab

from flowkit.kernel.io import content
from flowkit.kernel.storage import digests


def test_the_project_entry_lists_active_works(lab):
    assert "Active works" not in lab.text()
    lab.set("works.calc", "title=Latency calculation", "status=active", "now=Comparing two estimates")
    lab.set("works.idle", "title=Idle")
    lab.set("works.fire", "title=Fire", "status=active", "urgent=true", instance="b", session="s2")
    text = lab.text()
    assert text.index("## Instances") < text.index("## Active works") and "Idle" not in text
    assert ("- `b` · `fire` [urgent] — Fire — also open in another session\n"
            "- `a` · `calc` — Latency calculation — now: Comparing two estimates\n") in text
    # What the entry showed may be replaced; what it did not show may not.
    lab.text(session="s3")
    lab.set("works.calc", "now=Done comparing", session="s3")
    lab.set("works.calc", "question=Why?")
    lab.refuses("field_changed", "works.calc", "question=How?", session="s3")


def test_the_list_of_active_works_is_bounded(lab):
    records = "".join(f"  w{number}: {{title: Work {number}, status: active}}\n" for number in range(23))
    lab.workspace.write("a/state/works.yaml", f"format: 1\nworks:\n{records}")
    text = lab.text()
    assert "`w19`" in text and "`w20`" not in text and "- 3 more; `state <instance>` shows them" in text
    assert "- 3 more" in lab.text("a")


def test_the_instance_entry_lists_its_live_works_as_a_tree(lab):
    lab.set("works.group", "title=Group")
    lab.set("works.last", "title=Last", "after=[group]")
    lab.set("works.child", "title=Child", "parent=group", "status=active", "now=Going")
    text = lab.text("a")
    assert ("- `group` [open] — Group\n  - `child` [active] — Child — now: Going\n"
            "- `last` [open] — Last — after group") in text
    assert "## Works" not in lab.text("b")


def open_check(lab, **args):
    return lab.text("a.check", inputs={"task": "x"}, **args)


def test_opening_a_skill_with_a_work(lab):
    lab.set("works.calc", "title=Calc", "question=Why?")
    text = open_check(lab, work="calc", session="s2")
    assert text.index("## Instructions") < text.index("## Work `calc`") and "question: Why?" in text
    assert "skill: check" in text and "status: active" in text
    assert "This work is also open in another session." in text
    assert lab.works()["calc"] == {"title": "Calc", "status": "active", "skill": "check", "question": "Why?",
                                   "updated": TODAY}
    assert lab.ok("state", instance="a", target="works.calc")["open_in_another_session"] == ["works.calc"]
    # The whole record was shown, so the session may replace any field of it.
    lab.set("works.calc", "question=How?", "status=paused", session="s2")
    lab.text("a.investigate", inputs={"question": "x"}, work="calc")
    assert (lab.works()["calc"]["skill"], lab.works()["calc"]["status"]) == ("investigate", "paused")
    before = lab.workspace.read("a/state/works.yaml")
    open_check(lab)
    assert lab.workspace.read("a/state/works.yaml") == before


def test_a_refused_opening_changes_nothing(lab):
    lab.set("works.first", "title=First")
    lab.set("works.next", "title=Next", "after=[first]")
    lab.set("works.gone", "title=Gone", "status=cancelled")
    before = lab.workspace.read("a/state/works.yaml")
    inputs = {"task": "x"}
    lab.fails("open", "blocked", address="a.check", inputs=inputs, work="next")
    lab.fails("open", "unknown_work", address="a.check", inputs=inputs, work="none")
    lab.fails("open", "work_closed", address="a.check", inputs=inputs, work="gone")
    lab.fails("open", "context_overflow", address="a.check", inputs=inputs, work="first", limit_bytes=600)
    assert lab.workspace.read("a/state/works.yaml") == before


def test_texts_show_parts_and_fields(project, make_extension):
    project.ok("install", source=str(make_extension(
        state=STATE, files=CONTRACTS,
        assemblies={"order": {"state_fields": ["works", "queue.dds", "plan.limits.hours"]},
                    "method": "instructions/method.md"})))
    project.ok("connect", extension="sample", folder="a")
    lab = Lab(project)
    assert "works: {}\n  queue.dds: null\n  plan.limits.hours: null" in lab.text("a")
    lab.set("works.x", "title=X")
    lab.set("queue.dds", "due=soon")
    lab.set("plan", "limits.hours=8")
    text = lab.text("a")
    assert "  works:\n    x:\n      title: X" in text and "queue.dds:\n    due: soon\n  plan.limits.hours: 8" in text
    project.write("a/instance.yaml", "format: 1\nextension: sample\nstate: {queue: false}\n")
    assert "queue.dds" not in lab.text("a")


def test_entries_count_files_that_need_attention(lab):
    assert "need attention" not in lab.text() + lab.text("a")
    for path in ("x.md", "y.md", "z.md"):
        lab.note(path)
    lab.workspace.write("a/x.md", "Edited\n")
    (lab.root / "a/y.md").unlink()
    (lab.root / "a/z.md").rename(lab.root / "a/moved.md")
    lab.workspace.write("a/new.md", "New\n")
    line = "- `a` — 1 changed, 1 missing, 1 new"
    text = lab.text()
    assert line in text and "- `b`" not in text[text.index("need attention"):]
    assert "moved.md" in lab.workspace.read("a/map.yaml")
    assert line in lab.text("a") and "need attention" not in lab.text("b")
    lab.workspace.write("b/map.yaml", "format: 9\n")
    assert "- `b` — cannot be checked: " in lab.text()


def test_repeated_checks_read_only_changed_files(lab, monkeypatch):
    lab.note("x.md")
    lab.note("y.md")
    monkeypatch.setattr(digests, "SETTLED_NS", -10**12)
    lab.ok("check", instance="a")
    read = []

    def reading(root, path):
        read.append(path)
        return content.read_content(root, path)

    monkeypatch.setattr(digests, "read_content", reading)
    assert lab.ok("check", instance="a")["instances"] == [{"instance": "a", "unchanged": 2}] and read == []
    assert lab.ok("read", instance="a", ref="x")["status"] == "unchanged" and read == []
    same_size = "Text of X.md\n"
    lab.workspace.write("a/x.md", same_size)
    assert lab.ok("check", instance="a")["instances"][0]["changed"] == [{"path": "x.md", "id": "x"}]
    assert read == ["a/x.md"]
    lab.workspace.write(".flowkit/digests.json", "{damaged")
    assert lab.ok("check", instance="a")["instances"][0]["unchanged"] == 1


def test_fresh_files_are_not_trusted_by_their_times(lab):
    lab.note("x.md")
    lab.ok("check", instance="a")
    assert not (lab.root / ".flowkit/digests.json").exists()
