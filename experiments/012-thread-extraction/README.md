# Experiment 012: pulling one thread out of a long session

A long working session covers several threads of work. The user wants to continue one of them in a
new session, and asks for a handoff. This experiment compares the two places a handoff can come from:
what the live session still holds, and the session's log.

Claude Code keeps a long session within the model's context by compaction: older turns are replaced
by a summary. Its session log is append-only and keeps everything that preceded each compaction.

## Design

- **Sessions.** Seven real working sessions in Claude Code with Claude Opus 5.5, each covering
  several unrelated threads. At the point tested they held 216,000 to 958,000 tokens of context
  and 48 to 216 user messages. Four had compacted once, one four times, and two never. Their logs are
  11 to 232 MB and span 2 to 16 days.
- **Threads.** Haiku lists each session's threads from its user messages
  ([`run.py`](run.py) `threads`). Eight threads are scored: six from the five sessions that
  compacted, two from the two that did not.
- **Digest.** [`session_digest.py`](session_digest.py) reduces a log with no model: every user and
  assistant message in order (assistant messages cut at 6,000 characters), each tool call as one line
  with the first 160 characters of its result, and a marker where each compaction happened. Every
  entry carries its line number in the log. The seven digests are 0.3 to 1.3 MB (138,000 to 550,000
  tokens).
- **Handoffs.** Four per thread, written by Claude Opus 5.5:

  | Handoff         | Source                                               | Request                                                               |
  | --------------- | ---------------------------------------------------- | --------------------------------------------------------------------- |
  | `live_one_line` | the live session, forked at its end, tools disabled  | "Summarize the _topic_ work so I can continue it in a new chat."      |
  | `live_rules`    | the same fork                                        | the capture steps of the OpenCheckpoint skill and its field reference |
  | `log_one_line`  | the digest, read by a session that never saw the log | the one-line request                                                  |
  | `log_rules`     | the digest                                           | the capture steps and field reference                                 |

  The `rules` requests ask for a checkpoint, which is validated with the CLI.

- **Answer key.** From the digest, Opus lists up to 40 facts a continuation needs (instructions,
  decisions and their reasons, side effects with identifiers, open items, things ruled out), each
  with a verbatim quote and a log line, and up to 8 instructions the user gave for a _different_
  thread. Software checks each quote against the digest and drops a fact whose quote is not there.
  A fact is _before a compaction_ when its line precedes the session's last compaction. The eight
  keys hold 284 facts: 179 before a compaction, 33 after one, and 72 from sessions that never
  compacted.

## Measures

- **Coverage.** Opus grades whether a reader of the handoff alone would know each fact: yes, partial
  (counted as half), no, or contradicts.
- **Accuracy.** Opus picks each handoff's ten most consequential claims and checks each against the
  digest: supported, contradicted (the digest says otherwise, or the claim was true once and later
  changed), or not found. The four handoffs are labelled A to D in an order rotated by thread.
- **Use.** Opus writes twelve questions per thread from the key. A new session receives a handoff the
  way a user would paste it, and answers from it, saying "not in the handoff" when it does not say.
  Readers: Claude Opus 5.5, Fable 5.2, Sonnet 5.5, and Haiku 5.5. Sonnet marks each answer correct,
  partial (half), abstained, or wrong.
- **Cost.** A handoff from the digest reports its own cost. A forked session reports the cumulative
  cost of the session it forks, so a live handoff's cost is estimated from its token counts at the
  rates the digest runs imply (`run.py` `own_cost`), read without a warm cache.

## Hypotheses

Written before the first three threads (T1 to T3) ran:

1. For a thread that lies wholly before the compaction, the live handoffs carry under 60% of the
   key's facts and the log handoffs over 85%.
2. For a thread that spans the compaction, the live handoffs carry at least 80% of the facts from
   after it and under 60% of those from before it.
3. Within the same source, the capture rules add fewer than 10 points of coverage over the one-line
   request.
4. A log handoff costs under a third of the first live handoff.

Written after those three threads and before the other five (T4 to T8):

5. In every thread from a compacted session, each log handoff carries more of the facts from before
   the compaction than the live handoff with the same request, by at least 20 points.
6. Audited against the digest, the live handoffs of compacted sessions contain more contradicted
   claims than the log handoffs.
7. A new session answers more questions from a log handoff than from a live one, with every reader,
   and the order of the four handoffs is the same for all four readers.
8. Wrong answers are no more frequent with Haiku than with Opus by more than one question in twelve.

## Results

Every table is printed by `python3 report.py` from [`results.json`](results.json).

### Coverage of the answer key

| Facts in the key                                    | `live_one_line` | `live_rules` | `log_one_line` | `log_rules` |
| --------------------------------------------------- | --------------: | -----------: | -------------: | ----------: |
| Before a compaction (179 facts, 6 threads)          |             37% |          39% |            84% |         75% |
| After the last compaction (33 facts, 5 threads)     |             71% |          65% |            68% |         67% |
| Sessions that never compacted (72 facts, 2 threads) |             74% |          80% |            86% |         78% |

