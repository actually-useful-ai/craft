---
name: compose
description: "Build the thing: visualization, frontend, documentation, workflow, game, skill/plugin, or surgical fix. Use for Craft's execution phase after the approach is clear."
allowed-tools: Read, Grep, Glob, Bash, Edit, Write, Agent
---

# /craft:compose

Build the thing. This is the execution phase (`discuss → compose → distill → reconsider → present`).

## Modes

| Mode | When to use |
|------|-------------|
| `viz` | Data visualization, charts, dashboards. Routes via `craft-design`. |
| `frontend` | UI components, pages, layouts. Touch accessibility and responsive design baked in. |
| `docs` | Generate or upgrade documentation. README, guides, reference. |
| `flow` | Workflow scaffolding, state machines, orchestration. |
| `game` | Game logic, prototypes, interactive demos. |
| `skill` | Create or revise a skill or skill-bearing plugin with tested routing and cross-runtime packaging. Routes through bundled `skill-creator`. |
| `surgical` | Pinpoint edit on an existing file. Read full file → identify minimal change boundary → edit → verify. |

## How it picks

If input names a UI/component, `frontend`. If it mentions chart/graph/D3/dashboard, `viz`. If it asks for a README or guide, `docs`. If it creates or revises a skill, plugin, routing contract, or skill package, `skill`. If it is "fix this specific thing", `surgical`. If unclear, ask.

## Procedure

Use the [helper-profile fallback](../helper-profiles.md) when the host does not
expose `craft-design` as a named profile.
Use the [capability routing contract](../capability-routing.md). One
most-specific executor owns implementation; governors and overlays cannot
expand scope or replace it.
Follow the shared [verification rule](../evidence-envelope.md): report what was
verified and what was not.

1. **Plan if useful**: `/craft:discuss --plan` is available when a build would
   benefit from planning first; it is not required.
2. **Resolve capabilities**: when relying on an optional provider, confirm it is
   available. State a fallback for any missing provider.
3. **Set up working tree**: confirm git is clean for surgical mode (preflight
   gate). Put concurrent writers in isolated worktrees or equivalent isolated
   checkouts by default. A same-checkout workflow is a low-blast-radius
   exception only when file ownership is disjoint and the shared state is
   intentionally coordinated.
4. **Build**: apply the mode-specific approach:
   - `viz`/`frontend`/`docs`/`flow`/`game`: launch `craft-design` for layout/structure, then implement.
   - `skill`: apply bundled `skill-creator`; define source ownership, runtime
     profile, role, authorization, positive and negative triggers, composition,
     fallback, and observable success evidence before packaging.
   - `surgical`: read the full target file, identify the minimum-blast-radius boundary, make the edit, verify with tests if they exist.
5. **Verify**: run tests, type checks, or smoke checks appropriate to the mode.
   For `viz`, `frontend`, and other user-visible interactive work, render or run
   the user-visible result when tooling permits. Inspect a representative
   viewport and input state, capture a screenshot or equivalent observable
   output, and iterate from what was observed. When the runtime cannot provide
   that loop, say visual verification was not done instead of claiming it.
   Make every state, chart series, and status colorblind-safe for deuteranopia
   (red-green): never carry meaning by red versus green alone, and put a text,
   icon, shape, or pattern cue beside each color. Protanopia, tritanopia, and
   grayscale simulations are optional extra checks.
   Say which checks ran and which did not.
6. **Hand off**: report what landed and how it was verified. `/craft:distill`
   (cleanup) and `/craft:reconsider` (challenge) are available if wanted.

## Surgical mode (formerly /fix)

A protocol, not a vibe:

1. Read the entire target file. No skipping.
2. Identify the **minimum change boundary**: what's the smallest set of lines that make the bug fix or feature work?
3. Edit that boundary, nothing else.
4. Verify by running affected tests, then by reading the diff back.
5. If the diff includes anything outside the original boundary, undo and retry.

This protects against scope creep, accidental refactors, and the "while I'm here" pattern that turns a 3-line fix into a 200-line change.

## Output

Code edits applied to the working tree, with a short inline summary. No status file.

## Handoffs

`/craft:distill` to clean up the workspace and harvest reusable patterns. `/craft:reconsider --validate` to verify the build holds up. `/craft:present` to ship.

## Anti-patterns

- Using `surgical` mode on code you haven't read fully.
- Adding "while I'm here" changes outside the planned scope.
- Skipping tests because the change "looks obvious."
