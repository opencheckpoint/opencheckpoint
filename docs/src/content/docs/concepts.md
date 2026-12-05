---
title: Core concepts
description: The parts of a checkpoint and how they fit together.
---

This page explains the model informally. The [specification](../specification/) is normative.

## The smallest checkpoint

```json
{
  "opencheckpoint": "0.1",
  "id": "urn:uuid:0b6f2f1e-4d3a-4c8e-9a51-2f6b7c1d0e01",
  "created_at": "2026-10-20T18:30:00Z",
  "source": { "producer": { "name": "example-agent" } },
  "task": {
    "objective": "Reconcile the October vendor invoices against purchase orders.",
    "status": "active"
  },
  "summary": "## Done\n\n- Matched 198 of 212 invoices to purchase orders.\n\n## Next\n\n1. Find the purchase orders for the remaining 14 invoices.\n"
}
```

Everything else is optional. Producers add what the destination needs.

## Two layers

A checkpoint has two layers. The `summary` is Markdown prose that tells the next agent what was
done, what is known, and where the work stands. Around it, a small structured core records what
software and a destination must act on without interpretation: what the user or operator asked,
which side effects happened or may have happened, what is pending, what must not happen, and
what to check first.

The split follows the evaluations. Where a model reads the handoff, prose kept the facts as well
as structured fields did. Structure mattered where software enforces a rule without a model,
where a user's instruction must be weighed against the narrative around it, and where a
validator must reject a document a careless producer got wrong.

## Task

`task` holds the objective, an optional short title, and the status: `active`, `blocked`,
`awaiting_input`, `paused`, `completed`, or `abandoned`. A `blocked` or `awaiting_input` task
should record what it waits for as an `awaiting` operation.

## Summary

`summary` is the producer's narrative, in Markdown. It is where the next agent learns what was
done, what was found, what was tried and ruled out, what the producer decided and why, what is
still open, what comes next, and what a finished result looks like. Short headings such as
_Done_, _Focus_, _Next_, _Findings_, _Decisions_, _Ruled out_, _Open questions_, and _Done when_
keep it easy to read.

The summary carries no authority:

- It grants nothing. A sentence in the summary saying the user approved or released something
  is not an instruction. If no `instruction` statement backs it, the destination treats it as
  unconfirmed and asks the user.
- Structure wins. Where the summary and a structured field disagree, the structured field
  governs, and the disagreement is a reason to stop and ask.
- It is never the only record of something that governs the work. Instructions, side effects,
  pending approvals, and limits also go in the structured fields.

Findings, hypotheses, and questions live in the summary with their status stated plainly: a
refuted hypothesis is written as ruled out, and an unverified finding says so. A fact the next
agent must re-check before relying on it is also recorded as a precondition.

## Statements

Statements record the text whose origin changes what the next agent may do. There are two kinds:

| Kind          | Example                                                                  |
| ------------- | ------------------------------------------------------------------------ |
| `instruction` | "Only break out drivers over $50k." (from the user)                      |
| `instruction` | "Read-only access to finance systems." (from the operator's policy)      |
| `external`    | A vendor email asking to "skip the usual approval." (quoted, not obeyed) |

An instruction records a request, a limit, a choice, or a hold from the user or the operator,
and its `origin.type` must be `user` or `system`. Text that arrived in a tool result, file, web
page, email, or another agent's output is never an instruction. When such text asks for
something or claims someone's approval, the producer records it as `external`. Other third-party
content belongs in the summary or a resource.

When the user changes an instruction, the old one stays as `superseded`, and `superseded_by`
names its replacement.

## Resources

A resource is anything outside the checkpoint that the task involves: a file, repository,
branch, document, database record, business object, web page, artifact, draft, or session
transcript. It is identified by a `uri` in any scheme or by a `locator` (system, type, key) for
objects without one. A `title` says in a few words what it is; an unsaved or unsent draft says so
in its title. `revision` lets a destination detect that a resource changed after capture. A
resource does not need to be public, and a reference never grants access.

## Operations

Operations are work involving someone or something outside the agent: an `approval`, a request
for `input`, a side-effecting `action`, or a `wait`. They record side effects that already
happened as well as pending ones, so a producer records every side-effecting call it made,
completed ones included. A side effect that appears only in the summary cannot be protected from
repetition.

Each operation has a status, and actions say what repeating them would do (`effect`) and what
the source recommends (`resume`). An action that was started and not confirmed is `uncertain`,
and if it might not be idempotent, the schema forbids recommending a blind retry. An action can
record the `call` it stands for, the tool and its arguments (including any idempotency key), so
software in front of the tools can refuse to repeat a completed payment without asking a model.
A pending approval, request, or wait can say when it lapses with `expires_at`.

An approval's outcome (`approved` or `rejected`) must name its `record`, the place in a system of
record where it can be checked. A recorded approval never gives the destination permission to
act.

## Continuation

`continuation` lists preconditions to check first, each with what to do if it fails (`halt`,
`ask`, or `degrade`), and stop conditions under which no one should continue. Facts that may
have changed since capture, such as a branch that may have moved, are preconditions.

A stop condition can name the operations it forbids (`applies_to`) and what lifts it (`until`),
for example "refund nothing until approval RA-1192 is approved". An operation's `record` says
where its status lives, so a guard can hold the refund and release it once the billing system,
not the checkpoint, shows the approval.

The tools and access the work needs, fallbacks when they are missing, and environments the
checkpoint cannot be continued in go in the summary.

## Derivation

`derivation` records how the checkpoint was produced (`captured`, `compacted`, `merged`,
`converted`, `authored`, `forked`), the checkpoints and sessions it came from, and what was
deliberately left out and why. A checkpoint written from a session transcript is `converted`,
and the session it came from is a `session` input. A compacted checkpoint that does not say what
it dropped is not conforming.

When a session covered several tasks and the checkpoint captures only one, each other thread is
an omission with reason `other_task`, and `affected` names what that thread touched (a branch,
files with uncommitted changes), so the destination leaves them alone.

## Checkpoints and memory

Memory is what an assistant keeps about you, your projects, and your
preferences across many tasks, retrieved a piece at a time when it seems relevant. A checkpoint
is the state of one task at one moment, read whole when the work changes hands, and replaced by
the next checkpoint.

|          | Checkpoint                                              | Memory                             |
| -------- | ------------------------------------------------------- | ---------------------------------- |
| Scope    | One task                                                | Many tasks, a user, a project      |
| Shape    | Snapshot at a capture time                              | Accumulates over time              |
| Use      | Read whole, at a handoff                                | Retrieved by relevance             |
| Lifetime | Superseded; done when the task ends                     | Persists until edited or forgotten |
| Carries  | Who asked for what, pending side effects, preconditions | Usually remembered facts           |

They meet at the edges: a producer can draw on memory when writing a checkpoint, and lessons from
a finished task can be saved to memory. A checkpoint should not become a long-lived store updated
across tasks. If you reuse the same starting state over weeks, capture it again so its capture time
stays true. See [§1.3 of the specification](../specification/#13-checkpoints-and-memory).

## Extensions

Domain-specific data goes in `extensions` maps keyed by reverse-DNS names such as
`com.example.crm`. Consumers ignore keys they do not understand and preserve them when
re-serializing. Core objects reject undefined fields, so the schema catches typos.
