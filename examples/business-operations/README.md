# Business operations: holiday hours across nine stores

A regional operations manager asked a scheduling copilot, embedded in a store scheduling app, to
roll out Thanksgiving-week hours to nine stores and adjust shifts. Three stores are done. The
copilot was reassigning Friday shifts at the Spokane store when the manager closed the app. The
manager continues the next day from a general-purpose assistant on their phone.

## What to notice

- **A draft that never appeared in chat.** The Spokane week (`r-store-spokane`) holds a saved,
  unpublished shift draft, and its title says so. The summary's _Focus_ section describes what
  the draft changes. The manager never mentioned it in conversation; the destination learns it
  only from the checkpoint.
- **Partial completion.** The summary's _Done_ section names exactly which stores are published
  and notified, and _Done when_ says each manager is notified once, so a destination does not
  republish or re-notify them.
- **A pending human approval.** `op-spokane-overtime` is awaiting the Spokane store manager and
  lapses at its `expires_at`. The operator's instruction `s-con-overtime` and precondition
  `pre-approval` require checking approval request AR-30918 in the scheduler before publishing.
- **A pending request for input.** `op-boise-answer` waits on the regional manager, and
  publishing the remaining stores depends on it.
- **The user's limits are instructions.** The rest-period rule (`s-instr-rest`) and the choice
  to use part-time staff before overtime (`s-dec-closers`) come from the user, so they are
  `instruction` statements, and `stop-rest` enforces the first.

Scenario: [`tests/scenarios/business-operations.md`](../../tests/scenarios/business-operations.md).
