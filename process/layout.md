# How flowkit-dev is organized

The [README](../README.md) links to the product concepts, contracts and architecture. FlowKit manages the material map, work tree, roadmaps and archived revisions. Use public commands, not the underlying files. For ordinary source files use the path; for a published revision use its exact reference.

The [instance manifest](../instance.yaml) defines roles, placement directories, allowed type versions and templates. The talk roadmap tracks discussion and ship tracks delivery. Work materials include tasks, plans, implementation results and reviews. Earlier releases use the names candidate and assessment. Historical records remain available for comparison.

Use `material open flowkit-dev PATH` and `material save flowkit-dev PATH` with the same session key. Edit only the Markdown body. FlowKit retains the ID and checks the base revision. For new concepts use `concepts` and `code-process.concept@0.7.4`. Retired contracts are for [archive recovery](history/README.md) only.

```bash
flowkit work overview flowkit-dev
flowkit roadmap next flowkit-dev talk
flowkit roadmap next flowkit-dev ship
```
