"""Which process gets a secret, and that its text goes nowhere else."""

import base64
import json
import os
from pathlib import Path

from kernel_secrets import FILES, MANIFEST, NEEDS, OPERATIONS, VALUE

from flowkit.kernel.secrets.masking import MASK


def error(answer):
    assert not answer["ok"], answer
    return answer["error"]


def test_only_the_process_of_the_operation_gets_it(ready, use):
    seen = use()
    # The interpreter may add variables of its own for the locale.
    assert {name for name in seen["names"] if name.startswith("FLOWKIT")} == {"FLOWKIT_SECRET_API_KEY"}
    assert "HOME" not in seen["names"] and "PATH" not in seen["names"]
    assert base64.b64decode(seen["check"]).decode() == VALUE and "secret" not in seen["request"]
    assert "FLOWKIT_SECRET_API_KEY" not in os.environ
    assert not any(name.startswith("FLOWKIT") for name in use(operation="plain")["names"])
    assert error(use(address="b"))["code"] == "secret_not_granted"


def test_a_required_need_stops_the_call_before_it_starts(lab, use, store, bind):
    missing = error(use())
    assert missing["code"] == "secret_missing"
    assert "flowkit set-secret api-key && flowkit allow-secret a api-key" in missing["message"]
    store()
    refused = error(use())
    assert refused["code"] == "secret_not_granted" and refused["details"]["command"] == "flowkit allow-secret a api-key"
    bind(api_key="my key")
    assert "flowkit set-secret 'my key'" in error(use())["message"]
    lab.write(".secrets/my key", "")
    lab.fails("allow-secret", "invalid_secret", instance="a", need="api-key")
    assert error(use())["code"] == "invalid_secret"


def test_all_missing_needs_are_named_at_once(lab, make_extension, use):
    needs = {name: {**node, "required": True} for name, node in NEEDS.items()}
    newer = make_extension("next", files=FILES, **{**MANIFEST, "secrets": needs}, version="1.1.0")
    lab.ok("install", source=str(newer))
    lab.ok("upgrade", extension="sample", to="1.1.0")
    found = error(use())
    assert [item["details"]["need"] for item in found["details"]["problems"]] == ["api-key", "login"]
    assert "allow-secret a login" in found["message"]


def test_a_file_is_given_by_its_path(ready, use, store, bind):
    store("vpn/login.json", '{"password": "fake-9"}\n')
    bind(login="vpn/login.json")
    assert use()["file"] is None, "an optional secret is absent until a person allows it"
    ready.ok("allow-secret", instance="a", need="login")
    assert use()["file"] == str(ready.root / ".secrets/vpn/login.json")
    assert use("file")["out"].strip() == MASK


def test_a_call_without_an_instance_has_no_secrets(ready, use):
    found = error(use(address="ext:sample"))
    assert found["code"] == "secret_not_granted" and "Connect one of sample" in found["message"]
    assert use(address="ext:sample", operation="plain")["ok"]


def test_what_the_code_answers_is_masked(ready, use):
    echoed = use("echo")
    assert echoed["out"] == f"key={MASK};" and echoed["deep"] == [{MASK: MASK}]
    assert ready.yaml("a/state/log.yaml") == {"last": MASK}
    assert use("escaped")["out"] == f'"{MASK}"' + f"'{MASK}'"
    for do in ("stderr", "traceback", "unknown-part", "invalid"):
        found = json.dumps(error(use(do)), ensure_ascii=False)
        assert "Zq7" not in found, do
    assert MASK in error(use("stderr"))["details"]["stderr"]


def test_diagnostics_are_masked_before_they_are_cut(ready, use):
    found = error(use("long"))["details"]["stderr"]
    assert "0123456789" not in found and found.endswith("b" * 4000)


def test_a_secret_cut_off_by_the_time_limit(ready, make_extension, use):
    operations = {**OPERATIONS, "use": {**OPERATIONS["use"], "timeout": 1}}
    ready.ok("install", source=str(make_extension("next", files=FILES, **{**MANIFEST, "operations": operations},
                                                  version="1.1.0")))
    ready.ok("upgrade", extension="sample", to="1.1.0")
    found = error(use("hang"))
    assert found["details"]["stderr"] == f"trying {MASK}"


def test_a_text_of_the_state_that_was_there_stays(ready, use):
    ready.write("a/state/log.yaml", json.dumps({"last": VALUE}))
    assert use("keep")["ok"] and ready.yaml("a/state/log.yaml") == {"last": VALUE}


def test_a_repeated_request_needs_no_secret(ready, use):
    first = use("echo", request_id="same")
    ready.ok("revoke-secret", instance="a", need="api-key")
    again = use("echo", request_id="same")
    assert again["out"] == first["out"] and use("echo")["error"]["code"] == "secret_not_granted"


def test_a_change_rule_gets_the_secret(lab, use, store):
    lab.write("a/n.md", "one\n")
    refused = lab.ok("register", instance="a", paths=["n.md"], type="tracked")
    assert "allow-secret a api-key" in json.dumps(refused)
    store()
    lab.ok("allow-secret", instance="a", need="api-key")
    lab.write("a/n.md", "two\n")
    done = lab.ok("register", instance="a", paths=["n.md"])
    assert '"has": true' in json.dumps(done) and "Zq7" not in json.dumps(done, ensure_ascii=False)


def test_the_value_is_written_nowhere(ready, use, store, flowkit_home):
    """After everything that touches it the value is in its own files alone."""
    plain = "fakevalue4711"
    store("api-key", plain)
    store("other-name", plain, user=True)
    answers = [use(do) for do in ("look", "echo", "escaped", "stderr", "traceback", "invalid", "unknown-part")]
    ready.write("a/n.md", "one\n")
    answers += [ready.call("register", instance="a", paths=["n.md"], type="tracked")]
    for command, args in (("status", {}), ("secrets", {}), ("secrets", {"path": "api-key"}), ("problems", {}),
                          ("rules", {"instance": "a"}), ("open", {"address": "a"}), ("open", {"address": "a.do"}),
                          ("brief", {"address": "a.do"}), ("search", {"query": plain[:-1]}), ("index", {}),
                          ("check", {}), ("changed", {"path": "a/n.md"}), ("notices", {"instance": "a"}),
                          ("state", {"instance": "a"})):
        answers.append(ready.ok(command, **args))
    # The check of the handler above returns the value encoded, which nobody can recognize in general.
    assert plain not in json.dumps(answers)
    own = {ready.root / ".secrets/api-key", flowkit_home / "config/secrets/other-name"}
    holding = {path for folder in (ready.root, flowkit_home) for path in Path(folder).rglob("*")
               if path.is_file() and plain.encode() in path.read_bytes()}
    assert holding == own
