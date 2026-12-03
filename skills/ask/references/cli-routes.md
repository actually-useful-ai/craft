# Native CLI setup and evidence

Ask invokes installed executables. It does not install software, log in,
download local model weights, or switch to a gateway. Python 3.11+, a POSIX host, and the selected CLI
are required. `--list` / `--status` inspect executable presence only; authentication
remains unchecked until an authorized call succeeds.

## Private configuration

Use mode 600 (or 400) for `~/.config/craft/ask.env` and any credential file.
The parser accepts literal `KEY=value` lines without executing shell code.
Environment values take precedence. Supported options:

| Option | Meaning |
|---|---|
| `ASK_DEFAULT_PROVIDER` | `codex` (default), `ollama`, `grok`, `zai`, `muse`, or `claude` |
| `ASK_STANDING_ROUTES` | Comma-separated routes Luke has approved for routine, unasked consultation, for example `codex` |
| `ASK_TIMEOUT` | Deadline in seconds, default 120, maximum 3600 |
| `ASK_<ROUTE>_CLI` | Executable path, for example `ASK_CODEX_CLI`; Z.ai defaults to `claude` |
| `ASK_<ROUTE>_MODEL` | Requested model or CLI alias, for example `ASK_OLLAMA_MODEL` |
| `ASK_<ROUTE>_EFFORT` | Default `--effort` for that route, for example `ASK_CODEX_EFFORT=medium` |
| `ZAI_API_KEY_FILE` | Private key file; defaults to `~/.config/craft/zai.key` |
| `ZAI_API_KEY` | Alternative secret environment/config value |
| `OLLAMA_HOST` | Native Ollama daemon that forwards the cloud request |

`--model` overrides a route's configured model for one call, and `--effort`
overrides the route's default effort. Codex and Grok use the CLI default;
Claude defaults to its `opus` alias; Z.ai requests `glm-5.3`; Muse
requests `muse-wonder-1.0`. Ollama
requires an explicit `<model>:cloud` name from the current Ollama cloud
catalog. Local and unqualified model names are rejected. Claude API keys and OAuth tokens already in the process
environment remain usable only for the Anthropic route; native subscription
login remains the ordinary default. Login using each CLI's own supported flow.

## Z.ai isolation

