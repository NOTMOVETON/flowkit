from flowkit.kernel.search.api import Hit
from flowkit.kernel.search.fusion import fuse
from flowkit.kernel.search.graph import expand


def linked(*pairs):
    result = {}
    for one, other in pairs:
        result.setdefault(one, set()).add(other)
        result.setdefault(other, set()).add(one)
    return {node: sorted(others) for node, others in result.items()}


def test_shortest_ways_through_a_diamond_with_a_cycle():
    graph = linked("ba", "ca", "dc", "db")
    assert expand("d", graph, 0) == {"d": ()}
    assert list(expand("d", graph, 1)) == ["d", "b", "c"]
    ways = expand("d", graph, 8)
    assert list(ways) == ["d", "b", "c", "a"]
    assert ways["a"] == ("d", "b")


def test_the_nearest_and_then_the_better_hit_leads_the_way():
    graph = linked("ba", "ca", "dc", "db")
    assert expand("db", graph, 8)["a"] == ("b",)
    assert expand("cb", graph, 8)["a"] == ("c",)
    assert expand("cb", graph, 8)["d"] == ("c",)


def test_reciprocal_rank_fusion():
    fused = fuse({"lexical": [Hit(1, 10, 9.0), Hit(2, 20, 1.0)], "semantic": [Hit(3, 30, 0.9), Hit(2, 21, 0.8)]})
    assert [(item.document, item.chunk, item.found_by) for item in fused] == [
        (2, 20, ("lexical", "semantic")), (1, 10, ("lexical",)), (3, 30, ("semantic",))]
    assert fused[0].score == 2 / 62 and fused[1].score == 1 / 61
    # The better rank decides which chunk is shown.
    assert fuse({"lexical": [Hit(1, 10, 1.0), Hit(2, 20, 1.0)], "semantic": [Hit(2, 21, 0.8)]})[0].chunk == 21
