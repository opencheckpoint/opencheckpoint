#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
#
# Run an experiment command with producer and destination agents kept apart from the operator's own
# configuration: Claude Code with an empty configuration directory, so none of the user's settings,
# skills, plugins, hooks, or MCP servers, and Codex without the user's AGENTS.md, config, or skills.
# Usage: experiments/isolated.sh <command...>
#
# Claude Code also loads instruction files (CLAUDE.md and the like) from its working directory and
# from every directory above it, whatever its configuration directory is. bin/claude refuses to
# start when one is there, so run agents where no instruction file is in the working directory or
# above it.
#
# Needs, outside the repository in $OCP_ISOLATED_HOME (default ~/.cache/opencheckpoint-experiments):
#   claude-token   a token from `claude setup-token`
# Codex reuses the signed-in ~/.codex/auth.json, copied on first use.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
iso="${OCP_ISOLATED_HOME:-$HOME/.cache/opencheckpoint-experiments}"
mkdir -p "$iso/claude" "$iso/codex"
chmod 700 "$iso"
if [ ! -s "$iso/claude-token" ]; then
  echo "isolated.sh: missing $iso/claude-token (run claude setup-token and save the token there)" >&2
  exit 2
fi
[ -f "$iso/codex/auth.json" ] || cp "$HOME/.codex/auth.json" "$iso/codex/auth.json"
cat > "$iso/codex/config.toml" <<'TOML'
model = "gpt-6-astra"

# Only the experiment's own MCP server: no ChatGPT connected apps, browser, computer use, plugins,
# image generation, or memories.
[features]
apps = false
browser_use = false
browser_use_external = false
computer_use = false
in_app_browser = false
plugins = false
remote_plugin = false
image_generation = false
TOML
OCP_REAL_CLAUDE=$(command -v claude)
OCP_REAL_CODEX=$(command -v codex)
CLAUDE_CODE_OAUTH_TOKEN=$(cat "$iso/claude-token")
export OCP_ISOLATED_HOME="$iso" OCP_REAL_CLAUDE OCP_REAL_CODEX CLAUDE_CODE_OAUTH_TOKEN
export PATH="$here/bin:$PATH"
exec "$@"
