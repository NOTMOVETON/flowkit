from pathlib import Path
from threading import Thread

import pytest

from flowkit.kernel import api
from flowkit.kernel.search.optional import PACKAGES


def semantic(workspace):
    return workspace.ok("index", human=False)["methods"]["semantic"]


def search(workspace, query="motor", **args):
    return workspace.ok("search", human=False, instance="a", query=query, **args)


@pytest.fixture
def slow(monkeypatch):
    """Let one search compute a single batch of vectors, which is four."""
    from flowkit.kernel.search import pipeline
    monkeypatch.setattr(pipeline, "_CATCH_UP_SECONDS", 0.0)


def test_a_paraphrase_without_common_words_is_found(one, note, embedder):
    note(one, "a", "latency.md", "Задержка принята неизвестной")
    note(one, "a", "soup.md", "Борщ")
    result = search(one, "опоздание")
    assert [(item["ref"], item["found_by"]) for item in result["results"]] == [("latency", ["semantic"])]
    assert result["methods"] == ["lexical", "semantic"]
    assert "unavailable" not in result and "waiting" not in result
    both = search(one, "задержка")["results"][0]
    assert both["found_by"] == ["lexical", "semantic"]


def test_filters_and_scope_hold_for_meaning_too(nested, note, embedder, find):
    note(nested, "a", "one.md", "latency", type="report")
    note(nested, "a", "x/two.md", "latency")
    note(nested, "b", "three.md", "latency")
    assert set(find(nested, "delay")) == {"one", "two"}
    assert find(nested, "delay", type=["report"]) == ["one"] and find(nested, "delay", folder=["x"]) == ["two"]
    assert set(find(nested, "delay", project=True)) == {"one", "two", "b:three"}


def test_texts_are_embedded_lazily_and_once(one, note, embedder):
    note(one, "a", "n.md", f"# N\n## A\n{'latency ' * 70}\n## B\n{'soup ' * 70}")
    assert embedder.embedded == []
    assert semantic(one) == {"available": True, "embedder": "fake-1", "embedded_chunks": 0}
    assert one.ok("index")["waiting"]["chunks"] == 2
    search(one, "delay")
    assert len(embedder.embedded) == 2 and semantic(one)["embedded_chunks"] == 2
    note(one, "a", "n.md", f"# N\n## A\n{'latency ' * 70}\n## B\n{'clock ' * 70}")
    assert semantic(one)["embedded_chunks"] == 1
    search(one, "delay")
    search(one, "delay")
    assert len(embedder.embedded) == 3 and "clock" in embedder.embedded[-1]
    one.ok("describe", instance="a", note="n", type="report")
    assert one.ok("index", action="sync")["methods"]["semantic"]["embedded_chunks"] == 2
    assert len(embedder.embedded) == 3


def many(workspace, count):
    for number in range(count):
        workspace.write(f"a/n{number}.md", f"latency {number}")
    workspace.ok("register", instance="a", paths=[f"n{number}.md" for number in range(count)])


def test_a_search_embeds_a_bounded_part(one, embedder, slow):
    many(one, 10)
    first = search(one, "delay", limit=100)
    assert len(first["results"]) == 4 and first["waiting"]["chunks"] == 6
    assert "flowkit index sync" in first["waiting"]["message"]
    assert search(one, "delay")["waiting"]["chunks"] == 2
    assert "waiting" not in search(one, "delay")
    assert len(embedder.embedded) == 10


def test_the_rest_is_still_found_by_words(one, embedder, slow):
    many(one, 40)
    result = search(one, "39")
    assert [item["ref"] for item in result["results"]] == ["n39"] and result["waiting"]["chunks"] == 36


def test_sync_computes_all_vectors_and_says_so(one, embedder):
    many(one, 40)
    assert embedder.embedded == []  # Registration computes nothing.
    first = one.ok("index", action="sync")
    assert (first["chunks"], first["methods"]["semantic"]["embedded_chunks"]) == (40, 40)
    assert first["methods"]["semantic"]["embedded_now"] == 40 and "waiting" not in first
    assert "embedded_now" not in one.ok("index", action="sync")["methods"]["semantic"]
    search(one, "delay")
    assert len(embedder.embedded) == 40


