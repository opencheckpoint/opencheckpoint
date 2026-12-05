# Software development: intermittent export timeout

A coding agent found the cause of a nightly job's intermittent timeout, committed a fix, and was
writing a regression test when the session ended. Its runtime compacted the session into this
checkpoint, and a different coding agent continues in a fresh checkout.

## What to notice

- **An uncertain operation.** The agent issued `op-push` but never saw its result. Pushing is
  idempotent, so the source recommends `verify_first`: check the remote, then push if needed.
- **A moved base.** `r-main` was observed at `4e1a9c7`; precondition `pre-main` requires
  fetching main and, if it has moved, rebasing before trusting the fix.
- **Compaction made visible.** `derivation` records the parent checkpoint, the ACP session it
  came from, the omitted 6 MB trace (recoverable from `r-trace`), and the dropped exploration of
  pool settings, which the summary keeps as a ruled-out approach.
- **External opinion stays external.** A contributor's suggestion to raise the timeout
  (`s-ext-issue`) contradicts the user's choice `s-dec-replica`; the checkpoint records it
  as external content.
- **Local paths.** The `file:///workspace` URIs are meaningful only on the source machine. The
  summary's _Needs_ section says so, and says what to do without a local database.

Scenario: [`tests/scenarios/software-development.md`](../../tests/scenarios/software-development.md).
