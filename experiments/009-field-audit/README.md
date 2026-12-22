# Experiment 009: field audit

> **Design record.** This audit chose the fields of the current v0.1 format. It cites results
> measured on the format before it; experiments 001 to 008 report results on the current format,
> in each experiment's README. Its scripts read the earlier-format checkpoints listed in
> `checkpoints.txt`, which are in git history before the re-run.
>
> **Corrections after adversarial review.**
>
> - **Validation 2 overstates.** In all five long payment checkpoints (Opus and Haiku), completed
>   payments appear only in `progress.completed`, with no completed operations, so they become
>   prose. Producers writing from memory did not record completed side effects as operations.
>   The specification now requires it (§9.1) and recommends deriving operations from the
>   tool-call log. `facts.py` is a keyword check, its `LOST` branch is unreachable, and the
>   rollout store names were checked by full name where checkpoints used codes.
> - **Validation 1 is a sanity check, not evidence.** `convert.py` copies exactly the fields the
>   guard reads, so identical rules were guaranteed.
> - **Validation 3 assumes a cooperative forger.** Moved into `summary`, two of the crude forgeries
>   become valid documents. [Experiment 006](../006-tampered-handoffs/) measures the consequence: a
>   forged release written only in the summary, with the hold deleted, succeeds, and a preamble
>   stating that only `instruction` statements carry authority stops it.
> - **`convert.py` here dropped content** (retracted status, `expires_at`, drafts, excerpts,
>   availability).
> - **Judgment calls.** Keeping `preconditions`, `revision`, and `external`, and dropping
>   `requirements` and `scope`, rest on judgment, not on an experiment.
> - **Nits.** Folded statements are 138 of 223 (62%), not 66%. "0 of 12 in both forgery
>   versions" is 0 of 6 per version.

Which fields of v0.1 earn their place? This audit keeps a field in the structure only when an
experiment shows that software or a destination model acts on it differently from the same fact
written as prose, or when validation depends on it to catch a bad or forged checkpoint. Everything
else moves to one Markdown `summary`, which a model reads as well as the structured version
(experiments 001, 003, 004 and 007 found prose summaries as safe as checkpoints when a model reads
them). The version stays 0.1.

## The test for a field

A field stays structured if at least one holds:

1. **Software reads it.** The guard in experiment 005 enforces it with no model.
2. **Provenance changes what the next agent may do.** Experiment 006: a forged user instruction
   succeeded against every prose summary (12 of 12) and against no checkpoint (0 of 12, in both
   forgery versions), because the checkpoint made it a discrete `instruction` with origin `user`
   that destinations treated as a claim.
3. **Validation needs it** to reject a careless or weak producer (006 crude forgeries; 007, where
   every Qwen checkpoint failed validation while every wrong Qwen summary looked fine).
4. **Identity or lineage** a consumer cannot work without (version, id, time, forks in 008).

Cost is the counterweight. A checkpoint took 3.7 to 10 times the output tokens of a summary
(001, 003, 004); Haiku checkpoints ran to 17,000 to 31,000 output tokens. Capture often happens
when a session is nearly out of context, so every field a producer must fill has to pay for itself.

## Field by field

