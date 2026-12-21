# How does … work, and who is responsible for what?

Start with the system boundary and the problem this division of responsibilities solves. Identify the input, the observable output, and the external participants. Leave out modules that do not affect the answer.

## How a single action flows through the system

Trace one request from the initiator to the result. For each significant handoff, say what data is passed, who validates it, and who holds the final state. Identify the source of truth separately from any derived views.

## Where partial failure can occur

What happens if the next step fails after a successful write? Who notices the discrepancy, what can be retried, and how can duplicate effects be avoided? Link to the contract that governs this boundary. Do not present a proposed design as already implemented.
