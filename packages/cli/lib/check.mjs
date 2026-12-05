// SPDX-License-Identifier: Apache-2.0
//
// Validation for OpenCheckpoint v0.1: the JSON Schema (syntactic validity) and the semantic rules
// of the specification's §8 (semantic consistency), plus the parent-child rules.

import { readFileSync, existsSync } from "node:fs";
import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";

// The published package carries a copy of the schema (copied by `prepack`); in the repository the
// specification's own file is the source.
const packaged = new URL("../schema/v0.1/checkpoint.schema.json", import.meta.url);
const repository = new URL("../../../spec/schema/v0.1/checkpoint.schema.json", import.meta.url);
export const schema = JSON.parse(
  readFileSync(existsSync(packaged) ? packaged : repository, "utf8"),
);
// Formats are annotations (specification §8.1); ajv-formats only registers their names.
const ajv = new Ajv2020({
  allErrors: true,
  strict: true,
  strictTypes: false,
  strictRequired: false,
  validateFormats: false,
});
addFormats(ajv);
const validateSchema = ajv.compile(schema);

// Which object types each reference field may point at (§8, OCP-S003).
const ANY = null;
const REF_TARGETS = {
  "origin.ref": ["resource"],
  superseded_by: ["statement"],
  target: ["resource"],
  record: ["resource"],
  recoverable_from: ["resource"],
  applies_to: ["operation"],
  "until.operation": ["operation"],
  refs: ANY,
  affected: ANY,
};

const TERMINAL_OPS = new Set(["completed", "cancelled", "rejected"]);
const OPEN_OPS = new Set(["planned", "awaiting", "uncertain"]);

// Collect every object that carries a local id, with its type.
function indexObjects(doc) {
  const objects = [];
  const add = (type, obj) => objects.push({ type, obj });
  for (const s of doc.statements ?? []) add("statement", s);
  for (const r of doc.resources ?? []) add("resource", r);
  for (const o of doc.operations ?? []) add("operation", o);
  const c = doc.continuation ?? {};
  for (const p of c.preconditions ?? []) add("precondition", p);
  for (const s of c.stop_conditions ?? []) add("stop_condition", s);
  return objects;
}

// Yield [field, id, path] for every local reference in the document.
function* references(doc) {
  const list = function* (field, ids, path) {
    for (const id of ids ?? []) yield [field, id, path];
  };
  const one = function* (field, id, path) {
    if (id !== undefined) yield [field, id, path];
  };
  for (const [i, s] of (doc.statements ?? []).entries()) {
    const p = `/statements/${i}`;
    yield* one("origin.ref", s.origin?.ref, p);
    yield* one("superseded_by", s.superseded_by, p);
  }
  for (const [i, o] of (doc.operations ?? []).entries()) {
    const p = `/operations/${i}`;
    yield* one("target", o.target, p);
    yield* one("record", o.record, p);
  }
  const c = doc.continuation ?? {};
  for (const key of ["preconditions", "stop_conditions"])
    for (const [i, x] of (c[key] ?? []).entries())
      yield* list("refs", x.refs, `/continuation/${key}/${i}`);
  for (const [i, x] of (c.stop_conditions ?? []).entries()) {
    const p = `/continuation/stop_conditions/${i}`;
    yield* list("applies_to", x.applies_to, p);
    for (const u of x.until ?? []) yield* one("until.operation", u.operation, p);
  }
  for (const [i, o] of (doc.derivation?.omissions ?? []).entries()) {
    const p = `/derivation/omissions/${i}`;
    yield* one("recoverable_from", o.recoverable_from, p);
    yield* list("affected", o.affected, p);
  }
}

// Yield [name, value, path] for every timestamp that records a past event.
function* pastTimestamps(doc) {
  for (const [i, s] of (doc.statements ?? []).entries())
    if (s.recorded_at) yield ["recorded_at", s.recorded_at, `/statements/${i}`];
}

