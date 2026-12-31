from pathlib import Path

import pytest

from flowkit.kernel.search.optional import PACKAGES


def semantic(workspace):
    return workspace.ok("index", human=False)["methods"]["semantic"]


def search(workspace, query="motor", **args):
    return workspace.ok("search", human=False, instance="a", query=query, **args)


@pytest.fixture
def slow(monkeypatch):
    """Let one search compute a single batch of vectors."""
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
    many(one, 40)
    first = search(one, "delay", limit=100)
    assert len(first["results"]) == 16 and first["waiting"]["chunks"] == 24
    assert "flowkit index sync" in first["waiting"]["message"]
    assert search(one, "delay")["waiting"]["chunks"] == 8
    assert "waiting" not in search(one, "delay")
    assert len(embedder.embedded) == 40


def test_the_rest_is_still_found_by_words(one, embedder, slow):
    many(one, 40)
    result = search(one, "39")
    assert [item["ref"] for item in result["results"]] == ["n39"] and result["waiting"]["chunks"] == 24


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
    first = one.ok("index", action="sync", seconds=8)
    assert first["methods"]["semantic"]["embedded_now"] == 32 and first["waiting"]["chunks"] == 8
    assert "flowkit index sync" in first["waiting"]["message"]
    assert "waiting" not in one.ok("index", action="sync", seconds=8)


def test_an_interrupted_sync_continues(one, embedder):
    many(one, 40)
    embedder.fail_after = 32
    with pytest.raises(KeyboardInterrupt):
        one.ok("index", action="sync")
    embedder.fail_after = None
    assert semantic(one)["embedded_chunks"] == 32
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
    without("numpy", "fastembed")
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
    assert search(one)["unavailable"][0]["code"] == "semantic_off"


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
