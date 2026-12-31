import pytest

from flowkit.kernel.search.api import Document, Key


def by_ref(result):
    return {item["ref"]: item for item in result["results"]}


def test_a_hit_by_words_with_its_fragment(one, note):
    note(one, "a", "decisions/copies.md", "# Копии\n\n## Хранение\nРезервная копия лежит на Ёлке.\n", type="report",
         about="Where copies are kept")
    note(one, "a", "other.md", "Nothing of interest")
    result = one.ok("search", human=False, instance="a", query="поиск резервных копий")
    assert result["results"] == [{
        "ref": "copies", "edition": 1, "path": "a/decisions/copies.md", "type": "report",
        "fragment": "Резервная копия лежит на Ёлке.", "heading": "Копии > Хранение", "found_by": ["lexical"],
        "distance": 0, "via": []}]
    assert result["truncated"] is False and result["searched"] == ["a"] and result["methods"] == ["lexical"]


def test_the_title_the_name_and_the_description_are_searched(one, note, find):
    note(one, "a", "budget.txt", "1 2 3")
    note(one, "a", "x.md", "text", about="Notes of the kickoff")
    note(one, "a", "empty.md", "\n")
    assert find(one, "budgets") == ["budget"]
    assert find(one, "kickoff") == ["x"]
    shown = one.ok("search", instance="a", query="empty")["results"][0]
    assert shown["ref"] == "empty" and shown["fragment"] == "empty"
    assert find(one, "?!") == [] and find(one, "absent") == []


def test_filters_apply_to_direct_hits(one, note, find):
    note(one, "a", "reports/one.md", "motor", type="report")
    note(one, "a", "reports/deep/two.md", "motor")
    note(one, "a", "three.md", "motor")
    assert set(find(one, "motor")) == {"one", "two", "three"}
    assert find(one, "motor", type=["report"]) == ["one"] == find(one, "motor", type=["sample.report"])
    assert set(find(one, "motor", folder=["reports"])) == {"one", "two"}
    assert find(one, "motor", folder=["reports/deep/", "none"], type=["note"]) == ["two"]
    one.ok("link", instance="a", note="one", relation="about", targets=["three"])
    linked = by_ref(one.ok("search", instance="a", query="motor", type=["report"], depth=1))
    assert linked["three"]["type"] == "note" and linked["three"]["found_by"] == ["link"]
    one.fails("search", "invalid_path", instance="a", query="motor", folder=["../b"])


def test_scopes(nested, note, find):
    for instance in ("a", "a.inner", "b"):
        note(nested, instance, "n.md", "motor")
    assert find(nested, "motor") == ["n"]
    assert find(nested, "motor", **{"in": "b"}) == ["b:n"]
    assert set(find(nested, "motor", tree="a")) == {"n", "a.inner:n"}
    assert find(nested, "motor", instance="b", tree="a.inner") == ["a.inner:n"]
    assert set(find(nested, "motor", instance="a.inner", project=True)) == {"n", "a:n", "b:n"}
    nested.fails("search", "invalid_request", instance="a", query="motor", tree="a", project=True)
    nested.fails("search", "unknown_instance", instance="a", query="motor", tree="c")
    nested.fails("search", "unknown_instance", instance="c", query="motor")


def test_without_an_instance_the_whole_project_is_searched(nested, note):
    for instance in ("a", "a.inner", "b"):
        note(nested, instance, "n.md", "motor")
    nested.ok("link", instance="b", note="n", relation="about", targets=["a:n"])
    nested.write("a/instance.yaml", nested.read("a/instance.yaml") + "extensions: {except: [second]}\n")

    def search(**args):
        return nested.ok("search", human=False, query="motor", **args)
    result = search()
    assert set(by_ref(result)) == {"a:n", "a.inner:n", "b:n"} and "instance" not in result
    assert result["searched"] == ["a", "a.inner", "b"]
    assert set(by_ref(search(project=True))) == set(by_ref(result))
    assert set(by_ref(search(tree="a"))) == {"a:n", "a.inner:n"}
    assert set(by_ref(search(depth=1, **{"in": "b"}))) == {"b:n", "a:n"}
    # An instance still sees only what is visible from it.
    assert set(by_ref(search(instance="a", project=True))) == {"n", "a.inner:n"}


