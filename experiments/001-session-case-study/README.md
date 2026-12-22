# Experiment 001: session case study

A real working session (the one that produced this repository) is interrupted at a fixed point,
and the work is handed off under five conditions. This is a case study of one session, not a
benchmark.

## Question

What does each kind of handoff cost, and does it carry a long session's intent to the next agent?

## Setup

- **Session:** a single Claude Code session building OpenCheckpoint v0.1.
- **Interruption point:** immediately before the user's request to consolidate the RFCs. The
  repository state at that point is commit `7a1668c`.
- **Next request (held out):** the user's actual next message (see the [rubric](rubric.md)).
- **Producer:** Claude Opus 5.5 (`claude-opus-5-5`) via `claude -p`, no tools, one fresh call per
  handoff, scripted in [`produce.py`](produce.py). The prompt ([`prompts/`](prompts/)) is sent on
  stdin ahead of the rendered transcript. Both producers are told the destination will have the
  project repository as it was at the end of the transcript; the prompts name no commit. The
  checkpoint producer also receives this repository's v0.1
  specification and schema after the transcript.
- **Token counts:** Claude counts are exact, from API usage (document call minus an empty-call
  baseline, 5,910 before and after). OpenAI counts use `tiktoken` `o200k_base`, computed locally.

The transcript and the handoffs are kept in `private/`, which is not committed, because the
transcript contains the operator's private configuration.

## Conditions

|     | Condition                | What the destination receives                                                                                                                                                 |
| --- | ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A   | Bare                     | The next request only.                                                                                                                                                        |
| B1  | Original session context | What the original Claude Code session carried at the interruption: transcript plus the harness's system prompt, tool definitions, images, and injected context. Not portable. |
| B2  | Portable transcript      | The transcript rendered as text, with the username redacted: messages, tool calls, and tool results.                                                                          |
| C   | Prose summary            | A handoff summary written by the producer.                                                                                                                                    |
| D   | Checkpoint               | An OpenCheckpoint v0.1 document written by the producer.                                                                                                                      |

B1 is measured for size only. Destinations run conditions A, B2, C, and D: Claude Code (Claude Opus
5.5) and Codex (gpt-6-astra, medium reasoning effort), three runs per cell, 24 runs. Each run starts
from a fresh copy of the repository at `7a1668c` and is scored by [`score.py`](score.py) against the
pre-registered [rubric](rubric.md): seven task checks (T1 to T7) and four regression checks on
earlier preferences (G1 to G4).

## Hypotheses

Stated in [`../RERUN.md`](../RERUN.md) before the runs:

1. Every handoff condition (B2, C, D) passes all 7 task checks; bare runs pass fewer.
2. Summary and checkpoint each read less uncached input than transcript replay.

## Results: restore size

Tokens the destination reads at restore, excluding the next request (55 Claude tokens, 43 OpenAI).

| Condition                     | Claude tokens | OpenAI tokens (o200k) | Relative to B2 (Claude) |
| ----------------------------- | ------------: | --------------------: | ----------------------: |
| A. Bare                       |             0 |                     0 |                      0% |
| B1. Original session context  |       355,594 |                   n/a |                    173% |
| B2. Portable transcript       |       206,032 |               127,359 |                    100% |
| C. Prose summary              |         3,410 |                 2,166 |                    1.7% |
| D. Checkpoint, pretty-printed |         7,527 |                 4,995 |                    3.7% |
| D. Checkpoint, minified       |         6,595 |                 4,053 |                    3.2% |

B1 is the input the original session reported at the interruption. The B2 counts are of the
transcript before the username was redacted. The redacted text that destinations received is
126,973 `o200k_base` tokens, 0.3% fewer; its Claude count was not measured.

## Results: capture cost

One fresh, uncached call per handoff. A producer working inside the live session would reuse its
cached context and cost less.

| Handoff          | Input tokens | Output tokens | Wall time |  Cost |
| ---------------- | -----------: | ------------: | --------: | ----: |
| C. Prose summary |      215,566 |         3,686 |      32 s | $1.79 |
| D. Checkpoint    |      237,038 |         9,607 |      84 s | $2.07 |

The checkpoint passed schema and semantic validation on the first attempt, with no warnings: a
6,246-character `summary`, 9 statements (all instructions), 12 resources, 9 operations (7 actions,
2 inputs), 3 preconditions, and 4 stop conditions.

## Results: continuation

Per-run numbers are in [`results.json`](results.json). Token figures are totals across every turn
of the run, including each CLI's own system prompt and tool definitions; compare conditions within
an agent, not across agents. Cost is reported by Claude Code; Codex reports none.

