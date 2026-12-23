For an active work record, call `update-work` when a decision, a completed step or a blocker changes what someone needs to know to continue. Supply `work` (the selected record), `done` (what changed) and `next` (where to resume).

Use the confirmed result and revision for subsequent work. Do not reread the file to confirm a successful save. If the revision is stale, reconcile the selected record before submitting a new change.
