"""Run the actual public command examples in disposable projects."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "process/knowledge/packages/engine"


def blocks(note, language):
    return re.findall(r"^```" + language + r"\n(.*?)^```", note.read_text(), re.M | re.S)


def run(directory, script):
    environment = {
        **os.environ,
        "HOME": str(directory),
        "TMPDIR": str(directory),
        "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
    }
    result = subprocess.run(["bash", "-euo", "pipefail", "-c", script], cwd=directory,
                            env=environment, text=True, capture_output=True, timeout=60)
    assert result.returncode == 0, (result.stderr, result.stdout[-800:])
    return result.stdout


def test_using_flowkit_publishes_and_reads_the_guide_note(tmp_path):
    text = run(tmp_path, "\n".join(blocks(DOCS / "using.md", "bash")))
    assert "Working with FlowKit" in text
    assert "9834adc9-9af0-46c1-8c28-a877a8520f09@1" in text
    assert "Trial A measured 60 rpm at 12 V." in text


def test_workspace_walkthrough_uses_a_temporary_installation(tmp_path):
    shutil.copytree(ROOT / "examples/engine/workspace", tmp_path / "examples/engine/workspace")
    text = run(tmp_path, "\n".join(blocks(DOCS / "context.md", "bash")))
    assert "## use.research" in text and "Reconcile conflicting records" in text
    assert not (tmp_path / "examples/engine/workspace/.flowkit").exists()


def test_executable_example_and_retry_match_the_receipts(tmp_path):
    shutil.copytree(ROOT / "examples/engine", tmp_path / "examples/engine")
    text = run(tmp_path, "\n".join(blocks(ROOT / "examples/engine/README.md", "bash")))
    assert "status: saved" in text and "status: replayed" in text
    assert "trusted: false" in text and "original_call:" in text


def test_authoring_example_works_verbatim(tmp_path):
    guide = DOCS / "authoring.md"
    start, finish = blocks(guide, "bash")
    manifest, project = blocks(guide, "yaml")
    folder = tmp_path / "reading-notes"
    (folder / "instructions").mkdir(parents=True)
    method = re.search(r"^> (.+)$", guide.read_text(), re.M).group(1)
    (folder / "instructions/check.md").write_text(method)
    (folder / "extension.yaml").write_text(manifest)
    script = start + "\ncat > \"$demo/flowkit.yaml\" <<'PROJECT'\n" + project + "PROJECT\n" + finish
    text = run(tmp_path, script)
    assert text.count(method) == 2
    assert text.count("Include a short quotation from the passage") == 1
