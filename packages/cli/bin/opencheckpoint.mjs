#!/usr/bin/env node
// SPDX-License-Identifier: Apache-2.0

import { readFileSync, readdirSync, statSync, existsSync, unlinkSync } from "node:fs";
import { join, resolve } from "node:path";
import { check } from "../lib/check.mjs";
import { inspect, formatInspection } from "../lib/inspect.mjs";
import { render } from "../lib/render.mjs";

const USAGE = `Usage: opencheckpoint [command] [file] [options]

Commands:
  (none)                                       List the checkpoints in .checkpoints/, newest first.
  resume [file]                                A kickoff to paste into the next session.
  prune [--older-than <age>] [--yes]           Delete checkpoints in .checkpoints/ older than
                                               <age> (default 14d; also h, w). Lists them
                                               without --yes.
  validate <file> [--parent <file>] [--json]   Check the schema and the semantic rules.
  inspect <file> [--json]                      What to deal with before continuing.
  render <file>                                A brief for an AI with no OpenCheckpoint support.

Without a file, resume uses the newest checkpoint in .checkpoints/. <file> may be "-" to read
standard input. Exit codes: 0 valid, 1 invalid, 2 usage or read error.
Specification: https://opencheckpoint.org/specification/`;

const DIR = ".checkpoints";

// Checkpoints in .checkpoints/, newest first.
function listCheckpoints() {
  if (!existsSync(DIR)) return [];
  return readdirSync(DIR)
    .filter((f) => f.endsWith(".ocp.json"))
    .map((f) => ({ path: join(DIR, f), mtime: statSync(join(DIR, f)).mtimeMs }))
    .sort((a, b) => b.mtime - a.mtime)
    .map((f) => f.path);
}

// "14d", "36h", "2w", or a bare number of days, in milliseconds.
function parseAge(text) {
  const m = /^(\d+(?:\.\d+)?)([hdw]?)$/.exec(text ?? "");
  if (!m) return undefined;
  return Number(m[1]) * { h: 3600e3, d: 86400e3, w: 604800e3 }[m[2] || "d"];
}

// Checkpoints older than the given age, judged by created_at. Files that cannot be read, or have
// no created_at, are reported and never deleted.
function prune(args) {
  // A trailing --older-than with no value is an error, not the default.
  const given = args.includes("--older-than");
  const ageText = option(args, "--older-than") ?? (given ? "" : "14d");
  const yes = args.includes("--yes");
  const age = parseAge(ageText);
  if (!age) {
    console.error(
      `opencheckpoint: --older-than takes an age like 14d, 36h, or 2w, not "${ageText}"`,
    );
    process.exit(2);
  }
  const now = Date.now();
  const old = [];
  const skipped = [];
  for (const path of listCheckpoints()) {
    let d;
    try {
      d = JSON.parse(readFileSync(path, "utf8"));
    } catch {
      skipped.push(`${path}  (unreadable)`);
      continue;
    }
    const created = typeof d?.created_at === "string" ? Date.parse(d.created_at) : NaN;
    if (Number.isNaN(created)) {
      skipped.push(`${path}  (no created_at)`);
      continue;
    }
    if (now - created <= age) continue;
    const days = Math.floor((now - created) / 86400e3);
    const label = d.task?.title ?? d.task?.objective ?? "";
    old.push({ path, line: `${path}  ${label} (${d.task?.status ?? "?"}), ${days} days old` });
  }
  if (!old.length) console.log(`No checkpoints in ${DIR}/ older than ${ageText}.`);
  else if (!yes) {
    console.log(`Would delete ${old.length} checkpoint(s) older than ${ageText}:`);
    for (const o of old) console.log(`  ${o.line}`);
    console.log(`\nRun again with --yes to delete them.`);
  } else {
    for (const o of old) unlinkSync(o.path);
    console.log(`Deleted ${old.length} checkpoint(s) older than ${ageText}:`);
    for (const o of old) console.log(`  ${o.line}`);
  }
  if (skipped.length) {
    console.log(`\nNot touched (cannot tell their age):`);
    for (const s of skipped) console.log(`  ${s}`);
  }
}

const pkg = JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf8"));

function read(path) {
  try {
    return JSON.parse(readFileSync(path === "-" ? 0 : path, "utf8"));
  } catch (e) {
    console.error(
      `opencheckpoint: cannot read ${path === "-" ? "standard input" : path}: ${e.message}`,
    );
    process.exit(2);
  }
}

function option(args, name) {
  const i = args.indexOf(name);
  return i === -1 ? undefined : args.splice(i, 2)[1];
}

function main(argv) {
  const args = [...argv];
  if (args.includes("--version")) return console.log(pkg.version);
  const json = args.includes("--json") && args.splice(args.indexOf("--json"), 1);
  const parentPath = option(args, "--parent");
  let [command, file] = args;
  if (args.includes("--help") || args.includes("-h")) return console.log(USAGE);
  if (!command) {
    const found = listCheckpoints();
    if (!found.length) {
      console.log(USAGE);
      process.exit(2);
    }
    for (const path of found) {
      let label = "";
      try {
        const d = JSON.parse(readFileSync(path, "utf8"));
        label = `  ${d.task?.title ?? d.task?.objective ?? ""} (${d.task?.status ?? "?"})`;
      } catch {
        label = "  (unreadable)";
      }
      console.log(`${path}${label}`);
    }
    console.log(`\nTo continue the newest: npx -y opencheckpoint resume`);
    return;
  }
  if (command === "prune") return prune(args);
  if (command === "resume" && !file) {
    file = listCheckpoints()[0];
    if (!file) {
      console.error(`opencheckpoint: no checkpoint given and none in ${DIR}/`);
      process.exit(2);
    }
  }
  if (!file || !["validate", "inspect", "render", "resume"].includes(command)) {
    console.error(USAGE);
    process.exit(2);
  }
  const doc = read(file);
  const result = check(doc, parentPath ? read(parentPath) : undefined);

  if (command === "validate") {
    if (json) console.log(JSON.stringify(result, null, 2));
    else {
      console.log(result.level === "ok" ? "valid" : `invalid (${result.level})`);
      for (const e of result.errors)
        console.log(
          typeof e === "string" ? `  error ${e}` : `  error ${e.code} ${e.path}: ${e.message}`,
        );
      for (const w of result.warnings) console.log(`  warning ${w.code} ${w.path}: ${w.message}`);
    }
    process.exit(result.level === "ok" ? 0 : 1);
  }

  // inspect and render read the document's fields, which only a valid document guarantees.
  if (result.level !== "ok") {
    console.error(
      `opencheckpoint: ${file} is invalid (${result.level}); run "opencheckpoint validate ${file}"`,
    );
    process.exit(1);
  }
  if (command === "inspect") {
    const r = inspect(doc);
    console.log(json ? JSON.stringify(r, null, 2) : formatInspection(r));
  } else if (command === "resume") {
    const where = file === "-" ? "" : `Checkpoint file: ${resolve(file)}\n\n`;
    process.stdout.write(where + render(doc));
  } else process.stdout.write(render(doc));
}

main(process.argv.slice(2));
