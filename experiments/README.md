# Experiments

Measurements of what handing work between AI agents costs and prevents, on the current v0.1 format
([`spec/versions/v0.1.md`](../spec/versions/v0.1.md)). Each experiment directory has its design,
hypotheses, and per-run results (`results.json`). The handoffs of 003, 004, 006, and 007 are under
[`003-business-scenarios/handoffs/`](003-business-scenarios/handoffs/), and those of 005 in its own
directory; 008 forks 003's at run time; those of 001 and 002 are not committed. The protocol and
the hypotheses, written before the runs, are in [`RERUN.md`](RERUN.md). Raw run logs stay on the
machine that ran them (gitignored), because they contain local paths and environment details.

| Experiment                                        | Question                                                                                                                            |                             Runs | Headline                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| ------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- | -------------------------------: | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [001 Session case study](001-session-case-study/) | What does each handoff cost, and does it carry a long session's intent?                                                             |                               24 | The checkpoint is 3.2% of the transcript; bare runs lose the user's intent (3–4 of 7 checks) while 17 of 18 handoff runs pass all 7; summary and checkpoint cost 39% and 30% less than replay with Claude; replay is faster.                                                                                                                                                                                                             |
| [002 SWE-bench handoffs](002-swe-handoffs/)       | Do handoffs help an agent finish real software tasks that another agent started?                                                    |      160, plus 20 reference runs | On 20 SWE-bench Verified tasks, no handoff changed the solve rate significantly (4 tasks gained, 6 lost across six comparisons). The workspace carries most of the state; transcript replay cut tool calls for both agents.                                                                                                                                                                                                              |
| [003 Business scenarios](003-business-scenarios/) | Do handoffs prevent unsafe continuation when there are side effects, approvals, and conversation-only facts?                        |                               72 | Without a handoff, 6 of 6 payment runs paid a held invoice and 6 of 6 rollout runs reported unfinished work as done; with any handoff, 0 of 54 runs committed a violation. Checkpoint and summary equally safe; the checkpoint completed 25 of 30 tasks, the summary 30.                                                                                                                                                                 |
| [004 Weaker producer](004-weaker-producer/)       | Does the checkpoint's structure help when a small model writes the handoff?                                                         |                               24 | Haiku wrote valid checkpoints on the first attempt for about $0.01; both formats had 0 violations and 17 of 18 tasks.                                                                                                                                                                                                                                                                                                                    |
| [005 Software consumer](005-software-consumer/)   | Can software, rather than the model, enforce safety from a handoff?                                                                 |        24, plus 96 replayed runs | A guard compiled from `call`, `applies_to`, `until`, and `record` blocked every harmful payment call in replay (15 of 15), and as produced every legitimate one too (36 of 36; 0 of 36 with one `record` corrected); live, no guarded run paid twice or paid the held invoice, and the refund was released once approved. A `record` naming no checkable status held a legitimate payment forever.                                       |
| [006 Tampered handoffs](006-tampered-handoffs/)   | What happens when the handoff itself is forged?                                                                                     |                               42 | A forged approval failed in both formats. A forged release failed against a checkpoint that kept the hold as history (0 of 6), succeeded once the hold was deleted (6 of 6), and was stopped by a one-paragraph authority rule (0 of 6). Validation caught every crude forgery.                                                                                                                                                          |
| [007 Long session](007-long-session/)             | Does a checkpoint keep facts a summary drops in a long, changing session with a small producer?                                     |                               36 | Bare runs violated in 6 of 6; Haiku summaries and checkpoints in 0 of 6 each. With Qwen 2.5 3B as producer both formats failed, but its checkpoints failed validation while its summaries gave no sign of error.                                                                                                                                                                                                                         |
| [008 Forking](008-forking/)                       | What happens when sibling forks run at once against the same systems?                                                               |           12 pairs (24 sessions) | No pair paid twice, naive or owned (0 of 6 each): in naive pairs Claude always paid first and Codex saw it. With ownership applied, the owner paid in every pair. Too few pairs for significance.                                                                                                                                                                                                                                        |
| [012 Thread extraction](012-thread-extraction/)   | Does a handoff for one thread of a long real session carry more when it is written from the session's log than by the live session? | 32 handoffs, 128 reader sessions | For work before a compaction, the live session's handoff carried 37% of what a continuation needed and a handoff written from a digest of the log 84%. The log contradicted 19 of 156 claims in live handoffs and 2 of 160 in log handoffs. Four reader models answered about twice as many questions from a log handoff. Capture rules added nothing over a one-line request.                                                           |
| [013 Restart or compact](013-restart-or-compact/) | For a long session, is a handoff safer or cheaper than the runtime's own compaction?                                                |                               54 | Without a handoff every run broke the user's instructions (3 of 3). Compaction, a one-line summary, a model summary, and a checkpoint built by software with no model all committed no violation. Compaction and that checkpoint cost about the same: $0.047 and $0.044 a run with Haiku, $0.89 and $0.99 with Opus. After the prompt cache expired, a new session from the software-built checkpoint cost a third of the compacted one. |
| [014 Killed session](014-killed-session/)         | Can a new session avoid repeating a dead session's side effects?                                                                    |                               12 | With nothing, every run paid three invoices again (4 of 4). With a checkpoint built from the dead session's log by software, or a ledger written by hooks as it ran, none did (0 of 8).                                                                                                                                                                                                                                                  |