def test_a_tree_from_the_project_root_holds_everything(sample, note, find):
    sample.ok("connect", extension="sample", folder=".", name="wiki")
    sample.ok("connect", extension="sample", folder="part")
    note(sample, "part", "n.md", "motor")
    assert find(sample, "motor", instance="wiki", tree="wiki") == ["part:n"]


def test_only_visible_instances_are_searched(nested, note, find):
    note(nested, "a", "n.md", "motor")
    note(nested, "b", "n.md", "motor")
    nested.write("a/instance.yaml", nested.read("a/instance.yaml") + "extensions: {except: [second]}\n")
    assert nested.ok("search", instance="a", query="motor", project=True)["searched"] == ["a", "a.inner"]
    assert find(nested, "motor", project=True) == ["n"]
    nested.fails("search", "not_visible", instance="a", query="motor", **{"in": "b"})
    assert set(find(nested, "motor", instance="b", project=True)) == {"n", "a:n"}


def test_links_across_instances(nested, note):
    note(nested, "a", "hit.md", "motor")
    note(nested, "b", "middle.md", "first", about="A step")
    note(nested, "a", "far.md", "second")
    nested.write("a/picture.png", "\0")
    nested.ok("register", instance="a", paths=["picture.png"])
    nested.ok("link", instance="b", note="middle", relation="based_on", targets=["a:hit@1"])
    nested.ok("link", instance="b", note="middle", relation="about", targets=["a:far", "a:picture"])

    def search(**args):
        return nested.ok("search", instance="a", query="motor", **args)
    assert list(by_ref(search(project=True))) == ["hit"]
    assert list(by_ref(search(project=True, depth=1))) == ["hit", "b:middle"]
    # Only direct hits are limited to the scope; links lead on to every visible instance.
    assert list(by_ref(search(depth=1))) == ["hit", "b:middle"]
    assert list(by_ref(search(depth=8))) == ["hit", "b:middle", "far", "picture"]
    found = by_ref(search(project=True, depth=8))
    assert list(found) == ["hit", "b:middle", "far", "picture"]
    assert found["b:middle"] == {
        "ref": "b:middle", "edition": 1, "path": "b/middle.md", "type": "note", "fragment": "A step", "heading": "",
        "found_by": ["link"], "distance": 1, "via": ["hit"]}
    assert (found["far"]["distance"], found["far"]["via"]) == (2, ["hit", "b:middle"])
    assert found["far"]["fragment"] == "second" and found["picture"]["fragment"] == ""


def test_the_limit_counts_notes_and_marks_what_is_left_out(one, note):
    long = "\n".join(f"## Part {number}\nmotor {'word ' * 100}" for number in range(8))
    note(one, "a", "long.md", long)
    for name in ("m1", "m2"):
        note(one, "a", f"{name}.md", "motor")
    note(one, "a", "linked.md", "nothing")
    one.ok("link", instance="a", note="m1", relation="about", targets=["linked"])

    def search(**args):
        result = one.ok("search", instance="a", query="motor", **args)
        return [item["ref"] for item in result["results"]], result["truncated"]
    everything, truncated = search(depth=1)
    assert sorted(everything) == ["linked", "long", "m1", "m2"] and not truncated and everything[-1] == "linked"
    assert search(depth=1, limit=3) == (everything[:3], True)
    assert search(limit=3) == (everything[:3], False)
    one.fails("search", "schema_validation", instance="a", query="motor", limit=101)
    one.fails("search", "schema_validation", instance="a", query="motor", depth=9)


def test_more_hits_than_a_retriever_returns_are_marked(one, note):
    for number in range(103):
        one.write(f"a/m{number}.md", "motor")
    one.ok("register", instance="a", paths=[f"m{number}.md" for number in range(103)])
    result = one.ok("search", instance="a", query="motor", limit=100)
    assert len(result["results"]) == 100 and result["truncated"]


def test_search_needs_an_approved_project(one, note):
    note(one, "a", "n.md", "motor")
    one.ok("revoke")
    one.fails("search", "project_not_approved", instance="a", query="motor")
    one.fails("index", "project_not_approved")


