"""How often the right note comes first with the real model. Skipped unless the model is on this machine.

``FLOWKIT_TEST_MODELS`` names the folder with downloaded models, ``<FlowKit home>/cache/models``. Nothing is
downloaded. Run with ``-s`` to see the numbers and the queries that miss.
"""

from __future__ import annotations

from importlib.util import find_spec
import os
from pathlib import Path

import pytest
import yaml

from flowkit.kernel.search.models import E5_SMALL

MODELS = os.environ.get("FLOWKIT_TEST_MODELS")
CASES = yaml.safe_load((Path(__file__).parent / "search_quality.yaml").read_text(encoding="utf-8"))
# How many queries of each kind must have the right note first and among the first three.
EXPECTED = {"paraphrase": (6, 8), "term": (10, 10), "mixed": (10, 10), "control": (16, 20)}

pytestmark = pytest.mark.skipif(
    MODELS is None or not E5_SMALL.is_fetched(Path(MODELS)) or find_spec("fastembed") is None,
    reason="needs the search model in FLOWKIT_TEST_MODELS and the extra semantic")


@pytest.fixture
def corpus(one, user):
    """All notes, registered and with vectors."""
    user.models.parent.mkdir(parents=True, exist_ok=True)
    user.models.symlink_to(MODELS)
    for title, text in CASES["notes"].items():
        one.write(f"a/{title}.md", f"# {title}\n\n{text}\n")
    one.ok("register", instance="a", paths=[f"{title}.md" for title in CASES["notes"]])
    assert one.ok("index", action="sync")["methods"]["semantic"]["embedded_now"] == len(CASES["notes"])
    return one


def test_the_right_note_comes_first(corpus):
    reached = {}
    for kind, queries in CASES["queries"].items():
        places = []
        for query, wanted in queries:
            found = corpus.ok("search", instance="a", query=query)["results"]
            titles = [Path(item["path"]).stem for item in found]
            places.append(titles.index(wanted) if wanted in titles else len(CASES["notes"]))
            if places[-1]:
                print(f"{kind}: {query}: {wanted} is not the first of {titles[:3]}")
        reached[kind] = sum(place == 0 for place in places), sum(place < 3 for place in places)
        print(f"{kind}: first {reached[kind][0]}, among three {reached[kind][1]} of {len(queries)}")
    assert all(got >= want for kind in EXPECTED for got, want in zip(reached[kind], EXPECTED[kind]))
