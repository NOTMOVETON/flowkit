"""Two-phase delivery: an answer counts only after it was confirmed."""

from hashlib import sha256

import pytest

from flowkit.kernel.context.document import TextDiagnostic
from flowkit.kernel.errors import KernelError
from flowkit.kernel.io.store import Area, Store
from flowkit.kernel.sessions.delivery import Delivery, _TABLES


@pytest.fixture
def delivery(tmp_path):
    return Delivery(Store(tmp_path))


def test_only_a_confirmation_records_a_text(delivery):
    old = delivery.prepare("root", {"project": "v1"})
    assert delivery.received("root") == {}
    new = delivery.prepare("root", {"project": "v2"})
    assert delivery.acknowledge("root", new) is True
    assert delivery.received("root") == {"project": "v2"}
    # The late confirmation of an older answer does not win.
    assert delivery.acknowledge("root", old) is True
    assert delivery.received("root") == {"project": "v2"}
    assert delivery.received("architect") == {}
    delivery.reset("root")
    assert delivery.received("root") == {}
    assert delivery.acknowledge("root", new) is False


def test_a_late_confirmation_adds_what_is_missing(delivery):
    earlier = delivery.prepare("s", {"a": "1", "b": "2"})
    later = delivery.prepare("s", {"b": "3", "c": "4"})
    delivery.acknowledge("s", later)
    delivery.acknowledge("s", earlier)
    assert delivery.acknowledge("s", earlier) is False
    assert delivery.received("s") == {"a": "1", "b": "3", "c": "4"}


def _text(name, text, version="1.0.0"):
    return TextDiagnostic(name=name, digest=sha256(text.encode("utf-8")).hexdigest(),
                          extension=f"demo@{version}", instance="a", skill="check")


def test_diagnostics_keep_the_latest_text_and_opening_when_acknowledged_out_of_order(delivery):
    old_intro = _text("intro", "Old intro")
    other = _text("rules", "Only the earlier answer contains this")
    old_opening = {"instance": "a", "skill": "check", "extension": "demo@1.0.0"}
    early = delivery.prepare("s", {}, texts=[old_intro, other], opening=old_opening)
    new_intro = _text("intro", "New intro", "2.0.0")
    another_intro = _text("intro", "Another part of the same assembly", "2.0.0")
    new_opening = {"instance": "a", "skill": "check", "extension": "demo@2.0.0"}
    late = delivery.prepare("s", {}, texts=[new_intro, another_intro], opening=new_opening)
    assert delivery.diagnostics("s") == {"texts": []}
    assert delivery.acknowledge("s", late) is True
    assert delivery.acknowledge("s", early) is True
    assert delivery.diagnostics("s") == {**new_opening, "texts": [other, new_intro, another_intro]}

    pending = delivery.prepare("s", {}, texts=[old_intro], opening=old_opening)
    delivery.reset("s")
    assert delivery.acknowledge("s", pending) is False
    assert delivery.diagnostics("s") == {"texts": []}


def test_existing_delivery_state_and_pending_tokens_survive_migration(tmp_path):
    store = Store(tmp_path)
    token = "1" * 32
    with store.transaction(Area("delivery", (_TABLES.migrations[0],))) as db:
        db.execute("INSERT INTO pending (token, session, slots) VALUES (?, ?, ?)", (token, "s", '{"entry":"new"}'))
        db.execute("INSERT INTO delivered (session, slot, digest, seq) VALUES (?, ?, ?, ?)", ("s", "previous", "old", 0))

    delivery = Delivery(store)
    assert delivery.diagnostics("s") == {"texts": []}
    assert delivery.acknowledge("s", token) is True
    assert delivery.received("s") == {"entry": "new", "previous": "old"}
    assert delivery.diagnostics("s") == {"texts": []}


def test_tokens_belong_to_one_session_and_one_project(tmp_path):
    (tmp_path / "other").mkdir()
    first, second = Delivery(Store(tmp_path)), Delivery(Store(tmp_path / "other"))
    token = first.prepare("main", {"project": "one"})
    assert first.acknowledge("worker", token) is False
    assert second.acknowledge("main", token) is False
    assert first.received("main") == first.received("worker") == second.received("main") == {}
    assert first.acknowledge("main", token) is True


def test_reset_also_drops_waiting_tokens_of_that_session_only(delivery):
    waiting = delivery.prepare("main", {"more": "two"})
    worker = delivery.prepare("worker", {"other": "three"})
    delivery.reset("main")
    delivery.acknowledge("main", waiting)
    delivery.acknowledge("worker", worker)
    assert delivery.received("main") == {}
    assert delivery.received("worker") == {"other": "three"}


def test_at_most_256_tokens_wait_per_session(delivery):
    other = delivery.prepare("other", {"kept": "1"})
    first = delivery.prepare("s", {"0": "0"})
    second = delivery.prepare("s", {"1": "1"})
    for index in range(2, 257):
        delivery.prepare("s", {str(index): "x"})
    assert delivery.acknowledge("s", first) is False
    assert delivery.acknowledge("s", second) is True
    assert delivery.acknowledge("other", other) is True


def test_nothing_to_remember_gives_no_token(delivery):
    assert delivery.prepare("s", {}) is None


@pytest.mark.parametrize("token", ["", "short", "Z" * 32, "é" * 32, None])
def test_malformed_tokens(delivery, token):
    with pytest.raises(KernelError) as caught:
        delivery.acknowledge("s", token)
    assert caught.value.code == "invalid_delivery"
