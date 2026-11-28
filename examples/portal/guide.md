# Portal request creation and timeout recovery

The Portal example provides a populated project snapshot using `slate@0.5.1`. Start with the [instance](instance.yaml), [file map](map.yaml), and [work state](state.yaml). The snapshot records agreements and where work has paused. CLI run progress is stored separately from the project files.

Current materials are grouped by topic and purpose.

```text
Discussions/
├── Request creation/
├── Invitations/
└── Cancellation/
Research/Request creation/
Implementation/Request creation/
roadmaps/
state/
```

In the [discussion roadmap](roadmaps/discussions.yaml), request creation has been agreed and safe retries are under discussion. [Invitation-based registration](Discussions/Invitations/Invitation%20registration.md) comes next, followed by cancellation. The retry discussion has a pinned assignment and ordered steps for scenarios, concepts, architecture, and contracts. The order guides reading. A step uses its own `skill` when specified and the discussion entry otherwise.

The `discussion-07` work item resumes at step `architecture`, stage `review-architecture`, and entry `slate-discuss`. It is waiting for `research-07`. The [scenarios](Discussions/Request%20creation/Timeout%20recovery%20scenarios.md) and [concepts](Discussions/Request%20creation/Command%20and%20request%20concepts.md) have been agreed. The [architecture](Discussions/Request%20creation/Retry%20architecture%20review.md) remains a proposal and the contract is pending.

The [research-07 child work](state/research-07.yaml) runs in the [research-code](../research-code/README.md) instance at entry `research` and its own stage, `synthesize`. Its [question](Research/Request%20creation/Question%20about%20retry%20guarantees.md) limits sources to two illustrative observations, [a write before timeout](Research/Request%20creation/Record%20created%20before%20timeout.md) and [a retry with a new identifier](Research/Request%20creation/Retry%20with%20a%20new%20identifier.md). Their scope is limited to the example. The result should include a conclusion, limitations, and questions for the API owner. The scope excludes production and external research. The parent and worker each retain their own stage.

The [implementation roadmap](roadmaps/implementation.yaml) contains a completed [confirmation slice](slices/Creation%20confirmation.yaml) and a planned [recovery slice](slices/Recovering%20the%20outcome.yaml). A separate active work item, `timeout-copy`, sits outside the roadmap. Its [assignment](Implementation/Request%20creation/Message%20for%20an%20uncertain%20outcome.md) and [draft](Implementation/Request%20creation/Draft%20timeout%20message.md) cover only the wording of the existing screen.

The [walkthrough](../README.md#read-the-plan) shows commands for reading the plan and saving a new stage.