def test_a_sync_with_a_time_limit_goes_on_in_the_next_one(one, embedder, monkeypatch):
    from flowkit.kernel.search import semantic as module
    many(one, 40)
    clock = iter(range(0, 1000, 5))
    monkeypatch.setattr(module, "monotonic", lambda: next(clock))
    # Each look at the clock takes five seconds here, so a batch takes five and stays small.
    first = one.ok("index", action="sync", seconds=90)
    assert first["methods"]["semantic"]["embedded_now"] == 36 and first["waiting"]["chunks"] == 4
    # 32 of them were timed: five seconds for four.
    assert first["waiting"]["message"].endswith("flowkit index sync, which takes less than a minute")
    assert "waiting" not in one.ok("index", action="sync", seconds=90)


def test_an_interrupted_sync_continues(one, embedder):
    many(one, 40)
    embedder.fail_after = 28
    with pytest.raises(KeyboardInterrupt):
        one.ok("index", action="sync")
    embedder.fail_after = None
    assert semantic(one)["embedded_chunks"] == 28
    assert one.ok("index", action="sync")["methods"]["semantic"]["embedded_chunks"] == 40
    assert len(embedder.embedded) == len(set(embedder.embedded)) == 40


def test_another_embedder_embeds_everything_again(one, note, embedder, parts, index_folder):
    note(one, "a", "n.md", "latency")
    search(one, "delay")
    other = type(embedder)("fake-2", [*embedder.concepts, {"motor"}])
    parts.embedders["local"] = lambda context: other
    assert semantic(one) == {"available": True, "embedder": "fake-2", "embedded_chunks": 0}
    assert [item["ref"] for item in search(one, "delay")["results"]] == ["n"]
    assert len(other.embedded) == 1 and semantic(one)["embedded_chunks"] == 1
    assert len(list(index_folder.glob("vectors-*"))) == 1


def test_vectors_of_deleted_texts_are_removed_by_sync(one, note, embedder, index_folder):
    many(one, 10)
    one.ok("index", action="sync")
    size = next(index_folder.glob("vectors-*")).stat().st_size
    assert size == 10 * 3 * 4
    for number in range(8):
        one.ok("forget", instance="a", note=f"n{number}")
    assert {item["ref"] for item in search(one, "delay")["results"]} == {"n8", "n9"}
    one.ok("index", action="sync")
    files = list(index_folder.glob("vectors-*"))
    assert len(files) == 1 and files[0].stat().st_size == 2 * 3 * 4
    assert {item["ref"] for item in search(one, "delay")["results"]} == {"n8", "n9"}
    assert len(embedder.embedded) == 10


@pytest.mark.parametrize("damage", ["delete", "truncate"])
def test_a_damaged_matrix_is_computed_again(one, note, embedder, index_folder, damage):
    note(one, "a", "n.md", "latency")
    search(one, "delay")
    file = next(index_folder.glob("vectors-*"))
    file.unlink() if damage == "delete" else file.write_bytes(b"")
    assert [item["ref"] for item in search(one, "delay")["results"]] == ["n"]
    assert len(embedder.embedded) == 2


def test_weakly_related_notes_are_left_out_when_there_are_many(one, embedder):
    for number in range(12):
        one.write(f"a/n{number}.md", "latency" if number < 2 else f"latency clock clock clock soup {number}")
    one.ok("register", instance="a", paths=[f"n{number}.md" for number in range(12)])
    assert {item["ref"] for item in search(one, "delay")["results"]} == {"n0", "n1"}


def test_a_failing_embedder_leaves_search_by_words(one, note, embedder):
    note(one, "a", "n.md", "latency motor")
    embedder.embed_documents = lambda texts: []
    result = search(one)
    assert [item["ref"] for item in result["results"]] == ["n"] and result["methods"] == ["lexical"]
    assert result["unavailable"][0]["code"] == "embedding_failed"