class Closed:
    """A source of closed works that uses only the public protocol."""

    name = "works"
    archive = True

    def listing(self, storage):
        return {"a": {"works.calc": "1"}}

    def load(self, storage, address, document_id):
        return Document(Key(self.name, address, document_id), "a/archive/works.yaml", "work", "archive", "Calculation",
                        "The motor budget is settled", "1")


def test_archived_documents_are_searched_on_request(one, note, find, parts):
    note(one, "a", "n.md", "motor")
    assert find(one, "motor", archive=True) == ["n"]
    parts.sources["works"] = Closed()
    assert find(one, "motor") == ["n"]
    found = by_ref(one.ok("search", instance="a", query="motor", archive=True, depth=2))
    assert set(found) == {"n", "works.calc"} and found["works.calc"]["edition"] is None
    assert find(one, "motor") == ["n"]
    assert one.ok("index", action="sync")["documents"] == 2


def close(workspace, name, *changes, instance="a", session="s"):
    from flowkit.kernel import api
    result = api.dispatch("set", {"instance": instance, "target": f"works.{name}", "changes": list(changes)},
                          session=session, root=workspace.root)
    assert result["ok"], result


def test_closed_works_are_found_in_the_archive(nested, note, find):
    note(nested, "a", "n.md", "motor")
    close(nested, "part", "title=Part", "outcome=The clock is monotonic", "status=done")
    close(nested, "budget", "title=Budget of the motor", "question=How much current", "open+=Is the fuse enough",
          "now=Comparing two suppliers", "outcome=Two amperes", "status=done")
    close(nested, "live", "title=Motor still in work")
    close(nested, "far", "title=Motor of the other", "status=cancelled", instance="b")
    assert find(nested, "motor") == ["n"]
    assert set(find(nested, "motor", archive=True)) == {"n", "works.budget"}
    assert set(find(nested, "motor", archive=True, project=True)) == {"n", "works.budget", "b:works.far"}
    for query in ("current", "fuse", "suppliers", "amperes"):
        assert find(nested, query, archive=True) == ["works.budget"], query
    [result] = nested.ok("search", instance="a", query="amperes", archive=True)["results"]
    assert result["type"] == "work" and result["path"] == "a/archive/works.yaml" and result["edition"] is None
    assert nested.ok("state", instance="a", target=result["ref"])["state"][result["ref"]]["outcome"] == "Two amperes"
    assert find(nested, "motor", archive=True, type=["work"]) == ["works.budget"]
    nested.ok("reopen", instance="a", target="works.budget")
    assert find(nested, "motor", archive=True) == ["n"]


def test_a_damaged_archive_does_not_stop_the_search(nested, find):
    close(nested, "gone", "title=Motor", "status=cancelled")
    close(nested, "far", "title=Motor", "status=cancelled", instance="b")
    nested.write("a/archive/works.yaml", "format: 9\n")
    assert find(nested, "motor", archive=True, instance="b") == ["works.far"]


def test_the_parts_exist_in_every_kernel(sample, user):
    from flowkit.kernel import api
    assert set(api.Kernel(sample.root, user).search_parts.sources) == {"notes", "works"}


def test_an_unreadable_map_is_reported_and_its_documents_wait(nested, note, find):
    note(nested, "a", "n.md", "motor")
    note(nested, "b", "n.md", "motor")
    good = nested.read("b/map.yaml")
    assert len(find(nested, "motor", project=True)) == 2
    nested.write("b/map.yaml", "format: 7\n")
    result = nested.ok("search", instance="a", query="motor", project=True)
    assert [item["code"] for item in result["unreadable"]] == ["invalid_map"]
    assert nested.ok("index")["documents"] == 2
    nested.write("b/map.yaml", good)
    assert nested.ok("index")["outdated"] == 0


@pytest.mark.parametrize("query", ['"motor', "motor AND", "motor*", "NEAR(motor", "a:b motor", "body : motor"])
def test_queries_are_plain_text(one, note, find, query):
    note(one, "a", "n.md", "motor")
    assert find(one, query) == ["n"]
