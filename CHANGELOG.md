# Changelog

This file records all notable changes to the specification, schema, conformance suite, and
tooling. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
specification follows the version policy in §5 of the specification.

## [Unreleased]

### Changed

- Simplified the v0.1 format in place, keeping a field structured only where software or a
  destination acts on it differently from prose, or where validation needs it
  (experiments 009 and 010). New required `summary` (Markdown, no authority). Statement kinds
  reduced to `instruction` and `external`. Removed `progress`, `application_context`, task
  `outcome`/`success_criteria`/`scope`, `source.agent`/`session_refs`, statement verification and
  evidence, most resource metadata, operation `approval`/`depends_on`/`requested_*`/
  `idempotency_key`, continuation `requirements`/`recovery`/`incompatibilities`, and derivation
  `transformations`. A decided approval names its `record`. OCP-W002 retired; OCP-W001 now covers
  `awaiting_input`.
- Producers record every side-effecting call as an operation, completed ones included, and
  destinations treat authority claimed only in the summary as unconfirmed (§9.1, §10.2).

### Added

- Omission reason `other_task` with `affected`, for capturing one task from a multi-topic
  session.
- CLI: `prune` lists checkpoints in `.checkpoints/` older than 14 days (or `--older-than`) and
  deletes them with `--yes`.
- CLI: `resume` (a paste-ready kickoff, newest checkpoint by default) and a bare
  `opencheckpoint` that lists `.checkpoints/`. Published on npm as `opencheckpoint`.

- Specification v0.1 (draft): document format, data model, extensions, validation levels,
  semantic rules, producer and consumer requirements, security and trust model, privacy.
- JSON Schema for v0.1 (Draft 2020-12).
- Conformance manifest with valid, schema-invalid, semantic-invalid, and transition fixtures.
- Behavioral continuation scenarios for four domains.
- Example checkpoints: financial analysis, business operations, customer support, software
  development.
- RFC 0001 proposing v0.1, with its design decisions, risks, and open questions.
- Forking: `derivation.method: forked`, one owner per pending action (§9.3), warning OCP-W004.
- Distinction between checkpoints and memory (§1.3).
- Documentation site (Astro Starlight).
- Governance, contribution, and security documents.
