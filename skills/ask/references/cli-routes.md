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
| `ASK_DEFAULT_PROVIDER` | `codex` (default), `ollama`, `grok`, `zai`, `muse`, `perplexity`, or `claude` |
| `ASK_STANDING_ROUTES` | Comma-separated routes Luke has approved for routine, unasked consultation, for example `codex` |
| `ASK_TIMEOUT` | Deadline in seconds, default 120, maximum 3600 |
| `ASK_<ROUTE>_CLI` | Executable path, for example `ASK_CODEX_CLI`; Z.ai defaults to `claude` |
| `ASK_<ROUTE>_MODEL` | Requested model or CLI alias, for example `ASK_OLLAMA_MODEL` |
| `ASK_<ROUTE>_EFFORT` | Default `--effort` for that route, for example `ASK_CODEX_EFFORT=medium` |
| `ASK_<ROUTE>_UNTIL` | Last day (UTC, `YYYY-MM-DD`) the route may be used, for example a promotional allowance's end date |
| `ASK_PERPLEXITY_CONNECTORS` | `allow` lets the Perplexity route run while the account has a signed-in connector |
| `ZAI_API_KEY_FILE` | Private key file; defaults to `~/.config/craft/zai.key` |
| `ZAI_API_KEY` | Alternative secret environment/config value |
| `OLLAMA_HOST` | Native Ollama daemon that forwards the cloud request |

`--model` overrides a route's configured model for one call, and `--effort`
overrides the route's default effort. Codex and Grok use the CLI default;
Claude defaults to its `opus` alias; Z.ai requests `glm-5.3`; Muse
requests `muse-wonder-1.0`; Perplexity uses the account's default preset.
Ollama requires an explicit cloud name from the current Ollama cloud catalog,
in any form Ollama's own parser treats as cloud: `<model>:cloud`,
`<model>:<size>-cloud`, or `<model>:<size>:cloud`, with an optional namespace.
Local, unqualified, and other-host names are rejected. `--list --json` gives
each route's `models_command` (`codex debug models`, `grok models`,
`muse exec --list-models`, `perplexity computer models --efforts`) where the
CLI can print what `--model` accepts; Ask does not run it.

No API key in the environment reaches a CLI. `ANTHROPIC_API_KEY`,
`XAI_API_KEY`, `OPENAI_API_KEY`, Grok's inline `GROK_AUTH`, and every other
variable named like a key, token, secret, password, credential or auth value
are removed from the subprocess, so a signed-out CLI fails with a sign-in reason
instead of billing an API account. Each route uses the CLI's own subscription
sign-in; sign in with that CLI's supported flow. Two credentials are passed on
purpose: `CLAUDE_CODE_OAUTH_TOKEN`, the subscription token `claude setup-token`
creates, to the Claude route only, and the Z.ai key to the Z.ai route, which
is key-based by design.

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
`muse`, `perplexity`, `claude`) and `--list --json` adds a `preference` rank. Claude is last
because it shares a model family with the Claude agents that usually call Ask;
a Codex caller skips `codex` instead. Codex comes first because it is a
different family from Claude and, on a ChatGPT plan, its usage is inexpensive.

`ASK_STANDING_ROUTES` is read only from the private configuration or the
environment and is reported per route as `standing_authorization`. It records
Luke's approval for routine consultation of those routes; it changes nothing
in how a call is made, and an unlisted route still needs an explicit request.

`ASK_<ROUTE>_UNTIL` ends a route after a date. A call is refused, with reason
`route_expired`, once the day is over in UTC or when the call's deadline could
run past it. Use it for a route that is only free or only approved for a
limited time; `--list --json` reports it as `until`.

## Execution constraints

