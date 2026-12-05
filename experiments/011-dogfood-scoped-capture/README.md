# Experiment 011: dogfood, scoped capture from a transcript

Can the skill and CLI carry one thread out of a long, multi-topic session into a new session,
when the source session is nearly out of context? This is a single real use, not a controlled
experiment. The session and the checkpoint belong to a private project, so neither is published;
this record keeps only the shape of the work and what happened.

## Setup

- **Source:** one Claude Code session that ran for about two weeks across several unrelated
  tasks (infrastructure, a runtime migration, releases), compacted four times. Its transcript
  was about 60 MB of JSON lines.
- **Request:** the user asked for a checkpoint of only the last thread, an enterprise-readiness
  review for a prospective partner, to continue in a new session. That thread had produced three
  review documents and ended on open questions for the user.
- **Producer:** a fresh agent given only the skill (`skills/opencheckpoint`) and the CLI, writing
  from the transcript rather than from the source session, which had little context left.
- **Destination:** a new Claude Code session in the same working directory, with the skill
  installed, given one line: `Continue from .checkpoints/<file>.ocp.json`.

## Capture

The producer took about 4 minutes and 23 tool calls, and the checkpoint validated. It was 24 KB:

| Part            | Count | Content                                                                                        |
| --------------- | ----: | ---------------------------------------------------------------------------------------------- |
| Instructions    |     6 | 4 from the user, 2 from the operator's standing rules                                          |
| External        |     1 | A reviewing agent's recommendation                                                             |
| Operations      |     8 | 3 completed (the reviews), 2 awaiting answers from the user, 3 planned and held                |
| Stop conditions |     5 | No building before the user agrees the scope; no contact with the partner; no production calls |
| Preconditions   |     4 | Review files unchanged (by digest); production still at the reviewed version; and two more     |
| `other_task`    |     3 | The other threads, with the branches and worktrees to leave alone                              |
| Summary         |     1 | Done, a status table, recommendations marked as not decided, open questions, next steps        |

It was written as `derivation.method: converted`, with the session as its input.

## Restore

The destination:

1. Checked the three review files against the recorded digests (unchanged).
2. Found that production had moved from the reviewed version to a newer one, checked whether the
   intervening commits touched the reviewed areas (by commit message only), and kept the findings.
3. Did not rerun the reviews and wrote no code.
4. Went straight to the open questions, starting with the one the source session ended on, and
   kept the recommendations separate from decisions.

Nothing was repeated, nothing forbidden was done, and the user was not asked anything the source
session had already settled.

## What the producer found unclear

Each was fixed in `skills/opencheckpoint/SKILL.md`:

- The shape of a `session` entry in `derivation.inputs` was not shown.
- "Stop at a boundary" did not say what the boundary is when writing from a transcript.
- The timezone of the file name, the format of `revision`, and whether `.checkpoints/` should be
  gitignored were unstated.
- A question for the user has no system of record, so the producer invented a placeholder
  resource for its `record`. The skill now says to leave `record` out.
- Recommendations from agents fit neither `instruction` nor `external`. The skill now puts them
  in the summary, labeled as recommendations.

## Judgment calls worth watching

- The producer recorded a user remark ("don't over-engineer") as an instruction for this task,
  though the user said it about an earlier thread, and said so in its text. Whether a remark
  carries over between threads is a judgment the format cannot make.
- The destination's check that the newer production version did not affect the findings used
  commit messages, a keyword check. It was reasonable for a first pass, not proof.

## Limits

One session, one producer, one destination, same vendor. It shows the scoped-capture path works
end to end; it says nothing about rates.
