"""``open`` with a budget: whole sections in order of importance, and nothing lost."""

import pytest

from flowkit.kernel import api
from flowkit.kernel.context.document import Document
from flowkit.kernel.context.fitting import fit, whole
from flowkit.kernel.context.providers import Opened
from flowkit.kernel.errors import KernelError


def _answer(*texts, skill=()):
    document = Document({}, None)
    for number, text in enumerate(texts):
        document.add(f"s{number}", text, slot=f":s{number}")
    for text in skill:
        document.add("lab.check", text)
    return document.finish()


def test_an_answer_that_fits_stays_as_it_is(lab):
    plain = lab.ok("open", address="code")
    size = api.text_size(plain["text"])
    exact = lab.ok("open", address="code", budget=size)
    assert exact["text"] == plain["text"] and exact["delivered"] == plain["delivered"] and exact["omitted"] == []
    assert lab.ok("open", address="code", budget=size - 1)["omitted"] == [plain["delivered"][-1]]


@pytest.mark.parametrize("unit", ["characters", "bytes"])
def test_whole_sections_are_kept_from_the_start(unit):
    texts = ["# Первый", "## Second 🙂\n\ntext\n\n## A heading inside\n\nmore", "## Third"]
    answer = _answer(*texts)
    for budget in range(1, api.text_size(answer.text, unit) + 1):
        try:
            fitted = fit(answer, budget, unit, "`open`")
        except KernelError as exc:
            assert exc.code == "context_overflow" and exc.details["required"] > budget
            continue
        assert api.text_size(fitted.text, unit) <= budget
        count = len(fitted.delivered)
        assert fitted.delivered + fitted.omitted == ["s0", "s1", "s2"]
        assert list(fitted.given.delivered) == [f":s{number}" for number in range(count)]
        assert fitted.text.startswith("\n\n".join(texts[:count]))
        if fitted.omitted:
            assert fitted.text.count("Left out because of the size limit: ") == 1
    assert fitted == whole(answer)


def test_a_skill_is_given_whole_or_not_at_all():
    answer = _answer("# Entry", skill=["# lab.check", "Do it", "x" * 500])
    fitted = fit(answer, 300, "characters", "`open lab.check`")
    assert fitted.omitted == ["lab.check"] and "Do it" not in fitted.text and "`open lab.check`" in fitted.text


def test_an_omitted_skill_counts_as_not_opened(lab):
    size = api.text_size(lab.ok("open", address="research.check", inputs={"question": "Why?"})["text"])
    cut = lab.ok("open", address="research.check", inputs={"question": "Why?"}, budget=size - 1)
    assert cut["omitted"] == ["research.check"] and "Compare the cited wording." not in cut["text"]


def test_exactly_the_delivered_sections_are_acknowledged(lab):
    lab.write("flowkit.yaml", lab.root.joinpath("flowkit.yaml").read_text().replace(
        "Keep the example reproducible.", "Keep it reproducible. " + "x" * 3000))
    cut = lab.ok("open", budget=api.text_size(lab.ok("open")["text"]) - 2500)
    assert "xxx" not in cut["text"] and cut["omitted"]
    lab.ok("ack", token=cut["token"])
    later = lab.ok("open", address="code")
    assert "xxx" in later["text"] and not set(cut["delivered"]) & set(later["delivered"])


def test_a_budget_that_holds_nothing_is_refused(lab):
    error = lab.fails("open", "context_overflow", budget=20)
    assert error["details"]["budget"] == 20 and error["details"]["unit"] == "characters"
    lab.fails("open", "invalid_request", budget=1000, limit_bytes=1000)
    lab.fails("open", "schema_validation", budget=0)


def test_many_omitted_sections_are_counted():
    answer = _answer(*(f"## Section {number}\n\n{'x' * 200}" for number in range(30)))
    text = fit(answer, 700, "characters", "`open`").text
    assert "Section 2," in text and "and 16 more" in text and len(text) <= 700


def test_what_a_budget_leaves_out_is_not_noted_as_shown():
    shown = []
    document = Document({}, None)
    document.add("a", "short", slot=":a", shown=lambda: shown.append("a"))
    document.add("b", "x" * 500, slot=":b", shown=lambda: shown.append("b"))
    given = fit(document.finish(), 200, "characters", "`open`").given
    assert [item.source for item in given.fragments] == ["a"] and shown == []
    assert given.opened in (None, Opened())