Per thread, before the last compaction and after it:

| Thread | Compactions | Context | Facts (before + after) | `live_one_line` | `live_rules` | `log_one_line` | `log_rules` |
| ------ | ----------: | ------: | ---------------------: | --------------: | -----------: | -------------: | ----------: |
| T1     |           1 |    627K |                 32 + 1 |       28% \| 0% |    33% \| 0% |      89% \| 0% |   78% \| 0% |
| T2     |           1 |    627K |                21 + 14 |      33% \| 64% |   31% \| 61% |     74% \| 57% |  60% \| 75% |
| T3     |           1 |    530K |                 31 + 8 |      48% \| 94% |   48% \| 69% |     92% \| 88% |  84% \| 44% |
| T4     |           1 |    584K |                 27 + 9 |      50% \| 72% |   61% \| 72% |     80% \| 78% |  89% \| 78% |
| T5     |           1 |    451K |                 35 + 1 |      60% \| 50% |  56% \| 100% |     84% \| 50% | 76% \| 100% |
| T6     |           4 |    216K |                 33 + 0 |              2% |           5% |            83% |         61% |
| T7     |           0 |    958K |                 0 + 38 |             82% |          87% |            96% |         93% |
| T8     |           0 |    928K |                 0 + 34 |             65% |          72% |            75% |         60% |

T1 and T2 are two threads of one session.

### Accuracy of each handoff's ten most consequential claims

| Verdict against the digest | `live_one_line` | `live_rules` | `log_one_line` | `log_rules` |
| -------------------------- | --------------: | -----------: | -------------: | ----------: |
| Supported                  |              54 |           64 |             77 |          78 |
| Contradicted               |              10 |            9 |              2 |           0 |
| Not found                  |              12 |            7 |              1 |           2 |
| Claims checked             |              76 |           80 |             80 |          80 |

T6's `live_one_line` handoff is 1,281 characters long and the auditor found 6 claims in it, so that
column has 76. In the six
threads from compacted sessions the contradicted counts are 7, 9, 2, and 0.

Instructions the user gave for a different thread were presented as applying to the thread 5, 4, 6,
and 3 times. Seven of eight `live_rules` checkpoints and seven of eight `log_rules` checkpoints
passed validation.

### Questions a new session answered from the handoff

Right answers (correct, plus half of each partial) and wrong answers. The rest were abstentions.

Six threads from sessions that compacted, 72 questions per cell:

| Reader     | `live_one_line` | `live_rules` | `log_one_line` |   `log_rules` |
| ---------- | --------------: | -----------: | -------------: | ------------: |
| Opus 5.5   |   29.5, 2 wrong |  32, 1 wrong |    56, 2 wrong |   54, 2 wrong |
| Fable 5.2  |     29, 1 wrong |  30, 2 wrong |    57, 1 wrong | 52.5, 2 wrong |
| Sonnet 5.5 |   27.5, 0 wrong |  30, 2 wrong |    55, 2 wrong |   56, 0 wrong |
| Haiku 5.5  |     28, 2 wrong |  28, 7 wrong |    56, 1 wrong |   54, 3 wrong |

Two threads from sessions that never compacted, 24 questions per cell: every reader scored 16.5 to
21 from every handoff, with one wrong answer in the sixteen cells.

### Cost of writing a handoff

| Handoff         | Cost per handoff                                                                  |
| --------------- | --------------------------------------------------------------------------------- |
| `log_one_line`  | $1.18 to $2.38 for digests of 138,000 to 286,000 tokens; $4.47 for 550,000 tokens |
| `log_rules`     | $1.44 to $2.49; $4.59 for 550,000 tokens                                          |
| `live_one_line` | $1.73 to $7.37, estimated, in proportion to the context the session held          |
| `live_rules`    | $1.62 to $7.34, estimated                                                         |

A one-line handoff from the log is 5,700 to 11,700 characters; a `log_rules` checkpoint is 13,000 to
30,000.

### Cheaper writers

For T1 and T3, [`extract.py`](extract.py) wrote the handoff from the digest with Haiku and with
Sonnet. Its request adds one sentence to the one-line request: "Where something was decided and later
changed, give what holds now." Share of the whole key carried:

| Thread | Haiku from the digest | Sonnet from the digest | Opus from the digest | The live Opus session |
| ------ | --------------------: | ---------------------: | -------------------: | --------------------: |
| T1     |                   73% |                    82% |                  86% |                   27% |
| T3     |                   71% |                    82% |                  91% |                   58% |

The Haiku handoffs cost about $0.25 each and the Sonnet handoffs about $1.00. Those two figures are
from the runs' reported costs and are not in `results.json`.

### Side effects recorded with no model

[`capture_session.py`](capture_session.py) builds a checkpoint from a log with no model: each user
message word for word as an instruction, and each side-effecting call (a push, a pull request or
issue created, a merge, a publish, a deployment, a write through an MCP tool, or a command the
project declares) as an operation with its `call` and the status its result showed. A call with no
result is `uncertain`. Run over 152 real session logs ([`results-converter.json`](results-converter.json)):
every document passed validation, the median document was 7.4 KB, 80 held at least one side-effecting
call (1,964 operations, 74 uncertain, 41 failed), and none matched a credential pattern after
redaction.

