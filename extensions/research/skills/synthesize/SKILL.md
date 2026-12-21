---
name: synthesize
description: Compares observations and answers the question with explicit limits
---

1. Get the specified versions from the work inputs or with the exact reference in `flowkit read INSTANCE ID@VERSION`. For each claim, record what was checked, with which input, in which environment, and against which version. Mark an unavailable version as a gap instead of substituting a newer one.
2. Evaluate only comparable outcomes against the criterion. First account for differences in conditions, then decide whether the evidence still conflicts on the same claim. Do not choose evidence by counting sources or favoring the newest one: a stated requirement, model behavior, and a run in the target system each require different evidence. Show any unresolved disagreement with both references and describe an observation that could help resolve it. Label any possible cause as a hypothesis.
3. Answer against the criterion: what is supported, what is disproved, and what remains unknown? Prepare a report that follows the evidence rules. Give the coordinator the text and metadata, or save it to the agreed destination if assigned. Distinguish a draft from a published version when returning the result.

**Example and check.** The manual requires an exact case match (`document`), while the model returned `['book-1']` for both variants (`model`). These are not two answers about the application: the first describes the rule for the specified version, and the second describes the model on the given snapshot. The model meets the criterion; the application outcome is unknown. To answer for the application, run a separate authorized check with both inputs in the target version on the same snapshot. If the report uses both kinds of evidence, set `evidence_origin: mixed`, identify the origin of each claim, and link to the exact versions via `core.based_on@0.3.0`. The title must not imply a conclusion about the application.
