import pytest

from flowkit.kernel.search.fragments import fragment
from flowkit.kernel.search.normalize import Normalizer


@pytest.mark.parametrize("forms", [
    ("резервная", "резервных", "Резервную"), ("ёлке", "елке", "ЁЛКА", "е\u0308лка"), ("за\u0301держка", "задержки"),
    ("connected", "connecting", "Connection"), ("notes", "note"), ("FTS5", "fts5"),
])
def test_word_forms_have_one_stem(forms):
    normalizer = Normalizer()
    assert len({normalizer.normalize(form) for form in forms}) == 1


def test_words_are_split_at_punctuation_and_underscores():
    assert Normalizer().normalize("field_changed: x-ray, 3.10") == "field chang x ray 3 10"


def test_tokens_point_into_the_original_text():
    text = "Ёлки, ﬁne"
    assert [(token.stem, text[token.start:token.end]) for token in Normalizer().tokens(text)] == [
        ("елк", "Ёлки"), ("fine", "ﬁne")]


def test_words_without_a_subject_are_left_out_of_queries():
    normalizer = Normalizer()
    assert normalizer.query_terms("Как мы считаем задержку и the delay, задержки") == ["счита", "задержк", "delay"]
    assert normalizer.query_terms("что это") == ["что", "эт"]
    assert normalizer.query_terms("?!") == []


@pytest.mark.parametrize(("query", "names"), [
    ("характеристики платы DShot600", [("dshot600",)]), ("что говорил Кукушкин", [("кукушкин",)]),
    ("Кукушкин говорил", []), ("что значит GIN?", [("gin",)]), ("сколько стоит livox", [("livox",)]),
    ("масло 5W-30", [("5w", "30")]), ("роутер 192.168.88.1", [("192", "168", "88", "1")]),
    ("нагреть до 350 градусов", []),
    ("set max_depth", [("max", "depth")]), ("Как это работает. Почему так", []), ("ГДЕ ЛЕЖИТ КЛЮЧ", []),
    ("how to connect", []), ("ошибка в QoS и QoS", [("qos",)]),
])
def test_words_written_like_names(query, names):
    assert Normalizer().query_names(query) == names


def test_fragment_shows_the_original_text_around_most_words():
    text = "Вступление. " * 60 + "Резервная копия хранится на Ёлке отдельно. " + "Прочее. " * 60
    normalizer = Normalizer()
    shown = fragment(text, set(normalizer.query_terms("копии резервные елка")), normalizer)
    assert "Резервная копия хранится на Ёлке" in shown and len(shown) < 300
    assert shown.startswith("…") and shown.endswith("…") and shown.strip("…") in text
    assert fragment(text, {"none"}, normalizer).startswith("Вступление.")
    assert fragment("Short", {"none"}, normalizer) == "Short"
    assert len(fragment("x" * 1000, {"none"}, normalizer)) == 281