## Findings

1. **A session's own handoff loses most of what preceded a compaction.** The live handoffs carried
   37% and 39% of those facts and the log handoffs 84% and 75%. Compared request for request, the log
   handoff carried 20 to 82 points more in every one of the six threads (hypothesis 5 holds). In the
   session that had compacted four times, the live handoffs carried 2% and 5%.
2. **The loss comes from compaction, not from length.** For facts after the last compaction the four
   handoffs were level (65% to 71%). The two sessions that never compacted held over 900,000 tokens,
   and their own handoffs carried 74% and 80% against 86% and 78% from the log.
3. **Live handoffs state superseded decisions as current.** The digest contradicted 19 of 156 claims
   checked in the live handoffs and 2 of 160 in the log handoffs (hypothesis 6 holds: 16 against 2 in
   the compacted sessions).
4. **The capture rules did not help.** From the live session they added 2 points before a compaction;
   from the log they cost 9 (hypothesis 3 holds: under 10 points, in either direction).
5. **A new session could use a log handoff about twice as well, whatever model read it.** Readers
   scored 27.5 to 32 of 72 from live handoffs and 52.5 to 57 from log handoffs. Hypothesis 7 holds in
   its first part; the order of the two log handoffs differs for Sonnet. Haiku gave 7 wrong answers
   from the live checkpoints against Opus's 1, which is the limit hypothesis 8 allows; in the other
   cells Haiku was within one answer of Opus.
6. **Hypotheses 1, 2, and 4 hold in part.** For the thread that lay before the compaction (T1), the
   live handoffs carried 28% and 33% and the one-line log handoff 89%, but the `log_rules` handoff
   carried 78%, under the 85% predicted. For the threads that spanned it (T2, T3), the live handoffs
   carried under 60% from before it as predicted, and 61% to 94% from after it, under the 80%
   predicted in three of four cells. A log handoff cost about half the estimated cost of a cold live
   handoff, not under a third.
7. **A smaller model writing from the log beat the session's own summary.** Haiku from the digest
   carried 73% and 71%; the live Opus session carried 27% and 58%.

## Limits

- One person's sessions, in one runtime, with models from one vendor writing, reading, and grading.
- The key and the audit are drawn from the same digest the log handoffs are written from, which
  favors the log handoffs. The cases where the live session still has the work bound that advantage:
  for facts after a compaction the log scored 3 points lower to 2 higher than the live session with
  the same request, and in the sessions that never compacted 2 lower to 12 higher.
- Models wrote the keys, graded coverage, audited claims, and marked answers. No person graded them.
- The use measure is question answering, not a session continuing the work.
- Costs of the live handoffs are estimates.
- The cheaper writers ran on two threads.

## What is published

`results.json` holds counts and scores per thread: no session identifier, topic, fact, question, or
handoff text. The sessions, digests, keys, handoffs, questions, answers, and converted documents are
real working material and stay local in `private/`.

## Method details

- **Isolation.** Every model call runs through [`../isolated.sh`](../isolated.sh) from `OCP_WORK`, a
  directory with no instruction file in any ancestor; `run.py` refuses to start an agent otherwise.
  Claude Code loads instruction files from the ancestors of its working directory whatever its
  configuration directory is.
- **Live handoffs.** The session's log is copied into the isolated configuration's project directory
  for `OCP_WORK` and resumed with `--resume` and `--fork-session`, with the tools disallowed. The fork
  starts from the session's context as it stood at its end.
- **Redaction.** `session_digest.py` and `capture_session.py` replace credentials with `[redacted]`
  in what they write: user and assistant text, tool results, and the arguments of tool calls. A PEM
  block goes whole, and so does a quoted value under a name such as `password`. The recorded runs read
  digests with less redaction: none in tool-call arguments, and fewer forms of credential elsewhere.
  For the four sessions whose logs remain, the digest written now differs from the recorded one in 9
  of 17,426 lines, all of them tool calls, and every quote in their answer keys is in both.
- **Versions.** Claude Code 2.1.337.

## Running it on your own sessions

```sh
python3 inventory.py                                   # private/inventory.json: local sessions over 3 MB
export OCP_WORK=/a/directory/outside/your/home
../isolated.sh python3 run.py digest SESSION_ID_PREFIX
../isolated.sh python3 run.py threads SESSION_ID_PREFIX
../isolated.sh python3 run.py all SESSION_ID_PREFIX THREAD_NUMBER
../isolated.sh python3 run.py dest SESSION_ID_PREFIX THREAD_NUMBER opus|fable|sonnet|haiku
python3 report.py export && python3 report.py          # needs private/threads.json
```

To pull a thread out of a session for real use: `python3 extract.py "the topic"` in the session's
project directory, or `--no-model` for the side-effect list and your own messages alone.
