"""The parallel test runner covers each test once and reports every worker's result."""

from collections import Counter
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check.py"


@pytest.mark.parametrize("count", [1, 4, 20])
def test_the_partition_covers_every_test_and_keeps_each_module_together(count: int) -> None:
    """Keep the model apart and let distinct document examples run in different groups."""
    runner = runpy.run_path(str(SCRIPT))
    module = "tests/kernel/test_sample.py"
    ordinary = [f"{module}::test_{name}" for name in ("one", "two")]
    examples = [f"{runner['EXAMPLES']}{name}.md]" for name in ("one", "two", "three")]
    model = f"{runner['MODEL']}::test_quality"
    collect = dict.fromkeys([*ordinary, *examples, model], 1)

    groups = runner["_partition"](collect, count, with_models=True)
    assert Counter(node for group in groups for node in group.targets) == Counter(collect.keys())
    assert groups[0].model and groups[0].targets == [model]
    assert any(set(ordinary) <= set(group.targets) for group in groups)
    assert sum(bool(set(examples) & set(group.targets)) for group in groups) == min(count, len(examples))


def test_the_runner_reports_failures_skips_and_isolated_processes(tmp_path: Path) -> None:
    """Run independent pytest processes against a tiny suite with every basic outcome."""
    script = tmp_path / "scripts" / SCRIPT.name
    script.parent.mkdir()
    shutil.copyfile(SCRIPT, script)
    (tmp_path / "pytest.ini").touch()
    tests = tmp_path / "tests"
    model = tests / "kernel" / "search" / "test_kernel_search_quality.py"
    model.parent.mkdir(parents=True)
    model.write_text("import os\n"
                     "from pathlib import Path\n"
                     "def test_quality(request, tmp_path):\n"
                     "    assert os.environ['FLOWKIT_TEST_MODELS'] == 'test-models'\n"
                     "    assert tmp_path.is_relative_to(Path(os.environ['HOME']).parent / 'pytest')\n"
                     "    assert request.config.cache._cachedir == Path(os.environ['HOME']).parent / 'cache'\n"
                     "    Path('model-home').write_text(os.environ['FLOWKIT_HOME'])\n", encoding="utf-8")
    (tests / "test_other.py").write_text("import os, pytest\n"
                                        "from pathlib import Path\n"
                                        "def test_pass(request):\n"
                                        "    assert 'FLOWKIT_TEST_MODELS' not in os.environ\n"
                                        "    assert request.config.cache._cachedir == Path(os.environ['HOME']).parent / 'cache'\n"
                                        "    Path('other-home').write_text(os.environ['FLOWKIT_HOME'])\n"
                                        "def test_fail():\n"
                                        "    assert False, 'sample failure'\n"
                                        "def test_skip():\n"
                                        "    pytest.skip('sample skip')\n", encoding="utf-8")

    result = subprocess.run([sys.executable, str(script), "--jobs", "2", "tests"], cwd=tmp_path,
                            env={**os.environ, "FLOWKIT_TEST_MODELS": "test-models"},
                            capture_output=True, text=True, timeout=30, check=False)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "sample failure" in result.stdout and "sample skip" in result.stdout
    assert "Total: 2 passed, 1 skipped, 1 failed in " in result.stdout
    homes = [(tmp_path / f"{name}-home").read_text() for name in ("model", "other")]
    assert len(set(homes)) == 2
    assert all(not Path(home).parent.exists() for home in homes)


@pytest.mark.parametrize("options, mode", [([], "1" if sys.platform.startswith("linux") else "0"), (["--cold"], "0")])
def test_the_runner_selects_the_document_interpreter(tmp_path: Path, options: list[str], mode: str) -> None:
    """Let an explicit cold run override any inherited fast setting."""
    script = tmp_path / "scripts" / SCRIPT.name
    script.parent.mkdir()
    shutil.copyfile(SCRIPT, script)
    (tmp_path / "pytest.ini").touch()
    target = tmp_path / "test_mode.py"
    target.write_text(f"import os\ndef test_mode():\n    assert os.environ['FLOWKIT_FAST_DOCS'] == '{mode}'\n")
    result = subprocess.run([sys.executable, str(script), *options, target.name], cwd=tmp_path,
                            env={**os.environ, "FLOWKIT_FAST_DOCS": "1"}, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr


def test_long_suites_share_a_queue_without_splitting_modules() -> None:
    """A free slot can pick up another group without running another group's tests."""
    runner = runpy.run_path(str(SCRIPT))
    tests = {f"tests/test_{module}.py::test_{number}": 1 for module in range(60) for number in range(3)}
    jobs = runner["_partition"](tests, jobs=4, with_models=False)
    assert len(jobs) > 4
    assert Counter(node for job in jobs for node in job.targets) == Counter(tests.keys())
    assert len({node.split("::")[0] for job in jobs for node in job.targets}) == 60
    assert sum(len({node.split("::")[0] for node in job.targets}) for job in jobs) == 60
    assert len(runner["_partition"](tests, jobs=1, with_models=False)) == 1
