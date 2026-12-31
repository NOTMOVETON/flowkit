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
    fused = fuse([{"lexical": [Hit(1, 10, 9.0), Hit(2, 20, 1.0)], "semantic": [Hit(3, 30, 0.9), Hit(2, 21, 0.8)]}])
    assert [(item.document, item.chunk, item.found_by) for item in fused] == [
        (2, 20, ("lexical", "semantic")), (1, 10, ("lexical",)), (3, 30, ("semantic",))]
    assert fused[0].score == 2 / 7 and fused[1].score == 1 / 6
    # The better rank decides which chunk is shown.
    assert fuse([{"lexical": [Hit(1, 10, 1.0), Hit(2, 20, 1.0)], "semantic": [Hit(2, 21, 0.8)]}])[0].chunk == 21


def test_a_hit_counts_by_the_share_of_the_query_it_covers():
    meaning = [Hit(1, 10, 0.9), Hit(2, 20, 0.8), Hit(3, 30, 0.7)]

    def order(coverage):
        return [item.document for item in fuse([{"lexical": [Hit(2, 21, 5.0, coverage)], "semantic": meaning}])]
    assert order(0.2) == order(0.5) == [1, 2, 3]
    assert order(0.75) == order(1.0) == [2, 1, 3]
    # A weak hit does not choose the shown part either, and alone it is still a result.
    assert fuse([{"lexical": [Hit(2, 21, 5.0, 0.2)], "semantic": meaning}])[1].chunk == 20
    assert [item.document for item in fuse([{"lexical": [Hit(7, 70, 1.0, 0.1)]}])] == [7]