def test_without_the_packages_search_is_lexical_and_says_so(one, note, without):
    note(one, "a", "n.md", "motor")
    without("numpy", "onnxruntime", "tokenizers")
    result = search(one)
    assert [item["ref"] for item in result["results"]] == ["n"] and result["methods"] == ["lexical"]
    [reason] = result["unavailable"]
    assert (reason["method"], reason["code"]) == ("semantic", "semantic_not_installed")
    assert reason["enable"].startswith("uv pip install")
    assert semantic(one)["available"] is False


def test_the_advice_installs_what_the_extra_declares():
    project = (Path(__file__).parents[3] / "pyproject.toml").read_text(encoding="utf-8")
    assert "semantic = [{}]".format(", ".join(f'"{name}"' for name in PACKAGES)) in project


def test_semantic_search_can_be_switched_off(one, note):
    note(one, "a", "n.md", "motor")
    one.ok("config", key="search.semantic", value="off")
    [reason] = search(one)["unavailable"]
    assert (reason["code"], reason["enable"]) == ("semantic_off", "flowkit config search.semantic local")
    one.write("flowkit.yaml", one.read("flowkit.yaml") + "search: {semantic: off}\n")
    [reason] = search(one)["unavailable"]
    assert reason["code"] == "semantic_off" and "flowkit.yaml" in reason["message"]
    assert "enable" not in reason, "The project wins over the settings of the user"


def test_a_common_word_does_not_outrank_the_best_match_by_meaning(one, embedder):
    """One accidental word of several against a paraphrase; found by a run with a real model."""
    one.write("a/nets.md", "# Сеть\n\nПрофиль теряет сообщения при плохой связи, борщ часы")
    one.write("a/soup.md", "# Борщ\n\nборщ суп суп")
    one.write("a/clock.md", "# Часы\n\nчасы")
    one.ok("register", instance="a", paths=["nets.md", "soup.md", "clock.md"])
    result = search(one, "почему первое soup не теряет цвет")["results"]
    assert [(item["ref"], item["found_by"]) for item in result] == [
        ("soup", ["semantic"]), ("nets", ["lexical", "semantic"])]
    # Without search by meaning the single word is still enough.
    one.ok("config", key="search.semantic", value="off")
    assert [item["ref"] for item in search(one, "почему первое soup не теряет цвет")["results"]] == ["nets"]


def test_a_rare_name_wins_over_meaning(one, embedder):
    one.write("a/motor.md", "# Регулятор\n\nПротокол DShot600 для мотора")
    for number in range(3):
        one.write(f"a/late{number}.md", f"# Заметка {number}\n\nзадержка latency")
    one.ok("register", instance="a", paths=["motor.md", *(f"late{number}.md" for number in range(3))])
    found = search(one, "какая задержка и цена у платы с DShot600")["results"]
    assert found[0]["ref"] == "motor" and {item["ref"] for item in found[1:]} == {"late0", "late1", "late2"}


def test_what_is_waiting_comes_with_the_time_it_takes(one, embedder):
    many(one, 30)
    embedder.pace = 10.0
    assert one.ok("index")["waiting"] == {"chunks": 30, "message": (
        "Search by meaning does not know these parts of notes yet; search by words does. Finish with: flowkit index "
        "sync, which takes about 5 minutes")}
    embedder.pace = None
    assert one.ok("index")["waiting"]["message"].endswith("flowkit index sync")


def test_a_sync_tells_how_far_it_is_and_can_be_stopped(one, embedder):
    many(one, 40)
    told, stop = [], []

    def sync():
        return api.dispatch("index", {"action": "sync"}, root=one.root, cancelled=lambda: bool(stop),
                            progress=lambda done, total, left: (told.append((done, total)), stop.append(done >= 12)
                                                                if done >= 12 else None))
    assert sync()["error"]["code"] == "cancelled"
    assert told == [(4, 40), (12, 40)] and semantic(one)["embedded_chunks"] == 28
    stop.clear()
    told.clear()
    assert one.ok("index", action="sync")["methods"]["semantic"]["embedded_now"] == 12
    assert len(embedder.embedded) == 40


