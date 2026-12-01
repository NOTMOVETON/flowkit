# FlowKit development

FlowKit gives agents instructions, assignments, contracts, project context, state, and available operations through a local CLI. A person supplies an instance and the agent discovers its project and work through FlowKit. Ordinary responses are readable, and detailed diagnostic records are available on explicit request.

This instance is `flowkit-dev`. Its workspace is the FlowKit repository containing `instance.yaml`. The current Python entry points are `flowkit/cli.py` and `flowkit/engine.py`. The adjacent `../flowkit-code/` repository is the source of the code-process extension. See `AGENTS.md` for collaboration, verification, and delivery instructions.

Read README and `process/map.yaml` for published knowledge and technical references. Find active work and its evidence in the process work records, with state and roadmaps under `process/`. Publish updated knowledge through the instance and pin the exact versions used for verification.

Use `.venv/bin/python -m flowkit` from the repository. From another directory, pass `--workspace PATH` before the command. Check the command entry point with `.venv/bin/python -m flowkit --help` and run the test suite with `.venv/bin/python -m pytest -q`.
