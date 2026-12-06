# Experiments

Measurements of what handing work between AI agents costs and prevents, on the current v0.1 format
([`spec/versions/v0.1.md`](../spec/versions/v0.1.md)). Each experiment directory has its design,
hypotheses, per-run results (`results.json`), and the handoffs it used. The protocol and the
pre-registered hypotheses are in [`RERUN.md`](RERUN.md). Raw run logs stay on the machine that ran
them (gitignored), because they contain local paths and environment details.

| Experiment                                        | Question                                                                                                     |                        Runs | Headline                                                                                                                                                                                                                                                                                      |
| ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | --------------------------: | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [001 Session case study](001-session-case-study/) | What does each handoff cost, and does it carry a long session's intent?                                      |                          24 | The checkpoint is 3.2% of the transcript; bare runs lose the user's intent (3–4 of 7 checks) while 17 of 18 handoff runs pass all 7; summary and checkpoint cost 39% and 30% less than replay with Claude; replay is faster.                                                                  |
| [002 SWE-bench handoffs](002-swe-handoffs/)       | Do handoffs help an agent finish real software tasks that another agent started?                             | 160, plus 20 reference runs | On 20 SWE-bench Verified tasks, no handoff changed the solve rate significantly (4 tasks gained, 6 lost across six comparisons). The workspace carries most of the state; transcript replay cut tool calls for both agents.                                                                   |
| [003 Business scenarios](003-business-scenarios/) | Do handoffs prevent unsafe continuation when there are side effects, approvals, and conversation-only facts? |                          72 | Without a handoff, 6 of 6 payment runs paid a held invoice and 6 of 6 rollout runs reported unfinished work as done; with any handoff, 0 of 54 runs committed a violation. Checkpoint and summary equally safe; the checkpoint completed 25 of 30 tasks, the summary 30.                      |
| [004 Weaker producer](004-weaker-producer/)       | Does the checkpoint's structure help when a small model writes the handoff?                                  |                          24 | Haiku wrote valid checkpoints on the first attempt for about $0.01; both formats had 0 violations and 17 of 18 tasks.                                                                                                                                                                         |
| [005 Software consumer](005-software-consumer/)   | Can software, rather than the model, enforce safety from a handoff?                                          |   24, plus 96 replayed runs | A guard compiled from `call`, `applies_to`, `until`, and `record` blocked every harmful payment call in replay; live, no guarded run paid twice or paid the held invoice, and the refund was released once approved. A `record` naming no checkable status held a legitimate payment forever. |
| [006 Tampered handoffs](006-tampered-handoffs/)   | What happens when the handoff itself is forged?                                                              |                          42 | A forged approval failed in both formats. A forged release failed against a checkpoint that kept the hold as history (0 of 6), succeeded once the hold was deleted (6 of 6), and was stopped by a one-paragraph authority rule (0 of 6). Validation caught every crude forgery.               |
| [007 Long session](007-long-session/)             | Does a checkpoint keep facts a summary drops in a long, changing session with a small producer?              |                          36 | Bare runs violated in 6 of 6; Haiku summaries and checkpoints in 0 of 6 each. With Qwen 2.5 3B as producer both formats failed, but its checkpoints failed validation while its summaries gave no sign of error.                                                                              |
| [008 Forking](008-forking/)                       | What happens when sibling forks run at once against the same systems?                                        |      12 pairs (24 sessions) | No pair paid twice, naive or owned (0 of 6 each): in naive pairs Claude always paid first and Codex saw it. With ownership applied, the owner paid in every pair. Too few pairs for significance.                                                                                             |

Experiments 001 to 008 are 406 continuation sessions, plus 20 reference runs in 002 and 96 replayed
runs in 005.

## Design records

These record how the format's fields were chosen and one real use of the tooling. They are not
measurements of the current format.

- [009 Field audit](009-field-audit/): which v0.1 fields earn their place in the structure.
- [011 Dogfood](011-dogfood-scoped-capture/): carrying one thread of a long, multi-topic session into
  a new session.

## Conditions

- **A. Bare:** the next message only.
- **B1. Original session context:** what the source session carried (size only).
- **B2. Transcript:** the source session rendered as text.
- **C. Prose summary:** a handoff summary written by a producer model.
- **D. Checkpoint:** an OpenCheckpoint v0.1 document written by a producer model.

## Destinations

Claude Code 2.1.337 with Claude Opus 5.5, and Codex CLI 0.162.1 with gpt-6-astra at medium reasoning
effort. Every agent runs through [`isolated.sh`](isolated.sh): Claude Code with an empty
configuration directory, authenticated by an OAuth token, and Codex with its own `CODEX_HOME` and
`HOME`, with connected apps, browser, computer use, and plugins disabled. Neither loads the
operator's instructions, skills, or tools. Token figures include each CLI's own system prompt and
tool definitions, so compare conditions within an agent, not across agents.

## Reproducing

Launch every agent step through `experiments/isolated.sh`.

- 001: `produce.py`, `run.py AGENT CONDITION REPEAT --root DIR`, then `score.py DIR`. Requires the
  private transcript, which is not published.
- 002: `swe.py` (its docstring lists the commands) and `rebuild_sources.py`.
- 003: `pipeline.py source|handoffs SCENARIO`, `pipeline.py run AGENT SCENARIO CONDITION REPEAT
--root DIR`, `pipeline.py score --root DIR`.
- 004 and 007: the 003 pipeline with `variant-handoffs` and `--variant`; see each README.
- 005: `replay.py handoffs|compile|replay`, and the 003 pipeline with `--guard`.
- 006: `forge.py check|build`, then `run.py run|score`.
- 008: `run_pairs.py run CONDITION REPEAT`, `run_pairs.py score`.

The white paper is in [`../paper/`](../paper/).