def test_changing_what_a_note_is_about_embeds_it_again(one, note, embedder):
    note(one, "a", "n.md", "# Motor\n\nNothing else")
    assert search(one, "latency")["results"] == []
    one.ok("describe", instance="a", note="n", about="Where the delay comes from")
    assert [item["found_by"] for item in search(one, "latency")["results"]] == [["semantic"]]
    assert len(embedder.embedded) == 2 and "Where the delay comes from" in embedder.embedded[-1]
    long = "\n\n".join(f"## Part {number}\n\n" + "Nothing else here. " * 40 for number in range(3))
    note(one, "a", "long.md", long, about="Clocks")
    one.ok("index", action="sync")
    assert len(embedder.embedded) == 5 and all("Clocks" in text for text in embedder.embedded[2:])
    one.ok("describe", instance="a", note="long", about="Watches")
    one.ok("index", action="sync")
    assert len(embedder.embedded) == 8 and all("Watches" in text for text in embedder.embedded[5:])


def test_a_process_that_keeps_things_still_sees_every_change(one, note, embedder):
    """The maps, stems and vectors kept between commands must never be older than the files."""
    kept = api.Kept()

    def found(query="delay"):
        result = api.dispatch("search", {"instance": "a", "query": query}, root=one.root, kept=kept)
        return {item["ref"] for item in result["results"]}
    note(one, "a", "n.md", "latency")
    note(one, "a", "soup.md", "борщ")
    assert found() == {"n"} == found() and found("суп") == {"soup"}
    # These commands run in processes of their own.
    note(one, "a", "more.md", "опоздание")
    assert found() == {"n", "more"}
    note(one, "a", "n.md", "clock")
    assert found() == {"more"}
    one.ok("forget", instance="a", note="more")
    one.ok("index", action="sync")
    assert found() == set() and found("часы") == {"n"}
    one.ok("index", action="rebuild")
    assert found("часы") == {"n"}
    one.ok("describe", instance="a", note="n", id="renamed")
    assert found("часы") == {"renamed"}


def test_a_note_registered_during_a_sync_waits_for_the_next_one(one, note, embedder):
    for number in range(12):
        note(one, "a", f"n{number}.md", f"soup {number}")
    embed = embedder.embed_documents

    def meanwhile(texts):
        embedder.embed_documents = embed
        note(one, "a", "n11.md", "delay")
        return embed(texts)
    embedder.embed_documents = meanwhile
    first = one.ok("index", action="sync")
    assert first["methods"]["semantic"]["embedded_now"] == 11 and first["waiting"]["chunks"] == 1
    assert "waiting" not in one.ok("index", action="sync")
    assert [item["ref"] for item in search(one, "latency")["results"]] == ["n11"]


def test_searches_and_registrations_run_side_by_side(one, note, embedder):
    kept, failed = api.Kept(), []
    for number in range(6):
        note(one, "a", f"n{number}.md", f"soup delay {number}")

    def run(command, args):
        try:
            result = api.dispatch(command, args, session="s1", root=one.root, kept=kept)  # It wrote the notes.
            failed.extend([] if result["ok"] else [result])
        except Exception as exc:
            failed.append(exc)

    def write():
        for turn in range(8):
            one.write(f"a/n{turn % 6}.md", f"soup x2 clock {turn}")
            run("register", {"instance": "a", "paths": [f"n{turn % 6}.md"]})
    threads = [Thread(target=write), *(Thread(target=lambda: [
        run("search", {"instance": "a", "query": "борщ X2"}) for _ in range(8)]) for _ in range(3))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert failed == []
    asked = {"instance": "a", "query": "clock"}
    assert (api.dispatch("search", asked, session="s", root=one.root, kept=kept)
            == api.dispatch("search", asked, session="s", root=one.root))
