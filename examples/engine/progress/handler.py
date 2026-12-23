"""Propose the next snapshot. FlowKit commits it together with the receipt."""

import json
import sys


def main():
    request = json.load(sys.stdin)
    done = request["inputs"]["done"]
    next_state = {**request["state"], "done": done}
    json.dump({"state": next_state, "result": {"done": done}}, sys.stdout)


if __name__ == "__main__":
    main()