Claude Code print mode uses JSON output, no tools or MCP servers, disabled
hooks and memory, no persisted session, one turn, and no project/user settings.
Grok uses single-turn JSON output, an explicit empty tool allowlist, denied
tool permissions, no web search or subagents, and verbatim prompting. Its
private temporary `GROK_HOME` links only the native OAuth record (see
[Native sign-in files](#native-sign-in-files)), disables
compatibility hooks/MCP/instructions, and disables discovered skills/plugins.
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
linked (see [Native sign-in files](#native-sign-in-files)); Codex may instead
keep its sign-in in a system credential store, which Ask does not read and the
private home cannot reach. `OPENAI_*` and `CODEX_*` variables and every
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

## Native sign-in files

Codex and Grok keep a single-use refresh token in `auth.json`. A copy of that
file goes stale, or makes the native file stale, as soon as either side
refreshes, and a server that sees a spent token again can end the sign-in. So
the private home holds a symbolic link to the native `auth.json`, not a copy,
plus links for those of the CLI's lock files that already exist. Both CLIs save a refresh through the link,
where every other process looks, under their own locks. Grok is also given
`GROK_AUTH_PATH` so that it locks beside the native file.

If a CLI replaces the link with a regular file, Ask saves that file natively
only when it holds a refresh token, keeps every top-level field the native
file had, the native file has not changed meanwhile, and Ask can take the
CLI's own lock beside it within two seconds. The save goes to where the native
path points, so a native file that is itself a link stays one. An emptied or
partial store is never copied back, and a sign-in the
user removed during the call is not restored. A read-only native file is
refused before the CLI starts, since a refresh could not be saved. Through the
link a CLI writes the native file exactly as it does when run directly, so the
file is as safe as that CLI's own save; both write a temporary file and rename
it. Ask never
prints, moves between machines, or otherwise handles the credential's contents.

## Perplexity

The route runs `perplexity computer exec` on the cloud target with
`--incognito`, `--no-project`, `--no-save-assets`, and `--on-interaction fail`,
in an empty scratch directory with `PERPLEXITY_*` variables removed. The CLI
has no system-prompt flag, so the bounding instruction leads the brief on
stdin. Sign in once with `perplexity login`.

A Perplexity session is an agent on Perplexity's servers. The CLI has no flag
that removes its web tools, so the instruction asks for an answer from the
brief alone and the result's `tools_used` and `sources` show what the session
did anyway. A cloud session also loads the account's connectors when it starts
and asks only before a connector sign-in. Ask therefore lists the connectors
first and refuses, with reason `connector_signed_in`, when any is signed in;
`ASK_PERPLEXITY_CONNECTORS=allow` in the private configuration accepts that.
An answer from a session that used a connector tool is withheld.

The answer is returned only when the event stream shows exactly one session,
started on the cloud target and incognito, and one completed turn whose
`privacy_state` is `INCOGNITO`. Anything else fails with reason
`privacy_unconfirmed` and the answer is withheld. The CLI's own session limit
is `ASK_TIMEOUT` rounded up to whole minutes; when Ask's deadline passes first
it asks the server to stop the running session and says whether that worked.
A failure after a session started says so: check the session on the web
before sending the brief again.

`--model` takes a preset or model id from `perplexity computer models
--efforts`, and `--effort` one of that model's levels; the CLI rejects anything
else before a session starts. The stream never names the model that answered,
so every answer is `requested-only` and the route has no fixed family. Usage is
metered in account credits, which the route does not read; Ask's exit code 5
means the CLI reported that none were left.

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

At the deadline Ask asks the CLI to exit, waits up to five seconds so a
sign-in save can finish, then kills the process group. For Grok it first waits
up to ten seconds for the CLI's refresh lock, so a token exchange is not cut
off halfway; a Grok that holds the lock longer than that is stopped anyway. Failures
do not retry or fall back. Error bodies
are classified without being echoed, since a CLI may include secrets in errors.
A CLI may maintain its own account/session logs; Ask's scratch cleanup does not
promise removal of provider-side or native CLI records.

CLI flags were checked against Codex CLI 0.169.0, 0.173.0 and 0.177.3, Claude Code 2.1.272,
Grok 1.0.25, Ollama 0.32.x and 0.40.x, Muse Code 1.4.6, and Perplexity CLI
2026.12.23. The linked sign-in file was exercised live with Codex 0.173.0 and
0.177.3; for Grok it rests on the upstream source and on fixtures, since no
signed-in Grok CLI was available when it was written. Older versions missing required safety flags must fail and be upgraded;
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
CLI/model/route; 5 quota/rate limit; 6 process/transport/deadline; 7 malformed response,
empty content, model mismatch, or an answer withheld. No all-provider health sweep is provided.

### Failure reasons

A failure prints `ask: <message>; <remedy>` on stderr. With `--json` it also
prints one object on stdout, and a success never has an `error` key:

```json
{"error": {"reason": "sign_in_expired", "message": "the CLI sign-in expired, was revoked or could not be renewed",
           "remedy": "sign in on this machine: run `claude auth login`", "exit_code": 3},
 "provider": "anthropic", "route": "claude", "requested_model": "opus", "fallback_attempted": false}
```

The reason comes from the CLI's own error text, which is matched and never
repeated; the brief and any partial answer are removed before matching.

| Reason | Exit | Meaning and usual remedy |
|---|---|---|
| `invalid_request` | 2 | Bad input to Ask, or arguments the CLI rejected |
| `sign_in_expired` | 3 | The stored sign-in ended, was revoked, or its refresh was rejected. Sign in again |
| `not_signed_in` | 3 | No sign-in on this machine. Sign in |
| `authentication_rejected` | 3 | The provider refused the credential. Sign in again |
| `credential_store_unreadable` | 3 | The CLI could not read its keychain or keyring; the sign-in may be fine. On macOS over SSH, unlock the login keychain in that session or run from the desktop session |
| `credential_file_insecure` | 3 | A configuration or credential file is not mode 600 or 400, or the native sign-in file is read-only |
| `cli_not_found` | 4 | The native CLI is not installed or `ASK_<ROUTE>_CLI` is wrong |
| `cli_update_required` | 4 | The CLI is too old for the request |
| `model_unavailable` | 4 | The model is unknown to the CLI or the account |
| `route_expired` | 4 | `ASK_<ROUTE>_UNTIL` has passed |
| `route_unavailable` | 4 | The account cannot use the route |
| `connector_signed_in` | 4 | Perplexity: a signed-in connector would be reachable |
| `quota_or_rate_limit` | 5 | Usage, rate, or credit limit. Wait; signing in again does not help |
| `timeout`, `interrupted` | 6 | Deadline or interruption. Raise `ASK_TIMEOUT`, lower the effort, or shorten the brief |
| `interaction_required`, `provider_unavailable`, `local_io_error`, `unknown` | 6 | The session wanted input, the service was down, a local file could not be used, or the text matched nothing. Run the CLI once directly to see its own error |
| `invalid_response` | 7 | Malformed or empty output, or a model mismatch |
| `privacy_unconfirmed`, `connector_used` | 7 | Perplexity: the answer was withheld |

Sign-in remedies name the native command, and the device-code form
(`codex login --device-auth`, `grok login --device-auth`) when the call came
over SSH. Claude Code and Muse keep their sign-in in the macOS keychain, which
an SSH session cannot read while it is locked; both then print the same text
as a missing sign-in, so Ask checks whether the session is refused the login
keychain (without reading any item) and reports `credential_store_unreadable`.
Ask never signs in, unlocks a keychain, or retries after a failure.
