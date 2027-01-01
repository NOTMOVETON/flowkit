#!/usr/bin/env python3
"""Run the repository's pytest suite in independent processes."""

from __future__ import annotations

import argparse
from collections import Counter, deque
from contextlib import suppress
from dataclasses import dataclass
import json
import os
import re
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from _pytest.main import Session
    from _pytest.python import Function
    from _pytest.terminal import TerminalReporter

SCRIPT = Path(__file__).resolve()
REPOSITORY = SCRIPT.parents[1]
TESTS = ["tests/kernel", "tests/adapters", "tests/extensions", "tests/docs"]
EXAMPLES = "tests/docs/test_docs_examples.py::test_examples_give_what_is_shown["
MODEL = "tests/kernel/search/test_kernel_search_quality.py"
STATUSES = ("passed", "skipped", "failed", "error", "xfailed", "xpassed")


@dataclass(frozen=True)
class _Job:
    name: str
    targets: list[str]
    collect: bool = False
    model: bool = False


def _partition(tests: dict[str, int], jobs: int, with_models: bool) -> list[_Job]:
    groups: dict[str, list[str]] = {}
    model = []
    for node in tests:
        module = node.split("::", 1)[0]
        if with_models and module == MODEL:
            model.append(node)
        else:
            group = node if node.startswith(EXAMPLES) else module
            groups.setdefault(group, []).append(node)
    # Long modules make a single static assignment per process uneven. Use a short queue
    # for the full suite, but avoid extra Python startups for small selections.
    batch_count = jobs * 3 if jobs > 1 and len(groups) >= 12 * jobs else jobs
    shards: list[list[str]] = [[] for _ in range(min(batch_count, len(groups)))]
    costs = [0] * len(shards)
    weighted = [(sum(tests[node] for node in group), group) for group in groups.values()]
    for cost, group in sorted(weighted, key=lambda pair: pair[0], reverse=True):
        shard = min(range(len(shards)), key=lambda index: (costs[index], len(shards[index])))
        shards[shard].extend(group)
        costs[shard] += cost
    order = {node: index for index, node in enumerate(tests)}
    batches = [_Job(f"group-{index}", sorted(shard, key=order.__getitem__))
               for index, shard in enumerate(shards, 1)]
    return ([_Job("model", model, model=True)] if model else []) + batches


def _cost(item: Function) -> int:
    if item.nodeid.startswith(EXAMPLES):
        # Each runnable block starts a shell and may run several CLI commands.
        document = item.callspec.params["document"]
        commands = sum(len(re.findall(r"(?:^|\s)flowkit\s", block.text)) or 1
                       for block in item.module.blocks(document) if block.kind == "run")
        return 2 * commands
    return int(not item.nodeid.startswith("tests/docs/"))


class _Report:
    def __init__(self, targets: list[str], collect: bool) -> None:
        self.targets = targets
        self.collect = collect
        self.counts: dict[str, int] = {}
        self.tests: dict[str, int] = {}

    def pytest_collection_finish(self, session: Session) -> None:
        """Record each discovered test and check each worker's selection."""
        import pytest

        found = Counter(item.nodeid for item in session.items)
        if self.collect:
            duplicates = [node for node, count in found.items() if count > 1]
            if duplicates:
                raise pytest.UsageError(f"Collected duplicate tests: {duplicates}")
            self.tests = {item.nodeid: _cost(item) for item in session.items}
        else:
            expected = Counter(self.targets)
            if found != expected and not session.testsfailed:
                raise pytest.UsageError(f"Test selection changed. Missing: {list(expected - found)}. "
                                        f"Extra: {list(found - expected)}.")

    def pytest_terminal_summary(self, terminalreporter: TerminalReporter) -> None:
        """Use the same outcomes that appear in pytest's terminal summary."""
        self.counts = {status: len(terminalreporter.stats.get(status, [])) for status in STATUSES}


def _worker(folder: Path) -> int:
    import pytest

    request = json.loads((folder / "request.json").read_text(encoding="utf-8"))
    report = _Report(**request)
    options = ["--color=no", "--basetemp", str(folder / "pytest"), "-o", f"cache_dir={folder / 'cache'}"]
    options += ["--collect-only", "-qq"] if report.collect else ["-q", "-ra", "--tb=long"]
    code = pytest.main([*options, "--", *report.targets], plugins=[report])
    (folder / "report.json").write_text(json.dumps(report.tests if report.collect else report.counts), encoding="utf-8")
    return int(code)