[Z.ai's Claude Code guide](https://docs.z.ai/devpack/tool/claude) documents the
Coding Plan's Anthropic-compatible endpoint and token. Ask sets
`ANTHROPIC_BASE_URL=https://api.z.ai/api/anthropic` only in the Z.ai subprocess,
uses a private temporary `CLAUDE_CONFIG_DIR`, and removes it after the call.
It never rewrites `~/.claude/settings.json` or replaces an Anthropic login.
The ordinary Claude route uses the Anthropic endpoint explicitly and does not
inherit Z.ai endpoint variables. The key is not passed on the command line.

## Route order and standing authorization

`--list` prints routes in preference order (`codex`, `ollama`, `grok`, `zai`,
`muse`, `claude`) and `--list --json` adds a `preference` rank. Claude is last
because it shares a model family with the Claude agents that usually call Ask;
a Codex caller skips `codex` instead. Codex comes first because it is a
different family from Claude and, on a ChatGPT plan, its usage is inexpensive.

`ASK_STANDING_ROUTES` is read only from the private configuration or the
environment and is reported per route as `standing_authorization`. It records
Luke's approval for routine consultation of those routes; it changes nothing
in how a call is made, and an unlisted route still needs an explicit request.

## Execution constraints

Claude Code print mode uses JSON output, no tools or MCP servers, disabled
hooks and memory, no persisted session, one turn, and no project/user settings.
Grok uses single-turn JSON output, an explicit empty tool allowlist, denied
tool permissions, no web search or subagents, and verbatim prompting. Its
private temporary `GROK_HOME` copies only the native OAuth record, disables
compatibility hooks/MCP/instructions, and disables discovered skills/plugins.
Native token refresh is retained only while the source credential is unchanged.
The user home and ordinary CLI configuration remain unchanged. An empty string
for Grok `--tools` means default tools, so the adapter instead selects a tool
name that matches none. This distinction is covered by a regression fixture.
See [Grok settings](https://docs.x.ai/build/settings/reference) and the
[upstream CLI parser](https://github.com/xai-org/grok-build/blob/main/crates/codegen/xai-grok-pager/src/headless/cli.rs). Both run in a new private scratch
directory. Ollama uses native `run <model>:cloud` with stdin and no agent/tool
loop. It requires client and daemon version 0.18.0 or newer, where explicit
`:cloud` tags connect directly to cloud inference without requiring local
model registration. The native CLI may cache a small cloud reference; it does
not download the local model weights for this route.

Codex runs `codex exec` with the brief on stdin, `--sandbox read-only`,
`--ephemeral` (no session files), `--ignore-user-config`, `--ignore-rules`,
and `--skip-git-repo-check`, inside an empty workspace directory (`--cd`). Its
`CODEX_HOME` is a private scratch directory, so the user's `config.toml`,
`AGENTS.md`, skills, plugins, hooks, and memories are not loaded. If the native
Codex home keeps a file credential (`auth.json`, mode 600), only that file is
copied, and a refreshed token is written back only while the source is
unchanged; Codex may instead find its sign-in in a system credential store,
which Ask does not read. `OPENAI_*` and `CODEX_*` variables and every
key-shaped variable are stripped, so a signed-out CLI fails instead of spending
an API key. The bounding instruction goes in as `developer_instructions`.

Codex exec is an agent, and a ChatGPT sign-in otherwise exposes every connected
ChatGPT app (mail, files, GitHub, payments) as a tool. Ask passes `--disable`
for apps, plugins, hooks, the shell and unified exec tools, code mode, multi-agent
spawning, goals, memories, image generation and viewing, browser and computer
use, tool suggestions, and skill search, and sets `web_search="disabled"` and
`shell_environment_policy.inherit="none"`. Codex ignores feature names it does
not know, so a release that adds a new default-on tool surface needs the list
updated; re-check the tool list after a Codex upgrade with an explicit probe
that asks the model to name its tools. File edits remain blocked by the
read-only sandbox. The answer is read from the `--output-last-message` file.

Muse Code runs `muse exec --json` with shell, workspace writes, web tools, and
reminders disabled, foreign personal rules and skills excluded, no session log,
approval mode `never`, and one model step. Its OS sandbox stays on. Muse reads
a prompt only from a regular file and has no system-prompt flag, so the brief is
written to a mode-600 file in the scratch directory with the bounding
instruction first, and the workspace is a separate empty directory. Muse's own
skill catalogue still loads; with those tools off it has nothing to act on.
Sign in with `muse login`. Provider keys are stripped from the subprocess, so a
signed-out CLI fails instead of spending a billed key.

## Codex setup

Install the Codex CLI with OpenAI's supported installer and sign in once with
`codex login` (a ChatGPT plan or an API key, per Codex's own flow). `codex
login status` reports the sign-in without a model call. Ask uses whatever model
the CLI picks by default unless `ASK_CODEX_MODEL` names one, and records the
model Codex prints. Higher `--effort` values can outlast the 120-second default
on a full brief; raise `ASK_TIMEOUT` with them.

## Ollama Cloud setup

Sign in through `ollama signin` on the selected daemon, then configure
`ASK_OLLAMA_MODEL` to a confirmed available `<model>:cloud` name. Consult the
[current cloud catalog](https://ollama.com/search?c=cloud); account access is
verified only by an authorized successful call. Ask does not choose a local
model when cloud login, quota, or the selected model is unavailable. It does
not use a direct HTTP client or API-key gateway for this route. The prompt is
sent to Ollama Cloud; an on-host executable does not imply on-host inference.

The [Ollama 0.18.0 release](https://github.com/ollama/ollama/releases/tag/v0.18.0)
introduced direct `:cloud` routing without `pull`. The
[native CLI implementation](https://github.com/ollama/ollama/blob/main/cmd/cmd.go)
excludes explicit cloud references from the local model download fallback.
The [authentication guide](https://docs.ollama.com/api/authentication) describes
native sign-in. Selecting another GLM model through Ollama does not add a new
model family alongside the Z.ai route.

A route that reasons at length can outlast the default 120-second deadline on
a full brief while still answering a probe in seconds. Grok 1.0.46 at its
default effort did: over 240 seconds on a three-question brief, 54 seconds with
`--effort low`. Lower the effort or raise `ASK_TIMEOUT` for that call; a second
attempt at the same settings spends the same time.

Timeout kills the process group; failures do not retry or fall back. Error bodies
are classified without being echoed, since a CLI may include secrets in errors.
A CLI may maintain its own account/session logs; Ask's scratch cleanup does not
promise removal of provider-side or native CLI records.

CLI flags were checked against Codex CLI 0.169.0 and 0.173.0, Claude Code 2.1.272,
Grok 1.0.25, Ollama 0.32.x, and Muse Code 1.4.6. Older versions missing required safety flags must fail and be upgraded;
never retry with those protections removed.

## Provenance and failures

JSON output separates the configured provider, requested model, and model
reported by the CLI. Claude's `modelUsage` map can supply a reported model when
it contains exactly one model. A CLI alias such as `opus` may resolve to a newer
model; concrete requested model IDs must match a reported ID. An absent model
is `null`, with `provenance: requested-only`. Codex prints its session header
(`model:` and `provider:`) to stderr before it echoes the brief, so only that
header block is read; a provider other than `openai` or a model that differs
from an explicitly requested one fails. `--json` event output carries no model,
which is why the route reads the plain transcript. Muse reports its model in the
`run.model.configured` event of its JSONL stream and its answer in the
`run.terminal.completed` event; a run that ends any other way is a failure, not
an answer. Ollama CLI's plain output does not
report model identity, so its configured selection is never relabeled as a
verified model response. Missing metadata may still provide advisory prose,
but must not count as verified model diversity in Consensus.

Exit codes: 2 invalid input; 3 credentials/config permissions; 4 unavailable
CLI/model; 5 quota/rate limit; 6 process/transport/deadline; 7 malformed response,
empty content, or model mismatch. No all-provider health sweep is provided.