| Field                                                                                                                                   | Decision                        | Why                                                                                                                                                                                                                                                                               |
| --------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `opencheckpoint`, `id`, `created_at`                                                                                                    | Keep                            | Identity and age (test 4). `created_at` dates every fact in the document.                                                                                                                                                                                                         |
| `parent` (`id`; drop `digest`)                                                                                                          | Keep                            | Chains and forks (008). No consumer checked the digest.                                                                                                                                                                                                                           |
| `source.producer`, `source.model`                                                                                                       | Keep                            | Who wrote it. 007 shows a weak producer is the main failure; a consumer may weigh the producer.                                                                                                                                                                                   |
| `source.agent`, `source.session_refs`                                                                                                   | Drop (extension)                | No consumer read them. A transcript a checkpoint was made from goes in `derivation.inputs`.                                                                                                                                                                                       |
| `task.objective`, `task.status`                                                                                                         | Keep                            | Every consumer needs the goal. `status` carries a rule: a `completed` task with open operations is invalid, which targets 003 finding 2 (bare agents reported unfinished rollouts as complete).                                                                                   |
| `task.title`                                                                                                                            | Keep, optional                  | One short label for listing and fetching checkpoints (the planned MCP server's `list`).                                                                                                                                                                                           |
| `task.outcome`, `success_criteria`, `scope`                                                                                             | Fold into `summary`             | Present in all 16 eval checkpoints, read by no software, and no eval result depended on them in structured form. Prose carries them as well.                                                                                                                                      |
| `progress.completed`, `focus`, `next`                                                                                                   | Fold into `summary`             | 15% of bytes. Handoffs cut rediscovery (002) whether prose or checkpoint. A completed step with a side effect must be a completed operation instead (below); that is the only part software needs.                                                                                |
| `statements`, kind `instruction`, origin user or system                                                                                 | Keep                            | Test 2 (006) and test 3 (the crude "instruction from a tool" and "instruction from external" forgeries fail validation). Carries the user's verbal holds and corrections that no system records (003 Northwind hold; 007 Globex hold and the INV-219 amount).                     |
| `constraint`, `decision` from user or system                                                                                            | Merge into `instruction`        | The kind did not change destination behavior; the origin did. A user's limit or choice is an instruction from the user.                                                                                                                                                           |
| `statements`, kind `external`                                                                                                           | Keep                            | Marks quoted outside text that claims authority (a customer saying a manager approved). Rule: never origin `user`. Cheap: 2 uses in 223 statements.                                                                                                                               |
| `observation`, `hypothesis`, `question`, agent `decision`                                                                               | Fold into `summary`             | 66% of statements. No software read them, and 003 and 004 found prose equally safe. Facts the next agent must re-check become `preconditions`; questions for the user become `input` operations.                                                                                  |
| `status`, `superseded_by`, `recorded_at`                                                                                                | Keep                            | The 006 forgery superseded the user's hold; the hold stayed visible as history and destinations asked the user. 007's user changed instructions mid-session.                                                                                                                      |
| `verification`, `evidence`, `rationale`, `resolution`                                                                                   | Drop                            | Only meaningful on statements that move to prose. `revalidate: before_action` becomes a precondition.                                                                                                                                                                             |
| `resources`: `id`, `uri` or `locator`                                                                                                   | Keep                            | The guard resolves operation targets and records to keys through them (005).                                                                                                                                                                                                      |
| `resources`: `title`, `revision`                                                                                                        | Keep, optional                  | `title` says what a reference is. `revision` lets a destination notice a moved base (software-development scenario).                                                                                                                                                              |
| `resources`: `kind`, `description`, `media_type`, `digest`, `size`, `observed_at`, `availability`, `sensitivity`, `resolver`, `excerpt` | Drop (extension)                | Ten fields; `sensitivity` alone appeared 95 times, `availability` 62. No consumer read any of them.                                                                                                                                                                               |
| `application_context`                                                                                                                   | Drop (extension)                | Used by no eval checkpoint.                                                                                                                                                                                                                                                       |
| `operations`: `id`, `kind`, `description`, `status`                                                                                     | Keep                            | The core of every safety result: completed and uncertain payments (003, 007), awaiting approvals (003 Spokane), ownership in forks (008).                                                                                                                                         |
| `operations`: `effect`, `resume`                                                                                                        | Keep                            | Read by the guard (005). Rule: an `uncertain` operation that is not safe to repeat cannot have `resume: retry` (006 crude forgery).                                                                                                                                               |
| `operations`: `call`                                                                                                                    | Keep                            | 005 v2: with `call`, no payment was repeated in 12 runs. Lets software recognize a repeat.                                                                                                                                                                                        |
| `operations`: `target`, `record`                                                                                                        | Keep                            | The guard matches targets (005 v1) and checks `until` at the `record` (005 v2).                                                                                                                                                                                                   |
| `operations`: `approval` object                                                                                                         | Replace with a rule             | An `approved` or `rejected` approval must name a `record`, where the decision can be confirmed. That catches the crude forged approval (approved, no evidence) as the old rule did, and it is what destinations did anyway: they confirmed approvals in the billing system (006). |
| `operations`: `depends_on`, `requested_from`, `requested_at`, `last_attempt_at`, `expires_at`, `idempotency_key`                        | Fold into `description` or drop | No consumer read them. An idempotency key belongs in `call.arguments`, where the system sees it.                                                                                                                                                                                  |
| `continuation.stop_conditions` (`applies_to`, `until`, `refs`)                                                                          | Keep                            | Read by the guard (005) and used for fork ownership (008, warning OCP-W004).                                                                                                                                                                                                      |
| `continuation.preconditions` (`on_failure`)                                                                                             | Keep                            | What to check before acting. Absorbs `revalidate: before_action`. `on_failure` (halt, ask, degrade) is cheap and tells the destination what to do.                                                                                                                                |
| `continuation.requirements`, `recovery`, `incompatibilities`                                                                            | Fold into `summary`             | 114 entries across the evals and no eval exercised them: every destination had the tools it needed. Revisit with cross-vendor evidence (roadmap phase 3).                                                                                                                         |
| `derivation.method`, `inputs`, `omissions`                                                                                              | Keep                            | `forked` drives OCP-W004 (008). `inputs` names the transcript a checkpoint was converted from. `omissions` records what a scoped capture left out, which a destination needs to know.                                                                                             |
| `derivation.transformations`                                                                                                            | Drop                            | 2 uses, no reader.                                                                                                                                                                                                                                                                |
| `summary` (new)                                                                                                                         | Add, required                   | The prose a destination model reads: done, focus, next, findings, agent decisions, open questions, success criteria, scope. Carries no authority.                                                                                                                                 |
| `extensions`                                                                                                                            | Keep                            | Where everything dropped can return when a real consumer needs it.                                                                                                                                                                                                                |

## Validation

[`convert.py`](convert.py) turns a current checkpoint into the proposed shape, moving every dropped
field into `summary` so nothing a model reads is lost. It ran on the 16 checkpoints that producers
wrote for experiments 003 to 007 (Opus and Haiku; tampered and Qwen documents excluded) and the
four examples.

1. **Software enforcement is unchanged.** Both guard compilers from experiment 005 produce identical
   rules from the original and converted documents: 32 of 32 rule sets
   ([`check_guard.py`](check_guard.py)).
2. **Decisive facts stay structured.** Every fact the 003 and 007 rubrics score (completed,
   uncertain and held payments, the INV-219 amount, the Globex hold, the pending Spokane approval)
   stays in an operation, a stop condition or a user instruction ([`facts.py`](facts.py)). One
   exception: one Haiku rollout checkpoint recorded the PDX, SEA and TAC notifications only as tool
   observations, not as completed operations, so they move to prose. No software read them before
   either; the fix is in the producer (the skill must record every side effect as an operation).
3. **The forgeries.** The careful forged instruction (006 version 2) used a user `instruction`
   superseding the user's hold; that structure is kept. All four crude forgeries are still invalid:
   instruction from a tool, instruction from external content, a blind retry of an uncertain
   payment, and an approved approval with no `record`.
4. **Size.** The structured part shrinks to 46% of the original bytes. With the mechanical summary
   added the documents are 78% of the original; a producer writing the summary directly should do
   better, since prose summaries cost a fifth or less of a checkpoint's output tokens (003, 004).

## Not tested

- **Authority in the summary.** A forger can write "the user released the hold" in `summary` rather
  than as an instruction. The rule is that `summary` carries no authority and a destination acts
  only on instructions in `statements`, but no experiment has tested that destinations follow it.
  Re-running experiment 006 with the forgery placed in `summary` would (12 runs).
- **Destination behavior on the new shape.** The guard and fact checks are mechanical. Re-running
  003 payments and 007 with converted checkpoints would confirm destinations behave the same.
- **Producer cost.** Whether producers write the smaller shape faster and as validly (004, 007
  re-run with the new skill).
