---
name: ask
description: "Get a bounded outside-model answer (Codex, Ollama Cloud, grok, and other native CLI routes) with explicit provider and model provenance, one route per call. Use when Luke asks to consult, ask, or get a second opinion from an external model, or when a route with standing authorization could change a review, plan, diagnosis, or decision; also use to configure or verify Craft's consultation routes. Do not use for a multi-scout Swarm or repository-aware work fan-out."
allowed-tools: Read, Bash
---

# /craft:ask

Ask one configured outside model a focused question per call. The response is
advisory evidence: preserve its provider and model label, then verify any
load-bearing claim with the appropriate source, test, or domain skill.

Resolve `CRAFT_PLUGIN_ROOT` with [the shared script-path rule](../script-paths.md)
before running the bundled transport. Follow the
[capability routing contract](../capability-routing.md) when composing Ask with
another Craft phase.

## Authorization boundary

An outside call sends the constructed prompt beyond the current runtime and may
incur usage charges. Run it when the request explicitly asks to consult an
external model, names a provider/model, or explicitly invokes Ask, or when the
route has standing authorization. Without either, Chef's Choice, Exemplar,
activation, discussion, or reconsideration alone does not authorize a paid call.

Standing authorization comes only from Luke's private configuration:
`ASK_STANDING_ROUTES` in `ask.env` lists the routes he has approved for routine
use, and `--list --json` reports `standing_authorization` per route. A route
with standing authorization may be consulted unasked whenever a second opinion
could change a review, plan, diagnosis, or decision, and as often as that is
useful; name the route and what the brief contained when reporting. Never infer
standing authorization from cost, availability, or another route's setting.

Never send credentials, private keys, broad home-directory content, or an entire
repository. Build the smallest useful brief and disclose only the files or facts
needed for the question. A missing provider is a limitation, not permission to
silently substitute another model.

## Provider selection

- Use native `codex`, `ollama`, `grok`, `zai`, `muse`, `perplexity`, or `claude`
  routes only. `openai`, `gpt`, `anthropic`, `xai`, `glm`, `meta`, and `pplx`
  are compatibility aliases, not additional voices.
- Default preference is the route table's order: `codex`, `ollama`, `grok`,
  `zai`, `muse`, `perplexity`, then `claude`. Skip a route in the caller's own model family:
  in Claude, `claude` is last; in Codex, skip `codex` and prefer `claude`.
- For a consequential question, ask more than one family. Each call is still a
  separate Ask with its own provenance; diversity across families is the point,
  not a vote count.
- The calling agent coordinates and checks. Treat each answer as leads to
  verify, never as a verdict; outside models vary in quality by route and model.
- Respect an explicit provider choice. An unavailable CLI or login is a failed
  route, never permission to substitute an API, gateway, or different provider.
  The transport removes API keys from every CLI's environment, so a signed-out
  CLI fails instead of billing an API account.
- The `codex` route runs the Codex CLI's `exec` mode in a read-only sandbox,
  ephemeral, with an empty workspace, a private Codex home, and its app,
  plugin, hook, shell, code-mode, and web-search features off. Its model family
  is OpenAI.
- The `zai` route uses Claude Code with isolated Z.ai credentials and configuration;
  its underlying model family is GLM, not Anthropic.
- The `muse` route uses Meta's Muse Code CLI in headless mode with shell,
  file writes, and web tools off and an empty workspace. Its model family is
  Muse, distinct from OpenAI, Anthropic, xAI, GLM, and whatever Ollama serves.
- The Ollama route uses Ollama Cloud through the native CLI, with an explicit
  cloud selection such as `<model>:cloud` or `<model>:<size>-cloud`. Local
  inference is not a fallback. The brief leaves the host. Check the selected
  model family before choosing diverse voices.
- The `perplexity` route runs one incognito session on Perplexity's servers
  through its native CLI. It serves models from several families, chosen with
  `--model`; the CLI never names the model that answered, so every answer is
  `requested-only`. Unlike the other routes, the session keeps Perplexity's own
  web tools, and the result lists any it used. A signed-in account connector
  stops the call before a session starts. It spends the account's credits.

See [CLI setup and evidence](references/cli-routes.md) for configuration and
provenance limits. OpenAI consultations go through the `codex` route. `luna`
remains Swarm's separate legacy transport; Ask rejects it, and it is excluded
from Ask/Consensus discovery. Other second-opinion channels a host provides,
such as a messaging agent with its own skill, run through that skill, not here.

The transport owns the live route table. Inspect it with
`bash "$CRAFT_PLUGIN_ROOT/scripts/ask.sh" --list`; do not duplicate model IDs in
command projections or other skills.

## Procedure

1. Confirm that an outside call is authorized (explicit request or standing
   authorization) and name what context will leave the current runtime.
2. Reduce the request to one question with the necessary constraints and
   acceptance criteria. Preserve uncertainty rather than steering the model
   toward agreement.
3. Select the provider from the rule above or Luke's explicit choice. With
   `--list --json`, pick the first available route outside the caller's family.
4. Run `bash "$CRAFT_PLUGIN_ROOT/scripts/ask.sh" --json PROVIDER -` with the
   brief on stdin. The transport uses a fresh scratch directory, disables agent
   tools, and bounds the process lifetime.
5. Report `provider`, `model`, `requested_model`, and `provenance`. A model
   mismatch fails. When the CLI omits the model, label the answer as
   `requested-only`; it cannot count as a verified independent model vote.
   Never turn a requested model or configured provider into reported provenance.
   A failed call exits nonzero and, with `--json`, prints one object whose
   `error` gives a `reason`, a `message`, and a `remedy`. Report the reason and
   the remedy as they are. Sign-in remedies are for Luke to run; never sign in,
   unlock a keychain, or move a credential on his behalf.
6. Verify consequential claims independently. Preserve useful dissent instead
   of averaging it away.

`--list` and `--status` make no inference calls. `--list --json` also gives
each route's `models_command`, the native command that prints what `--model`
accepts, when the CLI has one. A live liveness check requires the explicit
single-provider form `--probe PROVIDER`; there is no all-provider health sweep.

## Composition

Ask is the executor when the deliverable is an outside-model answer. In a build,
review, or decision task it is an evidence provider and never owns the final
verdict. Chef's Choice may select it only after the authorization boundary is
satisfied. Exemplar may use the result to request one material revision.
Domain, accessibility, legal, and security skills remain authoritative.

Team and fan-out workflows may consume Ask when it is installed, but remain
independently versioned and must retain a native fallback rather than depending
on a private path.
