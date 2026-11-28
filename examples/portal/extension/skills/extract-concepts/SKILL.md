---
name: extract-concepts
description: Extracts concepts, terminology, and invariants from discussion materials. Use it when terms are ambiguous, scenarios conflate entities, or a shared glossary is needed.
---

# Concept extraction

## Input

Provide the required `context` with the question and scope. Optionally provide `materials` with exact versions. If omitted, use the context content and state its limits.

## Procedure

Read the scenarios and identify entities, actions, states, and significant distinctions. For each concept, give a definition, example, scope, synonyms, and supporting evidence.

Distinguish established concepts from proposals, flag conflicting meanings, and list questions for agreement. Leave architectural decisions to the discussion. Return the material with exact references.

Follow the shared state and continuation rules supplied in the FlowKit context.

## Result

Return a Markdown glossary, invariants, and open questions. For example, an event and a delivery attempt use different identifiers, and the key lifetime remains undecided.