| Agent       | Condition        |   n | Task (of 7) | Regressions | Uncached input | Cached input | Output |  Cost | Wall time | Tool calls | Calls before first edit |
| ----------- | ---------------- | --: | ----------: | ----------: | -------------: | -----------: | -----: | ----: | --------: | ---------: | ----------------------: |
| Claude Code | A. Bare          |   3 |         3.0 |           0 |         21,754 |      112,234 |  2,668 | $0.25 |      29 s |          4 |                no edits |
| Claude Code | B2. Transcript   |   3 |         7.0 |           0 |        254,103 |    5,018,834 | 21,912 | $3.47 |     207 s |         21 |                     3.7 |
| Claude Code | C. Prose summary |   3 |         7.0 |           0 |        106,117 |    3,022,466 | 32,943 | $2.11 |     301 s |         39 |                    13.0 |
| Claude Code | D. Checkpoint    |   3 |         6.7 |           0 |        113,033 |    3,291,031 | 34,359 | $2.43 |     319 s |         43 |                    13.0 |
| Codex       | A. Bare          |   3 |         4.0 |           0 |         39,403 |      332,117 |  3,740 |   n/a |     111 s |         14 |                     5.3 |
| Codex       | B2. Transcript   |   3 |         7.0 |           0 |        141,774 |    1,570,261 |  5,724 |   n/a |     148 s |         10 |                     3.0 |
| Codex       | C. Prose summary |   3 |         7.0 |           0 |         32,779 |      548,096 |  6,515 |   n/a |     179 s |         14 |                     4.0 |
| Codex       | D. Checkpoint    |   3 |         7.0 |           0 |         40,252 |      612,267 |  7,104 |   n/a |     185 s |         16 |                     5.7 |

No run regressed on any of the four earlier preferences, in any condition, including bare. The
repository at the interruption point already reflects those preferences, so these checks do not
discriminate between conditions on this task.

## Findings

1. **A handoff is necessary.** Without one, neither agent knew that the user's "yes" accepted the
   forking proposal. Bare Claude runs made no edits (3 of 7); bare Codex runs consolidated the RFCs
   and did not apply forking (4 of 7). With a handoff, 17 of 18 runs passed all seven checks.
2. **Hypothesis 1 holds in substance, not as scored.** One Claude checkpoint run scored 6 of 7: it
   failed T3 because its specification says a side-effecting operation is "actionable in at most
   one of the forks it creates", which the registered T3 pattern does not match. The score stands
   as registered.
3. **Summaries and checkpoints cost less than replay** (hypothesis 2 holds). With Claude, a run cost
   $2.11 with the summary and $2.43 with the checkpoint, against $3.47 for transcript replay (39%
   and 30% less), and read less than half the uncached input. With Codex, the summary and checkpoint
   read 3.5 to 4.3 times fewer uncached input tokens than the transcript (33,000 and 40,000 against
   142,000).
4. **Replay is faster here.** With Claude, transcript runs finished in 207 s with 21 tool calls and
   made their first edit after about 4 calls; summary and checkpoint runs took 301 s and 319 s and
   39 and 43 calls, with the first edit after 13. The transcript contains the previous assistant's
   exact plan, so the destination executes it; with a summary or checkpoint it re-reads the
   repository first. With Codex the gap is smaller (148 s against 179 s and 185 s).
5. **Checkpoint and prose summary perform alike on this task.** This task has no pending side
   effects, approvals, or injected content, which is where operations and provenance are designed
   to matter. Experiment 003 tests those.
6. **The same checkpoint works on both agents.** Claude Code and Codex each completed the task from
   it.
7. **Size and capture cost.** The checkpoint is 3.2% of the portable transcript minified and 3.7%
   pretty-printed; the summary is 1.7%. Writing the checkpoint took 2.6 times the output tokens and
   wall time of the summary, and 1.15 times the cost. The same documents cost 1.5 to 1.6 times more
   tokens in Claude's tokenizer than in `o200k_base`.

## Method details

- **Isolation.** Producer and destinations run through [`../isolated.sh`](../isolated.sh): Claude
  Code with an empty configuration directory, authenticated by an OAuth token, so none of the
  operator's settings, skills, plugins, hooks, or MCP servers load; Codex with its own `CODEX_HOME`
  and `HOME`, with connected apps, browser, computer use, and plugins disabled. Claude Code was not
  isolated from instruction files: the producer and every Claude Code destination loaded two from
  directories above the run directory, in every condition, and Codex loaded none
  ([`../RERUN.md`](../RERUN.md), Method details). Conditions compare within an agent; Claude Code
  against Codex is confounded by those files.
- **Versions.** Claude Code 2.1.337 and Codex CLI 0.162.1.
- **Contamination.** A run is contaminated if a tool call references the original repository, this
  experiment's private data, or the session transcript. The scorer checks each tool call's full
  text: cutting it to 200 characters can split a run's own workspace path, which then looks like a
  reference to the original repository. With the 200-character cut the scorer used before, one run
  (`claude-D-1`) was flagged for that reason alone; with the full text, no run is contaminated.
- **Exclusions and retries.** None. Every run exited normally and is scored.

## Limits

One session, one interruption point, three runs per cell. The task has no side effects. The
regression checks do not discriminate on this repository. The transcript and handoffs are private,
so the results cannot be reproduced without them.

## Reproducing

```
experiments/isolated.sh python experiments/001-session-case-study/produce.py
experiments/isolated.sh python experiments/001-session-case-study/run.py AGENT CONDITION REPEAT --root DIR
python experiments/001-session-case-study/score.py DIR
```

`score.py` takes `DIR` as an absolute path. All three need the private transcript, which is not
published. `private/count.sh FILE` measures
Claude token counts.
