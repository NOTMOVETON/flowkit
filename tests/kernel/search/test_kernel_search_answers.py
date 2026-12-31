"""Several formulations of one question, the links shown with hits, and careful search."""

from __future__ import annotations

import pytest

from flowkit.kernel.search.api import Hit
from flowkit.kernel.search.fusion import fuse


def search(workspace, query="motor", instance="a", **args):
    return workspace.ok("search", human=False, instance=instance, query=query, **args)


def refs(result):
    return [item["ref"] for item in result["results"]]


# Several formulations.


def ranking(*documents):
    return {"lexical": [Hit(document, document * 10, 1.0) for document in documents]}


def test_a_note_that_several_formulations_find_rises():
    found = fuse([ranking(1, 2), ranking(3, 2), ranking(4, 2)])
    assert [item.document for item in found] == [2, 1, 3, 4]
    assert found[0].formulations == (0, 1, 2) and found[2].formulations == (1,)
    assert found[0].score == pytest.approx(3 / 7)


def test_the_best_hit_chooses_the_shown_part():
    [first, _] = fuse([{"lexical": [Hit(1, 10, 1.0), Hit(2, 20, 1.0)]}, {"semantic": [Hit(2, 21, 1.0)]}])
    assert (first.document, first.chunk, first.formulation) == (2, 21, 1)
    assert first.found_by == ("lexical", "semantic") and fuse([{}, {}]) == [] == fuse([])


def test_every_formulation_is_searched_and_named(one, note):
    note(one, "a", "valve.md", "# Valve\n\nThe valve sticks")
    note(one, "a", "tap.md", "# Tap\n\nА кран течёт, valve")
    note(one, "a", "pump.md", "# Pump\n\nThe pump is loud")
    alone = search(one, "valve")
    assert set(refs(alone)) == {"valve", "tap"} and "formulations" not in alone["results"][0]
    result = search(one, "valve", also=["кран", "loud pump"])
    assert {item["ref"]: item["formulations"] for item in result["results"]} == {
        "tap": [1, 2], "valve": [1], "pump": [3]}
    assert refs(result)[0] == "tap"
    [pump] = [item for item in result["results"] if item["ref"] == "pump"]
    assert pump["fragment"] == "The pump is loud"


def test_the_same_formulation_counts_once(one, note):
    note(one, "a", "n.md", "motor")
    assert "formulations" not in search(one, also=["motor"])["results"][0]
    # The numbers are still those of the caller.
    assert search(one, "valve", also=["valve", "motor"])["results"][0]["formulations"] == [3]


def test_meaning_is_asked_for_every_formulation(one, note, embedder):
    note(one, "a", "late.md", "latency")
    note(one, "a", "soup.md", "борщ")
    result = search(one, "delay", also=["суп"])
    assert {item["ref"]: (item["found_by"], item["formulations"]) for item in result["results"]} == {
        "late": (["semantic"], [1]), "soup": (["semantic"], [2])}
    assert len(embedder.embedded) == 2


def test_only_a_few_formulations_are_taken(one):
    one.fails("search", "schema_validation", instance="a", query="x", also=["y"] * 6)
    one.fails("search", "schema_validation", instance="a", query="x", also=[" "])


# Links of hits.


def test_a_hit_shows_what_it_is_linked_with(one, note):
    note(one, "a", "hit.md", "motor")
    note(one, "a", "ground.md", "first", about="Measured with a scope")
    note(one, "a", "later.md", "second")
    one.ok("link", instance="a", note="hit", relation="based_on", targets=["ground"])
    one.ok("link", instance="a", note="later", relation="refines", targets=["hit"])
    [hit] = search(one)["results"]
    assert hit["links"] == [{"relation": "based_on", "to": "ground", "about": "Measured with a scope"},
                            {"relation": "refines", "from": "later"}]
    assert "more_links" not in hit
    plain = search(one, "second")["results"][0]
    assert plain["links"] == [{"relation": "refines", "to": "hit"}]


def test_links_are_bounded_and_the_rest_is_counted(one, note):
    note(one, "a", "hit.md", "motor")
    names = [f"n{number}" for number in range(9)]
    for name in names:
        note(one, "a", f"{name}.md", "nothing", about="word " * 60)
    one.ok("link", instance="a", note="hit", relation="about", targets=names)
    [hit] = search(one)["results"]
    assert len(hit["links"]) == 6 and hit["more_links"] == 3
    assert all(len(link["about"]) <= 121 and link["about"].endswith("word…") for link in hit["links"])


