"""An extension with every kind of state part, and a project driven by several sessions."""

from __future__ import annotations

from datetime import date

from flowkit.kernel import api

TODAY = date.today().isoformat()
STATE = {
    "works": {"include": "core.works", "fields": {"estimate": "Hours of work"}},
    "queue": {"kind": "records", "file": "queue.yaml", "fields": "contracts/queue.yaml"},
    "plan": {"kind": "document", "schema": "contracts/plan.yaml"},
}
CONTRACTS = {
    "contracts/queue.yaml": (
        "required: [due]\nproperties:\n  due: Next repetition\n  level: {type: integer}\n"
        "  tags: {type: array, items: {type: string}}\n"),
    "contracts/plan.yaml": (
        "type: object\nadditionalProperties: false\nproperties:\n  goal: {type: string}\n"
        "  limits: {type: object, properties: {hours: {type: integer}}}\n  steps: {type: array}\n"),
}


class Lab:
    """Instances ``a`` and ``b`` driven through ``dispatch`` by several sessions."""

    def __init__(self, workspace) -> None:
        self.workspace = workspace
        self.root = workspace.root

    def call(self, command: str, *, session: str | None = "s1", **args) -> dict:
        return api.dispatch(command, args, session=session, human=True, root=self.root)

    def ok(self, command: str, **args) -> dict:
        result = self.call(command, **args)
        assert result["ok"], result
        return result

    def fails(self, command: str, code: str, **args) -> dict:
        result = self.call(command, **args)
        assert not result["ok"], result
        assert result["error"]["code"] == code, result
        return result["error"]["details"]

    def set(self, target: str, *changes: str, instance: str = "a", **args) -> dict:
        return self.ok("set", instance=instance, target=target, changes=list(changes), **args)

    def refuses(self, code: str, target: str, *changes: str, instance: str = "a", **args) -> dict:
        return self.fails("set", code, instance=instance, target=target, changes=list(changes), **args)

    def works(self, instance: str = "a") -> dict:
        return self.workspace.yaml(f"{instance}/state/works.yaml")["works"]

    def archive(self, instance: str = "a") -> dict:
        return self.workspace.yaml(f"{instance}/archive/works.yaml")["works"]

    def note(self, path: str, text: str = "", instance: str = "a", **fields) -> dict:
        self.workspace.write(f"{instance}/{path}", text or f"Text of {path}\n")
        return self.ok("register", instance=instance, paths=[path], **fields)["notes"][0]

    def text(self, address: str | None = None, **args) -> str:
        result = self.ok("open", **({"address": address} if address else {}), **args)
        if "token" in result:
            self.ok("ack", session=args.get("session", "s1"), token=result["token"])
        return result["text"]