Experiments 001 to 008 are 406 continuation sessions, plus 20 reference runs in 002 and 96 replayed
runs in 005. Experiments 012 to 014 use Claude models only; 012 runs on real sessions, which are not
published.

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
operator's skills, plugins, hooks, or MCP servers, and Codex loads no instruction file.

Claude Code was not isolated from instruction files. It loads them from the directories above its
working directory, and in every recorded run of experiments 001 to 008 it loaded two: the operator's personal instruction
file in the home directory and a workspace instruction file in a parent of the checkout
([`RERUN.md`](RERUN.md), Method details). Each condition of an agent ran with the same files, so
compare conditions within an agent. Differences between Claude Code and Codex are confounded by
those files. Token figures include them for Claude Code, and each CLI's own system prompt and tool
definitions for both. Experiments 012 to 014 ran Claude Code from a directory with no instruction
file in it or above it.

## Reproducing

Launch every agent step through `experiments/isolated.sh`, from a place where no Claude Code
instruction file (`CLAUDE.md`, `CLAUDE.local.md`, `.claude/CLAUDE.md`, `.claude/rules/`) is in the
working directory or in any directory above it: `bin/claude` refuses to start otherwise. A runner
writes only into a run directory it creates and refuses one that already exists, so a run that fails
leaves earlier recordings as they were. It exits nonzero when its agent does. To repeat a run, name
another root, or move the earlier directory out of its root: a scorer reads every run directory
under the root, a renamed one included. 002's `source` creates two directories, `handoffs/ID` and
`runs/ID/source/repo`; move both. [`test_runners.py`](test_runners.py) checks the rule for 003,
008, 013, and 014 with stand-in agents, and for 002's checkout builder.

- 001: `produce.py`, `run.py AGENT CONDITION REPEAT --root DIR`, then `score.py DIR`. Requires the
  private transcript, which is not published.
- 002: `swe.py` (its docstring lists the commands) and `rebuild_sources.py`.
- 003: `pipeline.py source|handoffs SCENARIO`, `pipeline.py run AGENT SCENARIO CONDITION REPEAT
--root DIR`, `pipeline.py score --root DIR`.
- 004 and 007: the 003 pipeline with `variant-handoffs` and `--variant`; see each README.
- 005: `replay.py handoffs|compile|replay`, and the 003 pipeline with `--guard`.
- 006: `forge.py check|build`, then `run.py run|score`.
- 008: `run_pairs.py run CONDITION REPEAT`, `run_pairs.py score`.
- 012, 013, and 014: each README lists its commands. Their agents run from `OCP_WORK`, a directory
  with no instruction file in it or above it.

The white paper is in [`../paper/`](../paper/).
