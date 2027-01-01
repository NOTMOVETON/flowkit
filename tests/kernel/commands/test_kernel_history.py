"""Keep arbitrary command arguments out of local history and its copies."""

import json

from flowkit.kernel import api
from flowkit.kernel.feedback import history


def test_numeric_secret_is_hidden_in_sqlite_and_in_the_remark(project, user):
    """A number equal to a test search key is hidden before the command is recorded."""
    secret = "123456"
    project.ok("config", key="search.http.key", value=secret)
    project.ok("open", budget=int(secret), budget_unit="bytes", full=True)
    database = api.Kernel(project.root, user).database
    with database.transaction(history._TABLES, write=False) as db:
        row = db.execute("SELECT details FROM command_history WHERE session=? ORDER BY seq DESC LIMIT 1",
                         ("s1",)).fetchone()
    recorded = json.loads(row["details"])
    assert recorded["command"] == "open"
    assert recorded["args"] == {"full": True, "budget": "[hidden]", "budget_unit": "bytes"}

    result = project.ok("feedback.add", target="flowkit", words=f"Try {secret} once.",
                        expected="Result text", actual="No result")
    saved = json.loads((user.data / "feedback" / "flowkit" / f"{result['id']}.json").read_text(encoding="utf-8"))
    assert saved["words"] == "Try [secret] once."
    assert saved["commands"][-1]["args"] == recorded["args"]


def test_summary_hides_integer_and_floating_point_values():
    """Numbers stay hidden even when a command declares them as choices."""
    args = {"limit": 35, "timeout": 1.25, "level": 2, "full": False, "budget_unit": "characters"}
    properties = {
        "limit": {"type": "integer"},
        "timeout": {"type": "number"},
        "level": {"type": "integer", "enum": [1, 2]},
        "full": {"type": "boolean"},
        "budget_unit": {"type": "string", "enum": ["characters", "bytes"]},
    }
    assert history._summary(args, properties) == {
        "limit": "[hidden]", "timeout": "[hidden]", "level": "[hidden]", "full": False, "budget_unit": "characters",
    }
