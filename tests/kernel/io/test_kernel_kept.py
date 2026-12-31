from threading import Barrier, Event, Thread
import weakref

from flowkit.kernel.io.kept import Kept


class Model:
    """Something costly."""


class Clock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


def test_a_thing_is_made_once_and_shared():
    kept, made = Kept(), []

    def make():
        made.append(Model())
        return made[-1]
    assert kept.get("a", make) is kept.get("a", make) and len(made) == 1
    assert kept.get("b", make) is not kept.get("a", make) and len(made) == 2


def test_threads_wait_for_the_one_that_makes_it():
    kept, made, got, together = Kept(), [], [], Barrier(4)

    def ask():
        together.wait()
        got.append(kept.get("a", lambda: made.append(1) or Model()))
    threads = [Thread(target=ask) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(made) == 1 and len({id(item) for item in got}) == 1


def test_a_failure_is_not_kept():
    kept = Kept()

    def fail():
        raise ValueError
    try:
        kept.get("a", fail)
    except ValueError:
        pass
    assert isinstance(kept.get("a", Model), Model)


def test_what_nobody_asked_for_is_let_go():
    clock = Clock()
    kept = Kept(600, clock=clock)
    first, second = weakref.ref(kept.get("a", Model)), weakref.ref(kept.get("b", Model))
    clock.now = 500
    kept.get("b", Model)
    clock.now = 700
    assert kept.release_idle() == 1 and first() is None and second() is not None
    held = kept.get("b", Model)
    clock.now = 2000
    assert kept.release_idle() == 0 and second() is held, "Whoever still uses it keeps it"


def test_it_happens_by_itself():
    gone = Event()
    kept = Kept(0.01)
    weakref.finalize(kept.get("a", Model), gone.set)
    assert gone.wait(10)


def test_without_a_limit_everything_stays():
    clock = Clock()
    kept = Kept(clock=clock)
    kept.get("a", Model)
    clock.now = 1e9
    assert kept.release_idle() == 1


def test_making_one_thing_does_not_hold_up_the_others():
    kept = Kept()
    assert isinstance(kept.get("slow", lambda: kept.get("quick", Model)), Model)
