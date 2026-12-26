# Orchestrate

An agent skill that runs multi-step work as an architect orchestrator. It plans, delegates coherent
assignments, reviews every result, and verifies by risk.

If you are not sure that a task needs this, use [dispatch](../dispatch/README.md).

```mermaid
flowchart LR
    P[Plan + ledger] --> W[Worker]
    W -- callback --> R{Review}
    R --> S{Deterministic checks}
    S -- fail --> F[Fix]
    S -- gate applies --> V[Checker]
    V -- callback --> T{Triage}
    T -- fix needed --> F
    F -- callback --> S
    T -- clean --> A[Accept]
    S -- no gate --> A
```

## Use

```text
/orchestrate <the goal, the stages, and where to write output>
/orchestrate profile=economy <goal>
```

In Codex, use `$orchestrate`. The orchestrator shows the plan and waits for your go before the first
spawn.

## Profiles

| Profile | Concurrent children | Independent checks |
| --- | --- | --- |
| Economy | 2 | High-risk claims |
| Balanced (default) | 3 | Also material changes, stages and complex deliverables |
| Deep | 4 | Also every stage boundary and the final deliverable |

A profile also selects the model and the effort for each assignment. To change the default, create
`~/.agents/orchestrate.json`, or `.agents/orchestrate.json` in a repo:

```json
{ "profile": "economy" }
```

[profiles.md](profiles.md) has the full format, with overrides for single assignments.

## Decision complexity and recovery

Mechanical edits with a known remedy remain Low. Discovery of a remedy or compatible version uses
at least Medium effort in Economy; debugging retains its stronger route. An unexpected blocker
permits one distinct, cheap, authorized recovery before the decision work is reassessed. The
profile, check gates and verification obligations do not change. Ask before materially costlier
investigation or model escalation; never bypass access controls.

## Context lifecycle

Every request processes its whole context again, cached or not. A long run can spend most of its
work on context, not on output. The rules in [profiles.md](profiles.md#context-lifecycle) keep it
bounded:

- State lives in the plan file: the ledger, a checkpoint block, one report file per child.
- A follow-up goes to the same child only when the child's knowledge is needed and its context is
  small. Otherwise a fresh child gets a compact handoff.
- At a safe checkpoint, the orchestrator compacts or continues in a fresh root session when the
  measured or estimated saving is larger than the cost of a fresh start.
- Metrics may drive these decisions. They never lower the profile, a route or a check.

| Harness | Compaction | Fresh continuation |
| --- | --- | --- |
| Claude Code | Automatic. `--autocompact <tokens>` at launch from `context.root`. | Interactive: the user runs `/clear` and resumes. A `--bg` orchestrator: not supported. |
| Native Codex | Automatic. Not started by the skill. | A launched orchestrator sends `CONTINUE`, and the dispatcher starts a new run. Interactive: the user runs `/new` and resumes. |
| VS Code agent host | Unknown | Only with a non-nested `create_session`. Otherwise the user opens a new session. |
| Herdr (herdr-core) | Automatic in each session | A launched orchestrator sends `CONTINUE`, and the dispatcher starts a new one. Interactive: the provider file's command. |

Optional settings:

```json
{ "context": { "root": 250000, "worker": 120000, "margin": 2 } }
```

## Harnesses

| Harness | Providers | Detection |
| --- | --- | --- |
| Claude Code | Anthropic | `Agent` and `SendMessage` tools |
| Native Codex | OpenAI | `spawn_agent` and `wait_agent` tools |
| VS Code agent host | Anthropic, OpenAI | `host` server session tools |
| Herdr (herdr-core) | Anthropic, OpenAI | `HC_TERMINAL_ID` and a running `hc` server |

[evals/](https://github.com/dombrovsky/dombrovsky-claude-skills/blob/main/evals/README.md) holds the evaluations.

## Files

| File | Content |
| --- | --- |
| [SKILL.md](SKILL.md) | The procedure |
| [profiles.md](profiles.md) | The shared policy: profiles, check gates, assignments, substitutions, receipts, context lifecycle, run record, escalation |
| [providers/](providers/) | One file per provider: assignment + profile → model and effort, values per harness |
| [harnesses/](harnesses/) | One file per harness: tools, callbacks, leaf rule, metrics, context support, orchestrator launch. No model or provider values. `codex-launch.md` holds the Codex launch steps. |
| [prompts.md](prompts.md) | Prompt templates for workers, checkers and fixes |
| [scripts/](scripts/) | Each in sh and PowerShell: `state-id` for receipt state, `run-check` for a check and its receipt in one call, `codex-usage` for measured tokens per Codex agent, `codex-launch` for an independent Codex orchestrator |
| [agents/leaf.md](agents/leaf.md) | The leaf agent for Claude Code plugin installs |

## Add a provider or a harness

| Add | Steps |
| --- | --- |
| Provider | 1. Copy a file in `providers/`. 2. Fill every route cell with a model id and an effort. 3. Add a "Values per harness" row for each harness it runs in. 4. Add its file to the provider line in `orchestrate/SKILL.md` §2 and `dispatch/SKILL.md` §4. |
| Harness | 1. Copy a file in `harnesses/`. 2. Fill the tools, model and effort, leaf rule, metrics, context and launch sections. Write "Unknown" or "Not supported" for a capability you cannot show. 3. Add a detection row in `SKILL.md` §2 and in `dispatch/routing.md`. 4. Add a row to each provider file, and a section when the harness needs an agent command. 5. Add a row to "Harnesses". |

## Upgrade from 1.x

| 1.x | 2.0 |
| --- | --- |
| Tiers `small`, `medium`, `large` | Direct model and effort per assignment and profile |
| Host mode, agent mode | One file per harness |
| A checker is never weaker than the worker | The claim selects the checker |
| A checker at every stage boundary | Only in Deep |
| Host-mode workers may start helpers | No child delegates |

A plan file with a 1.x ledger still resumes. Read its `Tier / effort` cell as history, and route new
children by the table.
