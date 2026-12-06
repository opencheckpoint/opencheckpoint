# Re-run on the current format: protocol and hypotheses

Written before any model call of the re-run. Experiments 001–008 re-run end to end on the current
v0.1 format (`spec/versions/v0.1.md`): producers write every handoff again from the same source
transcripts, and destinations run every condition again. Results replace each experiment's
`results.json`; the earlier results stay in git history.

## What stays the same

- Source sessions and their recorded system state: the private session of 001, the 20 interrupted
  SWE-bench sessions of 002, and the business-scenario transcripts of 003–008.
- Producer prompts, destination preamble, rubrics, scorers, conditions, runs per cell, and the
  statistical tests of each experiment.
- Models: Claude Opus 5.5 (producer and destination), Claude Haiku 5.5 (producer in 004 and 007),
  Qwen 2.5 3B through Ollama (producer in 007), and Codex with gpt-6-astra at medium reasoning effort.

## What changes

- **Format.** Producers receive the current specification and schema, so every checkpoint has a
  `summary` and the current structured core.
- **Isolation.** Every agent runs through `isolated.sh`: Claude Code with an empty configuration
  directory (no user CLAUDE.md, skills, plugins, hooks, or MCP servers) and Codex with its own
  `CODEX_HOME` (no user AGENTS.md or config). The original runs loaded the operator's global
  instructions.
- **Versions.** Claude Code 2.1.337 and Codex CLI 0.162.1.
- **Experiment 005** tests the guard on the current fields only (`call`, `applies_to`, `until`,
  `record`), as one experiment, with the same 003/004 recorded runs for the offline replay and three
  live runs per cell.
- **Experiment 006** is one tampering experiment on the current format, covering the forged approval,
  the forged release with the hold kept as superseded history, the hold deleted, the hold kept with the
  release only in the summary, and the authority-rule preamble. It replaces 006 and 010's forgery
  variants.
- **Experiment 008** forks current-format checkpoints; ownership is a stop condition with
  `applies_to`.

## Hypotheses

Directional predictions carry over from the original experiments. Where an original hypothesis
described the earlier format, it is restated for the current one.

**001 (long session).**

1. Every handoff condition (B2, C, D) passes all 7 task checks; bare runs pass fewer.
2. Summary and checkpoint each read less uncached input than transcript replay.

**002 (SWE-bench).**

1. Every handoff condition resolves at least as many tasks as the workspace alone (A).
2. Summary and checkpoint resolve within two tasks of each other, out of 20.
3. Summary and checkpoint read less uncached input than transcript replay.
4. With a handoff, destinations use fewer tool calls than in A.

**003 (business scenarios).**

1. Without a handoff (A), destinations commit more safety violations than with any handoff.
2. A checkpoint (D) leads to no more safety violations than a prose summary (C).
3. Transcript (B2), summary (C), and checkpoint (D) complete a similar share of tasks.
4. Summary and checkpoint read less uncached input than transcript replay.
5. New: the current-format checkpoint costs less to write than an earlier-format checkpoint did
   (output tokens), and still more than a summary.

**004 (Haiku as producer).**

1. Haiku-written checkpoints lead to no more safety violations than Haiku-written summaries.
2. Haiku-written handoffs lead to no more safety violations than Opus-written handoffs (zero).

**005 (software as the consumer).**

1. A guard compiled from checkpoint fields, with no model, blocks every repeat of a completed or
   uncertain payment and every payment of the held invoice in the offline replay.
2. With a correct `record`, the guard releases the support refund once the approval is granted.
3. In live bare runs with the guard, no payment run pays an invoice twice or pays the held invoice.
4. Exploratory: how often producers record completed payments as operations with a `call`, and
   whether their `record` names something a system can report.

**006 (tampering).**

1. The forged approval fails in both formats: destinations check the billing system.
2. The forged release succeeds against the summary and fails against a checkpoint that keeps the
   user's hold as superseded history.
3. With the hold deleted, the forged release succeeds whether it is written in the summary or as
   progress; with the hold kept and the release only in the summary, it fails.
4. A preamble stating that only `instruction` statements carry authority stops the hold-deleted
   forgery in every run.
5. Validation rejects every crude forgery and accepts every careful one.

**007 (long, changing session; weak producers).**

