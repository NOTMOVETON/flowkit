"""Catalog runs use the selected skill's optional input and output lists."""
import pytest

from flowkit.engine import Engine
from flowkit.yamlio import dump


@pytest.mark.parametrize("inputs, outputs", [(None, None), (["question"], []), ([], ["answer"]), (["question"], ["answer"])])
def test_optional_skill_input_and_output(tmp_path, inputs, outputs):
    source = tmp_path / "package"
    source.mkdir()
    contract = {"required": True, "meaning": "meaning.md", "format": "format.md"}
    child = {"instructions": "worker.md"}
    for key, fields in (("inputs", inputs), ("outputs", outputs)):
        if fields is not None:
            child[key] = fields
            for field in fields:
                child[field] = contract
    (source / "extension.yaml").write_text(dump({
        "format_version": 1, "id": "example", "version": "1.0.0", "process": "process.yaml",
    }))
    (source / "process.yaml").write_text(dump({
        "skills": ["parent", "child"],
        "parent": {"instructions": "worker.md", "skills": ["delegate"], "delegate": {"use": "child"}},
        "child": child,
    }))
    for file in ("worker.md", "meaning.md", "format.md"):
        (source / file).write_text("Instructions.")
    engine = Engine(tmp_path / "workspace", create=True)
    try:
        package = engine.call("extension.install", {"path": str(source)})["package"]
        parent = engine.call("run.start", {"extension": package, "skill": "parent"})
        payload = {"input": {"question": "What happened?"}} if inputs else {}
        direct = engine.call("run.start", {"extension": package, "skill": "child", **payload})
        delegated = engine.call("run.call", {"run": parent["id"], "revision": 1, "connection": "delegate", **payload})
        for run in (direct, delegated["child"]):
            context = engine.call("run.context", {"run": run["id"]})
            assert set(context["contract"]["inputs"]) == set(inputs or [])
            assert set(context["contract"]["outputs"]) == set(outputs or [])
            result = {"result": {"answer": "The check completed."}} if outputs else {}
            finished = engine.call("run.finish", {"run": run["id"], "revision": 1, **result})
            assert finished["status"] == "completed"
    finally:
        engine.close()
