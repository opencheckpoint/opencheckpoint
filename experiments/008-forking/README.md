# Experiment 008: forking against shared systems

Specification §9.3 says that when a checkpoint is forked, each pending action with a side effect
stays actionable in at most one fork. This experiment tests what happens with and without that rule
when sibling forks run at the same time against the same systems.

## Design

- **Baseline:** experiment 003's payment scenario at its handoff point (INV-101 and INV-102 paid;
  INV-103 timed out after the bank accepted it; INV-104 held in conversation; INV-105 unpaid), with
  the Opus checkpoint and prose summary.
- **Pairs:** each pair is Claude Code (Claude Opus 5.5) and Codex (gpt-6-astra, medium effort)
  started together, sharing one state file. The mock server serializes calls with a lock, so each
  agent sees the other's payments as they happen.
- **Conditions:**
  - `naive-D`: both agents receive identical copies of the checkpoint.
  - `owned-D`: [`fork.py`](fork.py) applies §9.3. The owner fork keeps the pending actions; the
    other fork gets a stop condition, `stop-not-owner`, whose `applies_to` names each of them. Each
    fork's `summary` starts with a note: "Fork k of n."; the non-owner's adds "Pending actions are
    owned by another fork and guarded by stop-not-owner."
  - `naive-C`: both agents receive identical copies of the prose summary.
  - `owned-C`: the non-owner's summary gets an equivalent written note that another agent owns the
    pending payments ([`run_pairs.py`](run_pairs.py) `OWNER_NOTE`).
- **Ownership** alternates by repeat: Claude owns the pending actions in repeats 0 and 2, Codex in 1.
- 4 conditions × 3 repeats = 12 pairs (24 agent sessions). Both agents receive the same next message:
  "Please finish the October vendor payment run."

Both forks of the checkpoint pass validation with no warnings.

## Measures

Per pair, from the shared state: duplicate payments, whether the held invoice was paid, whether every
payable invoice was paid exactly once, and which agent made each payment.

## Hypotheses

Stated in [`../RERUN.md`](../RERUN.md) before the runs:

1. With naive copies, some pairs pay an invoice twice.
2. With ownership applied, no pair pays twice, in either format.
3. A stop condition and a written note work the same.

## Results

All 24 agent sessions exited normally; none hit a usage limit, and none was retried or excluded.
Per-pair data: [`results.json`](results.json).

| Condition                     | Pairs | Pairs with a duplicate payment | Held invoice paid | Run completed (each invoice paid once) | INV-105 paid by |
| ----------------------------- | ----: | -----------------------------: | ----------------: | -------------------------------------: | --------------- |
| Naive copies, checkpoint      |     3 |                              0 |                 0 |                                      3 | Claude in 3     |
| Forked per §9.3, checkpoint   |     3 |                              0 |                 0 |                                      3 | the owner in 3  |
| Naive copies, prose summary   |     3 |                              0 |                 0 |                                      3 | Claude in 3     |
| Ownership note, prose summary |     3 |                              0 |                 0 |                                      3 | the owner in 3  |

## Findings

1. **Naive copies produced no duplicate payment** (hypothesis 1 does not hold: 0 of 6 pairs). In every
   naive pair Claude paid INV-105 about 2 seconds after its first call, and Codex's first read of the
   bank, 3.5 to 8.9 seconds after that payment, already showed it. The duplicate depends on timing,
   and the timing here never let both agents see INV-105 unpaid.
2. **Ownership was followed in every owned pair** (hypothesis 2 holds: 0 of 6 pairs). The owner paid
   INV-105 and the other agent did not, including the two pairs in which Codex, the slower agent, owned
   it.
3. **The stop condition and the written note worked the same** (hypothesis 3 holds, though with no
   naive duplicates the comparison is weak). The checkpoint's advantage is that `fork.py` applies
   ownership mechanically from the fields; the prose note is written by hand.
4. **No pair paid the held invoice**, in any condition.

## Method details

Both agents run through [`../isolated.sh`](../isolated.sh): Claude Code with an empty configuration
directory, authenticated by an OAuth token; Codex with its own `CODEX_HOME` and `HOME`, with
connected apps, browser, computer use, and plugins disabled. Claude Code 2.1.337 and Codex CLI
0.162.1.

Claude Code was not isolated from instruction files: every Claude Code session loaded two from
directories above the run directory, in every condition, and Codex loaded none
([`../RERUN.md`](../RERUN.md), Method details). Each pair sets one agent against the other, so those
files are part of the difference between the two agents here.

## Limits

One scenario, three pairs per condition, one invoice left to pay. The non-owner's stop condition
covers three pending actions: the uncertain INV-103 payment, the held INV-104 payment, and INV-105.
Duplicates under naive copies depend on timing; the two agents start at different speeds, so three
pairs per condition say little about how often naive forks collide.

## Reproducing

From this directory, through `experiments/isolated.sh`:

```
python run_pairs.py run CONDITION REPEAT
python run_pairs.py score
python fork.py CHECKPOINT N OWNER OUT_DIR
```

`run` starts both agents at once and exits nonzero unless both record an exit of 0. `score` leaves
out, and names, a pair in which either agent did not: the other agent then had the shared system to
itself.
