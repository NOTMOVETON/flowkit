"""Return the item that is being read, or start the next waiting one."""

import json
import sys

PRIORITIES = ("high", "normal", "low")


def choose(queue):
    """Return the name of the item to read now; None when nothing is left."""
    current = next((name for name, item in queue.items() if item["status"] == "reading"), None)
    if current is not None:
        return current
    waiting = [name for name, item in queue.items() if item["status"] == "waiting"]
    # min keeps the order of the queue among items with the same priority.
    return min(waiting, key=lambda name: PRIORITIES.index(queue[name].get("priority", "normal")), default=None)


def main():
    """Answer one request."""
    queue = json.load(sys.stdin)["state"].get("queue", {})
    name = choose(queue)
    if name is None:
        return {"result": {"found": False}}
    started = queue[name]["status"] == "waiting"
    queue[name]["status"] = "reading"
    answer = {"result": {"found": True, "name": name, "item": queue[name]}}
    return {**answer, "state": {"queue": queue}} if started else answer


json.dump(main(), sys.stdout)