def test_links_that_the_question_also_finds_come_first_and_shown_notes_last(one, note):
    note(one, "a", "hit.md", "motor motor motor", type="report")
    note(one, "a", "second.md", "motor", about="Another hit")
    for number in range(6):
        note(one, "a", f"n{number}.md", "nothing")
    note(one, "a", "wheel.md", "a wheel for it", about="Wheels")
    one.ok("link", instance="a", note="hit", relation="about",
           targets=["second", *(f"n{number}" for number in range(6)), "wheel"])
    result = search(one, "motor", also=["wheel"], limit=2)
    [hit] = [item for item in result["results"] if item["ref"] == "hit"]
    others = [link["to"] for link in hit["links"]]
    unseen = ({"second", "wheel"} - set(refs(result))).pop()
    assert others[0] == unseen and len(others) == 6 and hit["more_links"] == 2
    [shown] = [link for link in search(one, "motor", limit=2)["results"][0].get("links", []) if link["to"] == "second"
               ] or [None]
    assert shown is None or "about" not in shown


def test_only_the_first_hits_show_links(one):
    for number in range(8):
        one.write(f"a/m{number}.md", "motor")
    one.write("a/end.md", "nothing")
    one.ok("register", instance="a", paths=[*(f"m{number}.md" for number in range(8)), "end.md"])
    for number in range(8):
        one.ok("link", instance="a", note=f"m{number}", relation="about", targets=["end"])
    results = search(one)["results"]
    assert [("links" in item, item.get("more_links", 0)) for item in results] == [(True, 0)] * 5 + [(False, 1)] * 3


def test_links_to_what_is_not_visible_are_not_shown(nested, note):
    note(nested, "a", "hit.md", "motor")
    note(nested, "b", "other.md", "nothing")
    nested.ok("link", instance="b", note="other", relation="about", targets=["a:hit"])
    assert search(nested)["results"][0]["links"] == [{"relation": "about", "from": "b:other"}]
    nested.write("a/instance.yaml", nested.read("a/instance.yaml") + "extensions: {except: [second]}\n")
    hidden = search(nested)["results"][0]
    assert "links" not in hidden and "more_links" not in hidden


# Careful search.


@pytest.fixture
def ranked(one):
    """25 notes; words alone put those first that repeat the query more. The last one is what the reranker likes."""
    for number in range(25):
        one.write(f"a/n{number:02}.md", "motor " * (30 - number) + ("gold" if number == 12 else "") + " filler" * number)
    one.ok("register", instance="a", paths=[f"n{number:02}.md" for number in range(25)])
    return one


def test_the_reranker_is_asked_only_on_request(ranked, reranker):
    plain = search(ranked, limit=25)
    assert "careful" not in plain and reranker.read == []
    careful = search(ranked, limit=25, careful=True)
    [(query, texts)] = reranker.read
    assert query == "motor" and len(texts) == 20
    assert careful["careful"]["reranker"] == "fake-reranker" and careful["careful"]["read"] == 20
    assert careful["careful"]["seconds"] >= 0
    before, after = refs(plain), refs(careful)
    assert after.index("n12") < before.index("n12") and set(after) == set(before)
    assert after[20:] == before[20:], "What it did not read stays below"


@pytest.mark.parametrize("answer", ["short", "error"])
def test_a_reranker_that_fails_leaves_the_order(ranked, reranker, answer):
    from flowkit.kernel.errors import KernelError

    def scores(query, texts):
        if answer == "error":
            raise KernelError("reranking_failed", "Broken")
        return [1.0]
    reranker.scores = scores
    result = search(ranked, careful=True)
    assert refs(result) == refs(search(ranked)) and "careful" not in result
    assert ("careful", "reranking_failed") in [(item["method"], item["code"]) for item in result["unavailable"]]


def test_careful_search_without_hits(one, reranker):
    result = search(one, "absent", careful=True)
    assert result["results"] == [] and result["careful"]["read"] == 0 and reranker.read == []


def test_a_hit_that_changes_during_careful_search_is_left_out(ranked, reranker):
    scores = reranker.scores

    def meanwhile(query, texts):
        ranked.write("a/n01.md", "motor changed")
        ranked.ok("register", instance="a", paths=["n01.md"])
        return scores(query, texts)
    reranker.scores = meanwhile
    found = refs(search(ranked, careful=True, limit=30))
    assert len(found) == 24 and "n01" not in found
