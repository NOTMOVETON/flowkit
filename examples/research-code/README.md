# Research with prototyping

The [research-code instance](instance.yaml) uses research@0.4.1 and a complete [local catalog](process.yaml). It loads synthesis instructions and contracts from the base package via `package:`. The local [research worker instructions](worker.md) add prototyping.

The `research` entry delegates to `prototype` from prototyping@0.1.1 to test a hypothesis, then uses its embedded `synthesize` skill to compare observations with the rest of the evidence. The researcher carries prototype findings through to synthesis and includes the conclusion in the report. If the check is infeasible, the researcher records it as unperformed. Set the report destination before publication.
