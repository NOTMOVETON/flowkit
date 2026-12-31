"""What is taken out of the answer of a handler."""

from flowkit.kernel.secrets.masking import MASK, Mask, texts_in


def test_nothing_is_changed_without_secrets():
    data = {"a": ["", 1, None, True]}
    assert Mask().value(data) is data and Mask([""]).text("text", complete=False) == "text"


def test_every_form_is_masked():
    mask = Mask(['a"b\nü'])
    assert mask.text('1 a"b\nü 2 a\\"b\\n\\u00fc 3 a\\"b\\nü 4') == f"1 {MASK} 2 {MASK} 3 {MASK} 4"


def test_the_longer_secret_goes_first():
    assert Mask(["key", "key-long"]).text("key-long key") == f"{MASK} {MASK}"


def test_data_is_masked_inside():
    mask = Mask(["1234", "word"])
    assert mask.value({"word": ["a word", 1234, 12345, True, None, 1234.5]}) == {
        MASK: [f"a {MASK}", MASK, 12345, True, None, 1234.5]}


def test_known_texts_stay():
    known = texts_in({"a": ["word", 1234]})
    assert Mask(["1234", "word"]).value({"a": ["word", 1234, "my word"]}, known) == {"a": ["word", 1234, f"my {MASK}"]}


def test_the_beginning_of_a_secret_at_a_cut():
    mask = Mask(["secret-value"])
    assert mask.text("see secret-va", complete=False) == f"see {MASK}"
    assert mask.text("see secret-va") == "see secret-va"
    assert mask.text("see secret-val.", complete=False) == "see secret-val."
