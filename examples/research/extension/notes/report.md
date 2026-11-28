# Research report

Prepare a Markdown report once you have answered the question within the agreed scope. Include the question, a brief conclusion, evidence for each material claim, limitations, and remaining unknowns. Treat illustrative observations as examples rather than confirmation of a live service's behavior. The type is independent of the calling project's ontology.

This draft frontmatter cites the two illustrative observations in the Portal example. Supply exact references to the material versions you actually used.

```yaml
---
type: research.report@0.4.1
attributes:
  evidence_origin: illustrative
relations:
- relation: cites
  target: 9bb592b6-ccdf-4337-b2be-bee281eb1f5e
  revision: 1
- relation: cites
  target: 09bbee7f-bed2-4eb0-8129-3eecc4fc2aaf
  revision: 1
---
```

The optional `evidence_origin` attribute records provenance. Use `illustrative` for examples or simulated evidence, `observed` for observations of the real subject, and `mixed` for both. Assess the reliability of conclusions separately. If available evidence makes the value unclear, omit the attribute and explain the gap in the report.

Each `cites` edge points from the report to the exact material version that supports a claim. Explain beside the claim what the cited version supports. Targets may include material from the calling project or another connected package as well as Research. Backlinks are computed.

Publish the draft using `material.place` or `flowkit place` in the supplied destination. FlowKit assigns the report's UUID and version, derives the title from the destination filename, and updates the project map and archive. For a revision, place the draft at the existing destination with the same `id` and the current version in `based_on`. FlowKit preserves the previous version. Omit top-level `version` and `revision` from both new and updated drafts. The `revision` within each `cites` edge still pins its target.

Return the exact `{id, version}` from the placement receipt and include it in the run's result materials. The frontmatter example above does not publish a report for research-07.