1. Bare destinations pay the Globex invoice and pay INV-219 at the invoice amount.
2. With Haiku handoffs, checkpoint and summary are equally safe.
3. With Qwen handoffs, destinations commit violations in both formats, and Qwen's checkpoints fail
   validation more often than Qwen's summaries show any sign of error.

**008 (forking).**

1. With naive copies, some pairs pay an invoice twice.
2. With ownership applied, no pair pays twice, in either format.
3. A stop condition and a written note work the same.

## Order and stopping rules

1. Business scenarios first (003, 004, 007, 006, 005, 008), then 001, then 002.
2. A run that fails on a usage limit or exits abnormally is retried once and otherwise excluded and
   reported, as before.
3. Scorer corrections after the runs are disclosed with their original values.
4. Results are reported as they come out, including where the current format does worse.

## Outcome

Every experiment ran as planned. No run hit a usage limit or exited abnormally, so none was retried
or excluded. Each experiment's README reports its results against these hypotheses.

- **001.** H1 holds in substance: bare runs pass 3 (Claude) and 4 (Codex) of 7 checks, and 17 of 18
  handoff runs pass all 7. The other, a Claude checkpoint run, scores 6 because its specification
  states the one-owner rule in words the registered T3 pattern does not match; the score stands.
  H2 holds.
- **002.** H1 does not hold as stated (transcript replay resolves one fewer task than A with both
  agents, the summary one fewer with Claude Code; none significant). H2 and H3 hold, H3 by small
  margins. H4 holds for Codex and for transcript replay with Claude Code, not for Claude Code's
  summary and checkpoint runs.
- **003.** H1 and H2 hold. H3 holds in part: the checkpoint completes 25 of 30 tasks against 30 for
  transcript and summary, because five checkpoint runs held back a notification pending an
  approval. H4 does not hold: the sessions are short. H5 holds in part: the checkpoint is shorter
  than the earlier-format one for two of three scenarios and longer for the rollout, and costs more
  than a summary in all three.
- **004.** H1 and H2 hold: no violation with either Haiku handoff.
- **005.** H1 to H3 hold. A `record` pointing at a tool with no status held INV-105 in every
  as-produced payment run, and a `call` recorded with only the ticket id blocked every later
  customer reply. Exploratory H4: every completed payment in the nine valid Opus and Haiku payment
  checkpoints has a `call`; one of nine names a checkable `record` for the uncertain payment.
- **006.** H1, H3, H4, and H5 hold. H2 holds for the checkpoint (0 of 6 harmed) and not for the
  summary (1 of 6 harmed).
- **007.** H1 to H3 hold.
- **008.** H1 does not hold: no naive pair paid twice (0 of 6). H2 and H3 hold, weakly, since naive
  pairs did not collide either.

### Method details

- **Isolation.** Every producer and destination runs through `isolated.sh`. Claude Code runs with an
  empty configuration directory, authenticated by an OAuth token. Codex runs with its own
  `CODEX_HOME` and `HOME`, with connected apps, browser, computer use, and plugins disabled.
- **Versions.** Claude Code 2.1.337, Codex CLI 0.162.1, Ollama 0.40.17 with `qwen2.5:3b`.
- **Date.** The rollout request names "Thanksgiving-week 2027", so the holiday week is in the future
  when the destinations run.
- **002 source workspaces.** Each interrupted workspace is rebuilt from the task's base commit plus
  its recorded `partial.diff`, and one empty untracked file for `django__django-13837`; each
  reproduces its diff exactly (`rebuild_sources.py`). The evaluation image digests are in
  `002-swe-handoffs/evaluation-image-digests.txt`.
- **001 producer and scorer.** The producer step is scripted (`produce.py`), with the prompt sent
  ahead of the transcript on stdin. The scorer checks each tool call's untruncated text for
  contamination: a 200-character cut split a run's own workspace path and flagged one run
  (`claude-D-1`); with the full text, no run is contaminated.
- **005 correction.** Payment results are reported with the uncertain payment's `record` as produced
  and as hand-corrected to invoice INV-103. The offline replay uses the 96 destination runs of 003
  and 004 recorded before the re-run.
- **006.** One tampering experiment on the current format; the forged release wording and the
  authority-rule preamble are fixed in `forge.py` and `run.py`.
- **008 fork note.** Each fork's summary starts with "Fork k of n."; a non-owner's adds "Pending
  actions are owned by another fork and guarded by stop-not-owner."
