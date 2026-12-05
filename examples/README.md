# Examples

Each directory holds a complete checkpoint from a different domain and a short explanation of
what it demonstrates. Each checkpoint has a Markdown `summary` for the narrative and a structured
core for instructions, external content, operations, stop conditions, and preconditions. CI validates every `checkpoint.json` against the schema and the semantic
rules. Each example has a matching behavioral scenario in [`tests/scenarios/`](../tests/scenarios/)
that describes how a destination should continue it.

| Example                                       | Demonstrates                                                                                                                                                                                                  |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Financial analysis](financial-analysis/)     | Verified findings and hypotheses kept apart in the summary, a stale figure guarded by a precondition, a resource the source could not read, omissions for size and sensitivity.                               |
| [Business operations](business-operations/)   | A saved, unpublished draft recorded as a resource, partial completion across nine stores, a pending manager approval with an expiry, a pending request for input.                                             |
| [Customer support](customer-support/)         | A pending refund approval, a customer email that claims approval and is recorded as external content, a non-idempotent action with its `call`, a stop condition lifted by an approval, an unsent reply draft. |
| [Software development](software-development/) | A compacted checkpoint with a parent, an uncertain `git push`, a branch base that has moved, a ruled-out approach, an issue comment recorded as external content, a reference to the ACP session.             |

All names, systems, and figures are fictional.