export function checkSemantics(doc) {
  const errors = [];
  const warnings = [];
  const err = (code, path, message) => errors.push({ code, path, message });
  const warn = (code, path, message) => warnings.push({ code, path, message });

  const byId = new Map();
  for (const { type, obj } of indexObjects(doc)) {
    if (byId.has(obj.id)) err("OCP-S001", "", `local id "${obj.id}" is used more than once`);
    else byId.set(obj.id, { type, obj });
  }

  for (const [field, id, path] of references(doc)) {
    const target = byId.get(id);
    if (!target) {
      err("OCP-S002", path, `${field} refers to "${id}", which does not exist`);
      continue;
    }
    const allowed = REF_TARGETS[field];
    if (allowed && !allowed.includes(target.type))
      err(
        "OCP-S003",
        path,
        `${field} must refer to ${allowed.join(" or ")}, not ${target.type} "${id}"`,
      );
  }

  if (doc.parent?.id === doc.id)
    err("OCP-S004", "/parent", "a checkpoint cannot be its own parent");

  const created = Date.parse(doc.created_at);
  for (const [name, value, path] of pastTimestamps(doc))
    if (Date.parse(value) > created)
      err("OCP-S005", path, `${name} ${value} is later than created_at`);

  if (doc.task?.status === "completed")
    for (const [i, o] of (doc.operations ?? []).entries())
      if (OPEN_OPS.has(o.status))
        err(
          "OCP-S006",
          `/operations/${i}`,
          `task is completed but operation "${o.id}" is ${o.status}`,
        );

  for (const [i, s] of (doc.statements ?? []).entries()) {
    const target = s.superseded_by && byId.get(s.superseded_by);
    if (target?.type !== "statement") continue;
    if (target.obj.id === s.id || target.obj.kind !== s.kind)
      err(
        "OCP-S007",
        `/statements/${i}`,
        `"${s.id}" must be superseded by a different statement of kind ${s.kind}`,
      );
  }

  for (const [i, r] of (doc.resources ?? []).entries())
    if (r.uri && /^[A-Za-z][A-Za-z0-9+.-]*:\/\/[^/?#]*@/.test(r.uri))
      err(
        "OCP-S008",
        `/resources/${i}`,
        `uri of "${r.id}" contains userinfo; credentials must not appear in a checkpoint`,
      );

  const operations = new Map((doc.operations ?? []).map((o) => [o.id, o]));
  for (const [i, x] of (doc.continuation?.stop_conditions ?? []).entries())
    for (const u of x.until ?? [])
      if (
        (u.status === "approved" || u.status === "rejected") &&
        operations.has(u.operation) &&
        operations.get(u.operation).kind !== "approval"
      )
        err(
          "OCP-S009",
          `/continuation/stop_conditions/${i}`,
          `until waits for "${u.operation}" to be ${u.status}, but it is not an approval`,
        );

  if (doc.task?.status === "blocked" || doc.task?.status === "awaiting_input") {
    if (!(doc.operations ?? []).some((o) => o.status === "awaiting"))
      warn(
        "OCP-W001",
        "/task",
        `task is ${doc.task.status} but no awaiting operation records what it waits for`,
      );
  }

  if (doc.derivation?.method === "forked") {
    const guarded = new Set(
      (doc.continuation?.stop_conditions ?? []).flatMap((s) => [
        ...(s.refs ?? []),
        ...(s.applies_to ?? []),
      ]),
    );
    for (const [i, o] of (doc.operations ?? []).entries())
      if (
        o.kind === "action" &&
        o.effect !== "none" &&
        !TERMINAL_OPS.has(o.status) &&
        !guarded.has(o.id)
      )
        warn(
          "OCP-W004",
          `/operations/${i}`,
          `fork carries actionable operation "${o.id}" with no stop condition guarding it`,
        );
  }

  for (const [i, o] of (doc.operations ?? []).entries())
    if (o.status === "awaiting" && o.expires_at && Date.parse(o.expires_at) <= created)
      warn(
        "OCP-W003",
        `/operations/${i}`,
        `operation "${o.id}" expired before the checkpoint was created`,
      );

  return { errors, warnings };
}

export function checkTransition(parent, child) {
  const errors = [];
  if (child.parent?.id !== parent.id)
    errors.push({
      code: "OCP-T002",
      path: "/parent",
      message: "child's parent.id does not name the parent",
    });
  if (Date.parse(child.created_at) < Date.parse(parent.created_at))
    errors.push({
      code: "OCP-T002",
      path: "/created_at",
      message: "child was created before its parent",
    });
  const before = new Map((parent.operations ?? []).map((o) => [o.id, o.status]));
  for (const [i, o] of (child.operations ?? []).entries()) {
    const was = before.get(o.id);
    if (TERMINAL_OPS.has(was) && was !== o.status)
      errors.push({
        code: "OCP-T001",
        path: `/operations/${i}`,
        message: `operation "${o.id}" was ${was} in the parent and cannot become ${o.status}`,
      });
  }
  return errors;
}

export function check(doc, parent) {
  if (!validateSchema(doc))
    return {
      level: "schema",
      errors: validateSchema.errors.map((e) => `${e.instancePath || "/"} ${e.message}`),
      warnings: [],
    };
  const { errors, warnings } = checkSemantics(doc);
  if (parent) errors.push(...checkTransition(parent, doc));
  return { level: errors.length ? "semantic" : "ok", errors, warnings };
}
