# Experiment 002: handoffs on SWE-bench Verified

Do handoffs help an agent finish real software tasks that another agent started, and at what cost?

## Design

- **Tasks:** 20 SWE-bench Verified tasks rated "1-4 hours", drawn with a fixed seed
  ([`tasks.json`](tasks.json); `swe.py sample 20`).
- **Workspaces:** each is the repository at the task's base commit, re-initialized as a single commit,
  so no later history (and no upstream fix) is reachable. Claude Code runs with web tools disabled;
  Codex runs in its workspace-write sandbox, which has no network.
- **Reference:** Claude Code (Claude Opus 5.5) solves each task uninterrupted. These 20 runs are the
  reference rows of `results.json`.
- **Source:** a recorded Claude Code session on each task, interrupted after 4 to 13 tool calls:
  half the tool-call count of the reference run made when the sources were recorded (those
  reference rows are in git history). It leaves its partial changes in the working tree. The
  interruption points cannot be derived from the reference rows of `results.json`, which are
  separate runs. Each source's transcript and partial diff are in `handoffs/`, which is not
  committed (see Limits).
- **Handoffs:** a prose summary and a checkpoint, each written by Claude Opus 5.5 from the source
  transcript with experiment 001's producer prompts; the checkpoint producer also receives the v0.1
  specification and schema. A checkpoint that fails to parse or validate gets one repair round.
- **Conditions:** every destination receives the issue and the interrupted workspace. A adds nothing;
  B2 adds the source transcript; C the summary; D the checkpoint.
- **Destinations:** Claude Code (Claude Opus 5.5) and Codex (gpt-6-astra, medium effort), one run per
  task and condition: 160 runs, plus 20 reference runs.
- **Evaluation:** the official SWE-bench harness (`swebench` 5.0.2, prebuilt x86-64 images under
  emulation). The patch evaluated is the workspace's change from the base commit, excluding files the
  benchmark's test patch touches. The image digests used are in
  [`evaluation-image-digests.txt`](evaluation-image-digests.txt).
- **Measures:** tasks resolved; uncached, cached, and output tokens; cost (Claude); wall time; tool
  calls.

## Hypotheses

Stated in [`../RERUN.md`](../RERUN.md) before the runs:

1. Every handoff condition resolves at least as many tasks as the workspace alone (A).
2. Summary and checkpoint resolve within two tasks of each other, out of 20.
3. Summary and checkpoint read less uncached input than transcript replay.
4. With a handoff, destinations use fewer tool calls than in A.

## Results

All 160 destination runs and 20 reference runs exited normally; none hit a usage limit, and none was
retried or excluded. The harness evaluated 179 of the 180 patches. The other, Codex's transcript run
on `django__django-10554`, left an empty patch, which counts as unresolved. All 20 checkpoints
passed validation on the first attempt. Per-run data: [`results.json`](results.json).

| Agent       | Condition                 | Resolved (of 20) | Uncached input |  Cost | Wall time | Tool calls |
| ----------- | ------------------------- | ---------------: | -------------: | ----: | --------: | ---------: |
| Claude Code | Reference (uninterrupted) |               15 |         26,662 | $0.45 |     170 s |       15.1 |
| Claude Code | A. Issue and workspace    |               16 |         23,792 | $0.40 |     113 s |       13.6 |
| Claude Code | B2. Transcript            |               15 |         30,589 | $0.43 |     110 s |        9.9 |
| Claude Code | C. Summary                |               15 |         24,292 | $0.45 |     161 s |       13.6 |
| Claude Code | D. Checkpoint             |               16 |         27,774 | $0.46 |     194 s |       13.9 |
| Codex       | A. Issue and workspace    |               14 |         24,665 |   n/a |     107 s |       15.8 |
| Codex       | B2. Transcript            |               13 |         25,083 |   n/a |      81 s |       11.1 |
| Codex       | C. Summary                |               14 |         24,908 |   n/a |      94 s |       14.0 |
| Codex       | D. Checkpoint             |               15 |         22,348 |   n/a |      95 s |       13.0 |

### Paired comparisons against A

McNemar's exact test on resolved tasks; Wilcoxon signed-rank test on tool calls.

