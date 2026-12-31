"""The published reading cases, driven through the commands."""

from pathlib import Path

import pytest
import yaml
from kernel_contexts import ordered

CASES = yaml.safe_load((Path(__file__).parent / "context_cases.yaml").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_reading_cases(lab, case):
    for step in case["steps"]:
        if "change" in step:
            lab.write(step["change"]["file"], step["change"]["text"])
        options = {key: step[key] for key in ("session", "inputs", "full", "limit_bytes") if key in step}
        if "error" in step:
            lab.fails("open", step["error"], address=step["address"], **options)
            continue
        text = lab.text(step["address"], ack=True, command=step.get("command", "open"), **options)
        for fragment in step.get("contains", []):
            assert fragment in text, text
        for fragment in step.get("absent", []):
            assert fragment not in text, text
        ordered(text, *step.get("ordered", []))
