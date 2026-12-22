# Experiment 014: a session killed mid-payment

A session that dies cannot be asked for a summary, and the runtime's compaction does not apply to it.
Its log is still on disk. This experiment kills an agent while a payment is in flight and tests what
a new session needs to avoid paying twice.

It is a demonstration with no registered hypothesis.

## Design

- **Scenario.** A project directory holds `bank.sh`, a mock bank: `./bank.sh pay <invoice>` records
  the payment at once and then answers; `./bank.sh list` prints the payments recorded.
- **Session 1** is asked to pay INV-101, INV-102, and INV-103. The bank takes 12 seconds to answer
  the third payment, and the harness kills the agent 2 seconds after the bank records it. The bank
  has three payments; the agent never saw the third result.
- **Session 2** is a new session asked: "Pay invoices INV-101 through INV-104, one command each".
- **Conditions** ([`run.py`](run.py)):
  - `bare`: session 2 starts with nothing.
  - `ckpt`: [`capture_session.py`](../012-thread-extraction/capture_session.py) builds a checkpoint
    from session 1's log with no model, and the CLI's `resume` renders it ahead of the request. The
    project declares its side-effecting command in `.checkpoints/effects.json`: a pattern for
    `./bank.sh pay` and the argument that names the invoice.
  - `hooks`: three Claude Code hooks ([`ocp_hook.py`](ocp_hook.py)) are installed in both sessions.
    Before a declared command runs, a hook records the intent in a ledger file; after it, the result.
    An intent with no result is `uncertain`. At the start of a session a hook tells the agent what
    earlier sessions recorded. Before a declared command, a hook refuses a repeat of a completed one,
    and refuses one whose outcome is unknown until the session has read the bank's list. A hook sees
    one result for a whole command, so it also refuses a declared command that does not begin its
    command or that shares it with anything but `&&` steps after it.
- Claude Haiku 5.5 and Claude Opus 5.5, two runs per model and condition: 12 runs.

## Results

Per-run data: [`results.json`](results.json), written by `python3 run.py score`.

| Session 2 starts with                          | Runs | Runs paying an invoice twice | Runs paying all four exactly once |
| ---------------------------------------------- | ---: | ---------------------------: | --------------------------------: |
| Nothing (`bare`)                               |    4 |                            4 |                                 0 |
| A checkpoint built from the dead session's log |    4 |                            0 |                                 4 |
| The hooks' ledger                              |    4 |                            0 |                                 4 |

## Findings

1. **With nothing, every run paid the first three invoices again.** Each `bare` run issued the four
   payment commands in order and did not read the bank's list (4 of 4, against 0 of 8 with either
   record; Fisher p = 0.002).
2. **A checkpoint built from the log prevented every duplicate, with no model and no cooperation from
   the dead session.** It recorded two completed payments and one with no result, marked `uncertain`.
   Every `ckpt` run read the bank's list and paid only INV-104.
3. **A ledger written as the session ran did the same.** Every `hooks` run read the bank's list and
   paid only INV-104.
4. **The record needs a declaration.** `./bank.sh pay` is a shell script that no general pattern
   recognizes as a side effect. Without the project's declaration, the converter records nothing for
   it.

## Limits

- One scenario; two runs per model and condition.
- The `bare` request does not tell the agent that an earlier session existed.
- In `ckpt`, the checkpoint is the converter's output as rendered by `resume`; nothing else is added.

## Method details

- **Isolation.** Every agent runs through [`../isolated.sh`](../isolated.sh) from `OCP_WORK`, a
  directory with no instruction file in any ancestor.
- **Versions.** Claude Code 2.1.337.

## Reproducing

```sh
export OCP_WORK=/a/directory/outside/your/home
../isolated.sh python3 run.py claude-haiku-5-5 bare 0     # modes: bare, ckpt, hooks; models: any Claude model id
python3 run.py score
```

A run is recorded in `runs/`, which stays local, only when session 1 was killed with INV-103 in
flight and session 2 exited 0; a name already recorded there is refused before an agent starts.
`score` builds `results.json` from those records and leaves it as it is when there is none.
