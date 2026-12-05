---
title: Model Context Protocol
description: Carrying checkpoints as MCP resources and referencing MCP resources from checkpoints.
sidebar:
  order: 1
---

## Exposing a checkpoint as a resource

An MCP server that produces or stores checkpoints can list each one as a resource:

- `uri`: any URI the server controls, for example `checkpoints://tasks/1412/latest`.
- `mimeType`: `application/vnd.opencheckpoint+json`.
- The resource contents are the checkpoint document as text.

A client or host that restores the checkpoint follows the
[restoration procedure](../../specification/#107-restoration-procedure). A checkpoint fetched
through MCP is still untrusted input.

## Referencing MCP resources

A checkpoint resource can carry an MCP resource URI directly in `uri`, including custom schemes:

```json
{
  "id": "r-design-doc",
  "uri": "docs://projects/atlas/design.md",
  "title": "Atlas design doc",
  "revision": "2026-10-20T11:00:00Z"
}
```

If the destination needs to know which server resolves the URI, the summary can say so. The
destination resolves the URI through its own MCP connections, with its own authorization.

## Mapping

| MCP                                                                                    | OpenCheckpoint                                               |
| -------------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| `Resource.uri`, `title`                                                                | `resource.uri`, `title`                                      |
| `Annotations.lastModified`                                                             | `resource.revision`                                          |
| A `tools/call` with a side effect                                                      | an `action` operation whose `call.tool` is the tool's name   |
| `input_required` result                                                                | an `operation` with `kind: input`, `status: awaiting`        |
| Tasks extension status `working`, `input_required`, `completed`, `failed`, `cancelled` | `task.status` and operation status, where the meanings match |
| `_meta` reverse-DNS keys                                                               | `extensions` reverse-DNS keys (same convention)              |
