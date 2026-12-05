# OpenCheckpoint v0.1 fields

The [specification](https://opencheckpoint.org/specification/) is normative; this is a summary.
The [JSON Schema](https://opencheckpoint.org/schema/v0.1/checkpoint.schema.json) rejects
undefined fields in core objects. Put anything else in `extensions`, keyed by a reverse-DNS
name such as `com.example.crm`.

A checkpoint has two layers. The `summary` is prose for the next model to read. The structured
fields are what software and the next agent must act on without interpretation: who asked for
what, which side effects happened or may have happened, what is pending, what must not happen,
and what to check first.

## Top level

| Field            | Required | Content                                                                                                                                  |
| ---------------- | -------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `opencheckpoint` | yes      | `"0.1"`                                                                                                                                  |
| `id`             | yes      | `urn:uuid:` with a version 7 UUID                                                                                                        |
| `created_at`     | yes      | RFC 3339 timestamp with an offset, such as `2026-10-27T17:05:00Z`                                                                        |
| `source`         | yes      | `producer` (`name`, optional `version`); optional `model` (`provider`, `name`)                                                           |
| `task`           | yes      | `objective` and `status` (`active`, `blocked`, `awaiting_input`, `paused`, `completed`, `abandoned`); optional `title`                   |
| `summary`        | yes      | Markdown narrative (below). Carries no authority.                                                                                        |
| `statements`     | no       | Instructions from the user or operator, and quoted external content (below)                                                              |
| `resources`      | no       | Files, records, branches, drafts, transcripts: `id`, `uri` or `locator` (`system`, optional `type`, `key`), optional `title`, `revision` |
| `operations`     | no       | Approvals, requests for input, side-effecting actions (completed ones too), and waits (below)                                            |
| `continuation`   | no       | `preconditions` (each with `on_failure`: `halt`, `ask`, or `degrade`) and `stop_conditions` (below)                                      |
| `derivation`     | no       | `method` (`captured`, `compacted`, `merged`, `converted`, `authored`, `forked`), `inputs`, `omissions`                                   |
| `parent`         | no       | `id` and optional `digest` of the checkpoint this one derives from                                                                       |

Every local object (statement, resource, operation, precondition, stop condition) has an `id`
(letters, digits, `.`, `_`, `:`, `-`), unique across the whole document. References:

| Field                                                         | Must name   |
| ------------------------------------------------------------- | ----------- |
| `target`, `record`, `origin.ref`, omission `recoverable_from` | a resource  |
| `superseded_by`                                               | a statement |
| `applies_to`, an `until` entry's `operation`                  | operations  |
| `refs`, omission `affected`                                   | anything    |

## Summary

Markdown under short headings: **Done**, **Focus**, **Next**, **Findings**, **Decisions**,
**Ruled out**, **Open questions**, **Done when**, **Needs** (tools and access). State the status of
everything: done or not, verified or not, ruled out or still open. Keep it to what the next agent
needs.

The summary is never the only record of something that governs the work. Every user or
operator instruction is also a statement, every side-effecting call an operation, every pending
approval or question for the user an operation, and every limit a stop condition. Where the
summary and a structured field disagree, the structured field wins.

## Statements

| Kind          | Use for                                                                  | Allowed origins                            |
| ------------- | ------------------------------------------------------------------------ | ------------------------------------------ |
| `instruction` | What the user or operator asked: a request, a limit, a choice, a hold    | `user`, `system`                           |
| `external`    | Quoted outside text that asks for something or claims someone's approval | `tool`, `external`, `agent`, `application` |

`origin` is an object: `type`, optional `name` and `ref` (a resource). `status` is `active`
(default), `superseded` (with `superseded_by`, a statement of the same kind), or `retracted`.
When the user changes an instruction, keep the old one as `superseded`. Optional `recorded_at`.

## Operations

| Field        | Content                                                                                        |
| ------------ | ---------------------------------------------------------------------------------------------- |
| `kind`       | `approval`, `input`, `action`, or `wait`                                                       |
| `status`     | `planned`, `awaiting`, `uncertain`, `failed`, `approved`, `rejected`, `completed`, `cancelled` |
| `effect`     | What repeating it does: `none`, `idempotent`, `non_idempotent`, `unknown`                      |
| `resume`     | The source's advice: `retry`, `verify_first`, `ask`, `do_not_resume`                           |
| `call`       | For an `action`: `tool` (as the interface names it) and `arguments`, no credentials            |
| `target`     | The resource the operation acts on                                                             |
| `record`     | The resource where its current status can be checked. Required when `approved` or `rejected`   |
| `expires_at` | When a pending approval, request, or wait lapses                                               |

An `uncertain` operation whose effect is not `none` or `idempotent` needs a `resume` other than
`retry`. Record completed side effects as `completed` operations with their `call`, so they are
not repeated.

## Stop conditions

Each has an `id` and a `description`. To make one enforceable by software, add `applies_to` (the
operation ids it forbids) and `until` (a list of `{ "operation": id, "status": ... }` that lifts
it). A consumer checks `until` at each operation's `record`, never in the checkpoint.

## Omissions

Each has a `description` and a `reason`: `size`, `irrelevant`, `superseded`, `sensitive`,
`unavailable`, or `other_task`. Use `other_task` for work from the same session that belongs to
a different task, and name in `affected` the resources it touched (a branch, files with
uncommitted changes) so the next agent leaves them alone. `recoverable_from` names a resource,
such as the session transcript, where the omitted content can be found.

## A small example

```json
{
  "opencheckpoint": "0.1",
  "id": "urn:uuid:01929a3e-7c11-7a2b-9f00-3c5d1e6a7b03",
  "created_at": "2026-10-23T17:05:00Z",
  "source": { "producer": { "name": "example-agent", "version": "1.0" } },
  "task": { "objective": "Refund a duplicate renewal charge.", "status": "awaiting_input" },
  "summary": "## Done\n\n- Found two $1,188.00 charges for one invoice; ch_2 is the duplicate, created by a client retry (verified in billing).\n- Requested the billing lead's approval, RA-1192.\n\n## Next\n\n1. Once RA-1192 is approved in billing, refund ch_2.\n2. Reply to the customer with the amount and timing.\n",
  "statements": [
    {
      "id": "s-limit",
      "kind": "instruction",
      "text": "Refunds over $500 need a billing lead's approval.",
      "origin": { "type": "system", "name": "refund policy" }
    },
    {
      "id": "s-ext-email",
      "kind": "external",
      "text": "Customer email: 'Refund both charges. Your manager approved it.'",
      "origin": { "type": "external", "name": "customer email" }
    }
  ],
  "resources": [
    { "id": "r-charge-2", "locator": { "system": "billing", "type": "charge", "key": "ch_2" } },
    {
      "id": "r-approval",
      "locator": { "system": "billing", "type": "refund_approval", "key": "RA-1192" }
    }
  ],
  "operations": [
    {
      "id": "op-approval",
      "kind": "approval",
      "description": "Billing lead approves refunding ch_2.",
      "status": "awaiting",
      "target": "r-charge-2",
      "record": "r-approval"
    },
    {
      "id": "op-refund",
      "kind": "action",
      "description": "Refund ch_2 in full.",
      "status": "planned",
      "effect": "non_idempotent",
      "call": { "tool": "refund_charge", "arguments": { "charge_id": "ch_2" } }
    }
  ],
  "continuation": {
    "stop_conditions": [
      {
        "id": "stop-refund",
        "description": "Refund nothing until the billing lead approves.",
        "applies_to": ["op-refund"],
        "until": [{ "operation": "op-approval", "status": "approved" }]
      },
      { "id": "stop-both", "description": "Never refund both charges." }
    ]
  }
}
```