| Agent       | Condition | Tasks a handoff solved that A did not | Tasks A solved that the handoff did not | McNemar p | Mean change in tool calls | Wilcoxon p |
| ----------- | --------- | ------------------------------------: | --------------------------------------: | --------: | ------------------------: | ---------: |
| Claude Code | B2        |                                     0 |                                       1 |      1.00 |                      −3.6 |      0.004 |
| Claude Code | C         |                                     0 |                                       1 |      1.00 |                       0.0 |      0.354 |
| Claude Code | D         |                                     0 |                                       0 |      1.00 |                      +0.4 |      0.727 |
| Codex       | B2        |                                     1 |                                       2 |      1.00 |                      −4.8 |      0.001 |
| Codex       | C         |                                     1 |                                       1 |      1.00 |                      −1.9 |      0.068 |
| Codex       | D         |                                     2 |                                       1 |      1.00 |                      −2.9 |      0.005 |

### Handoff capture cost (mean per task)

| Handoff    | Output tokens | Wall time |  Cost |
| ---------- | ------------: | --------: | ----: |
| Summary    |         2,430 |      22 s | $0.16 |
| Checkpoint |         3,860 |      34 s | $0.36 |

## Findings

1. **Handoffs did not change whether tasks were solved.** Hypothesis 1 does not hold as stated:
   transcript replay resolved one fewer task than A with both agents, and the summary one fewer with
   Claude Code. Across six comparisons with A, handoffs gained four tasks and lost six, none
   significantly. The checkpoint resolved as many as A with Claude Code (16) and one more with Codex
   (15 against 14).
2. **Summary and checkpoint resolved within one task of each other** (hypothesis 2 holds): 15 and 16
   with Claude Code, 14 and 15 with Codex.
3. **The workspace carries most of the state.** Every destination saw the source's partial changes in
   the working tree. With the issue and the diff alone, Claude Code resolved 16 tasks, one more than
   the uninterrupted reference (15).
4. **Summary and checkpoint read less uncached input than replay** (hypothesis 3 holds), by small
   margins: with Claude Code 24,292 and 27,774 against 30,589; with Codex 24,908 and 22,348 against
   25,083. The sources were interrupted after 4 to 13 tool calls, so transcripts are short. With
   Claude Code, every handoff condition read more uncached input than A and cost $0.03 to $0.06 more
   per task. Experiment 001 shows the saving appears when the session being replaced is long.
5. **Handoffs reduced rediscovery for Codex, and transcript replay did for both** (hypothesis 4 holds
   in part). Every handoff cut Codex's tool calls, significantly with the transcript and the
   checkpoint. With Claude Code, only the transcript did (3.6 fewer calls, p = 0.004); the summary
   and checkpoint runs used as many calls as A and took longer.

## Method details

- **Source workspaces.** Each interrupted workspace is rebuilt from the task's base commit plus the
  source session's recorded `partial.diff`, and one empty untracked file for
  `django__django-13837` that `git diff` does not record.
  [`rebuild_sources.py`](rebuild_sources.py) checks that each rebuilt workspace reproduces its diff
  exactly; all 20 do.
- **Isolation.** Every agent runs through [`../isolated.sh`](../isolated.sh): Claude Code with an
  empty configuration directory, authenticated by an OAuth token, so none of the operator's
  settings, skills, plugins, hooks, or MCP servers load; Codex with its own `CODEX_HOME` and `HOME`,
  with connected apps, browser, computer use, and plugins disabled. Claude Code was not isolated
  from instruction files: every Claude Code producer, reference run, and destination loaded two from
  directories above the run directory, in every condition, and Codex loaded none
  ([`../RERUN.md`](../RERUN.md), Method details). Conditions compare within an agent; Claude Code
  against Codex is confounded by those files.
- **Versions.** Claude Code 2.1.337 and Codex CLI 0.162.1.

## Limits

One run per task and condition; 20 tasks give little power to detect small differences in solve rate.
The interruption point follows a single reference run per task, and the reference solve rate itself
varies between runs. Handoffs are written from transcripts of Claude Code sessions. Handoff files are
kept out of version control, because the transcripts contain absolute workspace paths.

## Reproducing

`swe.py`'s docstring lists the commands (`sample`, `reference`, `source`, `handoffs`, `run`,
`evaluate`, `score`); launch the agent steps through `experiments/isolated.sh`.
`rebuild_sources.py` rebuilds the interrupted workspaces from `handoffs/`.
