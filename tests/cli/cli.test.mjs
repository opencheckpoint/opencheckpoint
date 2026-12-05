// SPDX-License-Identifier: Apache-2.0
//
// Behavior tests for the opencheckpoint CLI, its inspector, and its renderer.

import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import {
  existsSync,
  mkdtempSync,
  mkdirSync,
  readFileSync,
  realpathSync,
  writeFileSync,
  utimesSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { check } from "../../packages/cli/lib/check.mjs";
import { render } from "../../packages/cli/lib/render.mjs";

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const bin = join(root, "packages/cli/bin/opencheckpoint.mjs");
const fixture = (name) => join(root, "tests/fixtures", name);
const load = (name) => JSON.parse(readFileSync(fixture(name), "utf8"));

const run = (args, { cwd = root, input } = {}) =>
  spawnSync(process.execPath, [bin, ...args], { cwd, input, encoding: "utf8" });

function workspace(files) {
  const dir = realpathSync(mkdtempSync(join(tmpdir(), "ocp-cli-")));
  mkdirSync(join(dir, ".checkpoints"));
  files.forEach(([name, doc, mtime]) => {
    const path = join(dir, ".checkpoints", name);
    writeFileSync(path, JSON.stringify(doc));
    utimesSync(path, mtime, mtime);
  });
  return dir;
}

test("bare invocation lists .checkpoints/ newest first", () => {
  const older = { ...load("valid/minimal.json"), task: { objective: "Older", status: "active" } };
  const newer = { ...load("valid/minimal.json"), task: { objective: "Newer", status: "active" } };
  const dir = workspace([
    ["a.ocp.json", older, new Date("2026-01-01")],
    ["b.ocp.json", newer, new Date("2026-02-01")],
  ]);
  const r = run([], { cwd: dir });
  assert.equal(r.status, 0);
  assert.ok(r.stdout.indexOf("b.ocp.json") < r.stdout.indexOf("a.ocp.json"));
  assert.match(r.stdout, /Newer \(active\)/);
});

test("bare invocation with no checkpoints prints usage and exits 2", () => {
  const r = run([], { cwd: mkdtempSync(join(tmpdir(), "ocp-cli-")) });
  assert.equal(r.status, 2);
  assert.match(r.stdout, /Usage:/);
});

test("resume without a file renders the newest checkpoint with its path", () => {
  const older = { ...load("valid/minimal.json"), task: { objective: "Older", status: "active" } };
  const newer = { ...load("valid/minimal.json"), task: { objective: "Newer", status: "active" } };
  const dir = workspace([
    ["a.ocp.json", older, new Date("2026-01-01")],
    ["b.ocp.json", newer, new Date("2026-02-01")],
  ]);
  const r = run(["resume"], { cwd: dir });
  assert.equal(r.status, 0);
  assert.ok(r.stdout.startsWith(`Checkpoint file: ${resolve(dir, ".checkpoints/b.ocp.json")}`));
  assert.match(r.stdout, /Objective: Newer/);
});

test("validate reads standard input", () => {
  const r = run(["validate", "-"], { input: readFileSync(fixture("valid/minimal.json")) });
  assert.equal(r.status, 0);
  assert.equal(r.stdout.trim(), "valid");
});

test("resume from standard input omits the file path", () => {
  const r = run(["resume", "-"], { input: readFileSync(fixture("valid/minimal.json")) });
  assert.equal(r.status, 0);
  assert.ok(r.stdout.startsWith("# Continuing a task"));
});

test("validate --json reports errors and exits 1 for an invalid checkpoint", () => {
  const r = run(["validate", fixture("invalid/missing-summary.json"), "--json"]);
  assert.equal(r.status, 1);
  const result = JSON.parse(r.stdout);
  assert.notEqual(result.level, "ok");
  assert.ok(result.errors.length > 0);
});

test("inspect and render refuse an invalid checkpoint with exit 1", () => {
  for (const command of ["inspect", "render", "resume"]) {
    const r = run([command, fixture("invalid/missing-summary.json")]);
    assert.equal(r.status, 1, command);
    assert.match(r.stderr, /is invalid/);
  }
});

test("an unreadable file and an unknown command exit 2", () => {
  assert.equal(run(["validate", fixture("valid/does-not-exist.json")]).status, 2);
  assert.equal(run(["frobnicate", fixture("valid/minimal.json")]).status, 2);
});

test("inspect --json exposes the structured controls", () => {
  const r = run(["inspect", fixture("valid/call-and-release.json"), "--json"]);
  assert.equal(r.status, 0);
  const result = JSON.parse(r.stdout);
  assert.deepEqual(result.done[0].call, {
    tool: "verify_identity",
    arguments: { ticket_id: "88213" },
  });
  assert.deepEqual(result.stop_conditions[0].until, [
    { operation: "op-approval", status: "approved" },
  ]);
  assert.deepEqual(
    result.open_operations.map((o) => o.id),
    ["op-approval", "op-refund"],
  );
});

test("render carries calls, targets, records, and release conditions", () => {
  const out = run(["render", fixture("valid/call-and-release.json")]).stdout;
  assert.match(out, /call: verify_identity\(\{"ticket_id":"88213"\}\)/);
  assert.match(out, /call: refund_charge\(\{"charge_id":"ch_2"\}\)/);
  assert.match(out, /target: r-charge-2 \(billing charge ch_2\)/);
  assert.match(out, /check status in: r-approval \(billing refund_approval RA-1192\)/);
  assert.match(out, /forbids: op-refund/);
  assert.match(out, /lifted only when: op-approval is approved/);
});

// A destination may receive only the rendered kickoff, so checkpoints whose structured controls
// differ must not render identically.
test("materially different structured controls render differently", () => {
  const base = load("valid/call-and-release.json");
  const variants = [
    (d) => (d.operations[0].call.arguments.ticket_id = "99999"),
    (d) => (d.continuation.stop_conditions[0].until[0].status = "rejected"),
    (d) => (d.continuation.stop_conditions[0].applies_to = ["op-approval"]),
    (d) => (d.operations[2].target = "r-charge-1"),
    (d) => (d.operations[1].record = "r-charge-1"),
    (d) => (d.resources[0].revision = "v2"),
  ];
  const baseline = render(base);
  for (const change of variants) {
    const doc = structuredClone(base);
    change(doc);
    assert.equal(check(doc).level, "ok", change.toString());
    assert.notEqual(render(doc), baseline, change.toString());
  }
});

// A rejected operation appears in neither operation section, so its release condition must carry
// the record where it is checked.
test("a release condition on a terminal operation renders its record", () => {
  const base = structuredClone(load("valid/call-and-release.json"));
  base.operations[1].status = "rejected";
  base.resources.push({
    id: "r-approval-2",
    locator: { system: "billing", type: "refund_approval", key: "RA-2000" },
  });
  const other = structuredClone(base);
  other.operations[1].record = "r-approval-2";
  assert.equal(check(base).level, "ok");
  assert.equal(check(other).level, "ok");
  assert.match(render(base), /check status in: r-approval \(billing refund_approval RA-1192\)/);
  assert.notEqual(render(other), render(base));
});

test("render names the affected resources of other tasks", () => {
  const doc = structuredClone(load("valid/call-and-release.json"));
  doc.derivation = {
    method: "captured",
    omissions: [{ description: "Another refund.", reason: "other_task", affected: ["r-charge-1"] }],
  };
  assert.equal(check(doc).level, "ok");
  assert.match(render(doc), /leave alone: r-charge-1 \(billing charge ch_1\)/);
});

const aged = (objective, daysAgo) => ({
  ...load("valid/minimal.json"),
  created_at: new Date(Date.now() - daysAgo * 86400e3).toISOString().replace(/\.\d+Z$/, "Z"),
  task: { objective, status: "active" },
});

test("prune lists checkpoints older than 14 days and deletes nothing without --yes", () => {
  const dir = workspace([
    ["old.ocp.json", aged("Old", 20), new Date()],
    ["new.ocp.json", aged("New", 3), new Date()],
  ]);
  const r = run(["prune"], { cwd: dir });
  assert.equal(r.status, 0);
  assert.match(r.stdout, /Would delete 1 checkpoint\(s\) older than 14d/);
  assert.match(r.stdout, /old\.ocp\.json {2}Old \(active\), 20 days old/);
  assert.doesNotMatch(r.stdout, /new\.ocp\.json/);
  assert.ok(existsSync(join(dir, ".checkpoints/old.ocp.json")));
});

test("prune --yes deletes only checkpoints older than --older-than, by created_at", () => {
  const dir = workspace([
    ["old.ocp.json", aged("Old", 10), new Date()],
    ["new.ocp.json", aged("New", 3), new Date("2020-01-01")],
  ]);
  const r = run(["prune", "--older-than", "1w", "--yes"], { cwd: dir });
  assert.equal(r.status, 0);
  assert.match(r.stdout, /Deleted 1 checkpoint\(s\) older than 1w/);
  assert.ok(!existsSync(join(dir, ".checkpoints/old.ocp.json")));
  assert.ok(existsSync(join(dir, ".checkpoints/new.ocp.json")));
});

test("prune never deletes a file whose age it cannot read", () => {
  const dir = workspace([["broken.ocp.json", aged("Old", 30), new Date()]]);
  writeFileSync(join(dir, ".checkpoints/broken.ocp.json"), "{ not json");
  const r = run(["prune", "--yes"], { cwd: dir });
  assert.equal(r.status, 0);
  assert.match(
    r.stdout,
    /Not touched \(cannot tell their age\):\n {2}\.checkpoints\/broken\.ocp\.json {2}\(unreadable\)/,
  );
  assert.ok(existsSync(join(dir, ".checkpoints/broken.ocp.json")));
});

test("prune rejects an unreadable age with exit 2", () => {
  const r = run(["prune", "--older-than", "soon"], {
    cwd: mkdtempSync(join(tmpdir(), "ocp-cli-")),
  });
  assert.equal(r.status, 2);
  assert.match(r.stderr, /--older-than takes an age like 14d/);
});

test("prune --yes with --older-than but no age exits 2 and deletes nothing", () => {
  const dir = workspace([["old.ocp.json", aged("Old", 30), new Date()]]);
  const r = run(["prune", "--yes", "--older-than"], { cwd: dir });
  assert.equal(r.status, 2);
  assert.match(r.stderr, /--older-than takes an age like 14d/);
  assert.ok(existsSync(join(dir, ".checkpoints/old.ocp.json")));
});

test("prune never deletes a null document or a non-string created_at", () => {
  const dir = workspace([["numeric.ocp.json", { ...aged("Old", 30), created_at: 0 }, new Date()]]);
  writeFileSync(join(dir, ".checkpoints/null.ocp.json"), "null");
  const r = run(["prune", "--yes"], { cwd: dir });
  assert.equal(r.status, 0);
  assert.match(r.stdout, /null\.ocp\.json {2}\(no created_at\)/);
  assert.match(r.stdout, /numeric\.ocp\.json {2}\(no created_at\)/);
  assert.ok(existsSync(join(dir, ".checkpoints/null.ocp.json")));
  assert.ok(existsSync(join(dir, ".checkpoints/numeric.ocp.json")));
});