def _start(job: _Job, folder: Path) -> subprocess.Popen[bytes]:
    folder.mkdir()
    home = folder / "home"
    home.mkdir()
    env = {**os.environ, "HOME": str(home), "FLOWKIT_HOME": str(folder / "flowkit-home"),
           "PYTHONPATH": str(REPOSITORY), "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
    for name in ("XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
                 "PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(name, None)
    if not job.model:
        env.pop("FLOWKIT_TEST_MODELS", None)
    request = {"targets": job.targets, "collect": job.collect}
    (folder / "request.json").write_text(json.dumps(request), encoding="utf-8")
    print(f"Starting {job.name}" + ("" if job.collect else f" ({len(job.targets)} tests)"), flush=True)
    with (folder / "output.txt").open("wb") as output:
        return subprocess.Popen([sys.executable, str(SCRIPT), "--worker", str(folder)], cwd=REPOSITORY, env=env,
                                stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                                start_new_session=True)


def _stop(processes: list[subprocess.Popen[bytes]]) -> None:
    for process in processes:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGINT)
    deadline = time.monotonic() + 2
    for process in processes:
        with suppress(subprocess.TimeoutExpired):
            process.wait(timeout=max(0, deadline - time.monotonic()))
    for process in processes:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()


class _Runner:
    interrupted = False

    def interrupt(self, signum: int, frame: object) -> None:
        """Set a flag so that a signal during Popen still lets us record the process."""
        self.interrupted = True

    def run(self, folder: Path, jobs: list[_Job], limit: int) -> list[tuple[int, dict[str, int]]]:
        """Run the queue and return the exit code and report for each finished process."""
        pending = deque(jobs)
        active: dict[subprocess.Popen[bytes], _Job] = {}
        results = []
        try:
            while pending or active:
                if self.interrupted:
                    raise KeyboardInterrupt
                while pending and len(active) < limit and not self.interrupted:
                    job = pending.popleft()
                    active[_start(job, folder / job.name)] = job
                for process, job in list(active.items()):
                    code = process.poll()
                    if code is None:
                        continue
                    del active[process]
                    path = folder / job.name
                    if code or not job.collect:
                        print(f"\n--- {job.name} (exit {code}) ---", flush=True)
                        print((path / "output.txt").read_text(encoding="utf-8", errors="replace"), end="", flush=True)
                    report = path / "report.json"
                    counts = json.loads(report.read_text(encoding="utf-8")) if report.exists() else {}
                    results.append((code if code >= 0 else 128 - code, counts))
                if active:
                    time.sleep(0.1)
            if self.interrupted:
                raise KeyboardInterrupt
            return results
        finally:
            _stop(list(active))


def main(argv: list[str] | None = None) -> int:
    """Collect, partition and run the test suite or the selected pytest targets."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=4, help="maximum number of pytest processes (default: 4)")
    parser.add_argument("--cold", action="store_true", help="start a fresh Python interpreter for each CLI example")
    parser.add_argument("--collect-only", action="store_true", help="show the partition without running tests")
    parser.add_argument("targets", nargs="*", help="pytest paths or test IDs relative to the repository")
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")

    # Ordinary pytest keeps the cold path. Only this process and its workers use the fast default.
    fast_docs = sys.platform.startswith("linux") and not args.cold
    os.environ["FLOWKIT_FAST_DOCS"] = "1" if fast_docs else "0"
    runner = _Runner()
    previous = signal.signal(signal.SIGINT, runner.interrupt)
    started = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix="flowkit-check-") as temporary:
            folder = Path(temporary)
            [(code, tests)] = runner.run(folder, [_Job("collection", args.targets or TESTS, collect=True)], 1)
            if code:
                return code
            jobs = _partition(tests, args.jobs, "FLOWKIT_TEST_MODELS" in os.environ)
            planned = Counter(node for job in jobs for node in job.targets)
            if planned != Counter(tests.keys()):
                print("The partition does not match pytest's collection.", file=sys.stderr)
                return 3
            print(f"Collected {len(tests)} tests, each assigned once.", flush=True)
            if args.collect_only:
                for job in jobs:
                    examples = sum(node.startswith(EXAMPLES) for node in job.targets)
                    print(f"{job.name}: {len(job.targets)} tests ({examples} document examples)")
                return 0
            if any(node.startswith(EXAMPLES) for node in tests):
                print("Documentation CLI: " + ("preloaded" if fast_docs else "cold"), flush=True)
            results = runner.run(folder, jobs, args.jobs)
            totals: Counter[str] = Counter()
            for _, counts in results:
                totals.update(counts)
            print("\nTotal: " + ", ".join(f"{totals[status]} {status}" for status in STATUSES if totals[status]
                                         or status in ("passed", "skipped"))
                  + f" in {time.monotonic() - started:.1f}s", flush=True)
            return max(code for code, _ in results)
    except KeyboardInterrupt:
        print("\nCheck interrupted.", file=sys.stderr)
        return 130
    finally:
        signal.signal(signal.SIGINT, previous)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        raise SystemExit(_worker(Path(sys.argv[2])))
    raise SystemExit(main())
