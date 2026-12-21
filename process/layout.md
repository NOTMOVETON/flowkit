# How flowkit-dev is organized

The [README](../README.md) links to the product concepts, contracts and architecture. FlowKit manages the material map, work tree, roadmaps and archived revisions. Use public commands, not the underlying files. For ordinary source files use the path; for a published revision use its exact reference.

The [instance manifest](../instance.yaml) defines roles, placement directories, allowed type versions and templates. The talk roadmap tracks discussion and ship tracks delivery. Work materials include tasks, plans, implementation results and reviews. Earlier releases use the names candidate and assessment. Historical records remain available for comparison.

Role constraints apply to both new notes and revisions. Keep the original type version when revising a material with `id` and `based_on`. Restore requires every current revision to remain eligible for its role. For example, concepts in this project accept `core.note@0.3.0` and `code-process.concept@0.3.0` as well as earlier types supplied by the declared dependencies.

```bash
flowkit work overview flowkit-dev
flowkit roadmap next flowkit-dev talk
flowkit roadmap next flowkit-dev ship
```
