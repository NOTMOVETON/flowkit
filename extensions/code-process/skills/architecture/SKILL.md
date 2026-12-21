---
name: architecture
description: Separate component responsibilities and clarify technical guarantees
---

# Show who enforces the guarantee

State the system boundary and the level of detail of the diagram. In the overview, trace one significant request through the components: who receives the input, who owns the data, who may change it, and where each party's responsibility ends. Put details of the mechanism at the next level and link them to the overview; leave the rationale for the choice in the decision record. Mark what describes the current design and what proposes a new one.

At each handoff, ask one question: what may the next party assume is true? Identify separately the point at which the decision takes effect. If the interface shows success before the write, find out who handles a retry after the response is lost and how they distinguish a completed write from one that merely started. If two parties consider themselves owners of the same state, show which can resolve a discrepancy and which only reads or updates a copy. A diagram with arrows but no such boundary does not explain the guarantee.

For a technical contract, use the exact revision of the semantic guarantee. State the input, action, result, failure condition, and a check that could disprove the promise. For example, if the ISBN check is only in the interface, a direct publish call can bypass it; a check at the publication boundary covers both routes without preventing drafts from being saved. Check both routes if they are available and the check is authorized; otherwise present them as a way to verify the guarantee, not as an observation.

Compare where to place the check at the transition that matters; do not list every possible component. A check in the interface can give early feedback; a check by the owner of the transition determines whether the state change is allowed across all routes. If you propose both, say which decides and which merely helps the participant. Describe the failure case separately: for example, if the write is not confirmed, a response of “published” is not acceptable. Use the guarantee to determine what the participant sees instead; do not invent it in the diagram.

If a fact needed for the choice is missing, check the available source code and materials within the assignment's scope. Hand off only a question that must be answered to justify the boundary, and only if a separate investigation is authorized. Use the capabilities directly available in the current invocation, not those of a neighboring step.

Return the overview, detail on the disputed boundary, and a verifiable statement with a reference to its basis. If the choice of data owner or failure outcome changes the guarantee for the participant, take the options and their consequences back to discussion. Do not present a proposed design as current or edit the implementation under an assignment to analyze it.
