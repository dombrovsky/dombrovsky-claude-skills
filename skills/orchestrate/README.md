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

Optional settings:

```json
{ "context": { "root": 250000, "worker": 120000, "margin": 2 } }
```

## Tested

[evals/](https://github.com/dombrovsky/dombrovsky-claude-skills/blob/main/evals/README.md) holds the evaluations. "Simulated" means a real harness on scripted
input, or a real model on a dry run. It is not runtime compatibility.

| Harness | Provider | Evidence | Status |
| --- | --- | --- | --- |
| Claude Code 2.1.355 | Anthropic | Runtime | Child model selection, plugin leaf agent without the `Agent` tool, independent `--bg` session with a child and a callback, benchmark below. The applied child effort is not reported back. |
| Native Codex 0.180.0 | OpenAI | Simulated | Spawn with model and effort, invalid values, nested spawn detection, `$dispatch` loading. The launcher scripts in sh and pwsh: literal prompt, model and effort, run folders, early session id, kill and resume. Request overhead, and `codex-usage` on real rollout files. No run with a live OpenAI model. |
| Native Codex 0.180.0 | OpenAI | Not verified | The launch through a sandbox escalation. On the test machine every sandboxed command was blocked, `echo` included. |
| Native Codex before 0.180.0 | OpenAI | Simulated | Not supported. The launcher refuses a Codex without `exec --effort`. |
| VS Code agent host | Anthropic | Runtime, skill 1.1.0 | Not rerun for 2.0.0 |
| VS Code agent host | OpenAI | None | Unverified |

### Results, 2026-12-24

| Eval | Result |
| --- | --- |
| Static: skill files | 60 of 60 checks pass, with the Codex 0.180.0 model catalog |
| Static: state id and run-check | 36 of 36 checks pass, sh and PowerShell. The executable bit on disk is skipped on NTFS. |
| Static: telemetry | 22 of 22 checks pass, `codex-usage` in Python and PowerShell 7. Same output in Windows PowerShell 5.1, checked by hand. |
| Simulated: Codex contract, launcher, overhead | 40 of 40 checks pass, Codex 0.180.0 |
| Simulated: dry run | Skills 2.1.0: 34 of 37 in one full pass, 1.28 USD. Not rerun for 2.2.0, and one case expectation changed with the Deep cells. The 3 failures: one grader regex too strict, and two new cases whose facts did not name the vendor. After the fixes, each of the 3 cases passes 3 of 3. |
| Simulated: dry run, earlier passes | Found 7 gaps, now fixed: the meet rule, repo config reading, reading `routing.md`, route override order, a stronger model handing work down, a dispatcher at Economy effort ignoring an override, and `--resume` on `CONTINUE` |
| Runtime: Claude Code | 4 of 4 checks pass, with per-request usage in `stream-json`. Not rerun. |

### Efficiency evidence

Two earlier Codex runs set the problem. A long orchestrate 1.x run used about 13.7 M input tokens in
37 requests, 97% cached, with 4.2 K output. A fresh orchestrate 2.0 smoke test used 499,683 input
tokens, while its one worker used 17,520.

Codex 0.180.0 request payload before any work, measured on the scripted server, in bytes of JSON:

| Part | Root | Leaf | Set by |
| --- | --- | --- | --- |
| Base instructions | 26,365 | 18,147 | Harness |
| Tool schemas | 21,904 | 19,442 | Harness |
| Skill list (all installed skills) | 5,256 | 5,256 | Harness; our two descriptions are 712 of it, 1,081 before |
| Multi-agent and environment | 3,832 | 4,029 | Harness |
| `$dispatch` injects `SKILL.md` | 7,867 | none | This skill |
| Total | 66,816 | 48,784 | |

- Every request carries this payload again. Harness text that a skill cannot change is 87% of it at
  the root and 99% at a leaf. So the request count, not the skill size, drives most of the cost.
- The smoke-test worker's 17,520 tokens fit about one leaf request. The orchestrator's ratio of
  28.5 fits many requests at a larger context. The smoke test left no per-request record, so this
  fit is an inference, not a measurement. `codex-usage` now records it.

Skill text that each route loads (`measure_load.py --ref a88b518`, Codex and OpenAI files, bytes; after = 2.2.0):

| Route | Before | After |
| --- | --- | --- |
| Dispatch, trivial task | 20,642 | 7,890 |
| Dispatch, direct after the full lookup | 20,642 | 23,769 |
| Dispatch, one agent | 39,047 | 40,567 |
| Orchestrator setup | 44,670 | 44,891 |

Dispatch decision in the dry run, median of 3, skills 2.1.0, Claude Code, Haiku / medium. Input tokens include
cached input. This measures the routing decision only, not the work:

| Case | Before: turns, input tokens | After: turns, input tokens |
| --- | --- | --- |
| Typo, Haiku low | 5, 45,458 | 3, 39,997 |
| Typo, Codex facts, no config | 5, 45,761 | 1, 19,677 |
| TODO inventory, Haiku low | 6, 45,751 | 3, 40,100 |
| Debugging, Haiku medium (control) | 5, 45,684 | 5, 46,609 |
| Typo, user config `deep` | 3, 45,681 | 4, 47,862 |
| Debugging, Codex facts | 5, 45,879 | 4, 47,851 |

- Trivial tasks need 12% to 57% fewer input tokens to reach the decision.
- Other routes need 2% to 5% more, from the longer `SKILL.md`.
- The routes chosen did not change.

### Benchmark

Claude Code 2.1.355, [evals/benchmark](https://github.com/dombrovsky/dombrovsky-claude-skills/blob/main/evals/benchmark/bench.py). The same prompt, model and
effort per task. Hidden tests were added after each run. One run per arm, so this is no general
efficiency claim. The 1.1.0 arm started with `/orchestrate`, version 2 with `/dispatch`.

| Task, session model | Arm | Route | Children | Wall time | Cost (USD) | Hidden + own tests |
| --- | --- | --- | --- | --- | --- | --- |
| Small bug fix, Haiku / medium | 1.1.0 | Direct | 0 | 21 s | 0.01 | 9 of 9 pass |
| | 2 | Direct | 0 | 25 s | 0.01 | 9 of 9 pass |
| Cohesive feature, Haiku / medium | 1.1.0 | Direct | 0 | 71 s | 0.02 | 38 of 38 pass |
| | 2, two runs | One agent, `sonnet / medium` | 1 | 81 s, 88 s | 0.10, 0.10 | 33 of 33, 42 of 42 pass |
| Cross-component change, Opus / high | 1.1.0 | Worker + checker | 2 | 759 s | 2.46 | 50 of 50 pass |
| | 2 | Direct + `sonnet / medium` checker | 1 | 358 s | 1.31 | 46 of 46 pass |

| Task | Arm | Tokens: uncached input / cached input / output / thinking |
| --- | --- | --- |
| Small bug fix | 1.1.0 | 32,932 / 123,602 / 2,144 / 479 |
| | 2 | 19,407 / 157,676 / 3,177 / 1,176 |
| Cohesive feature | 1.1.0 | 45,755 / 263,234 / 14,800 / 7,977 |
| | 2 | Not recorded |
| Cross-component change | 1.1.0 | 230,590 / 1,532,902 / 69,046 / 25,847 |
| | 2 | 99,542 / 1,515,002 / 33,495 / 2,630 |

- The cohesive feature costs more in version 2. The route sends `implementation` to Sonnet instead
  of doing it on Haiku. This is the intended trade.
- The benchmark ran before the stricter meet rule and the single check owner. Neither changes these
  three routes: each session model meets or misses its route by rank and effort alike, and no run
  checked twice.
- A first pass of the small tasks failed for a harness reason: Claude Code refused edits under the
  8.3 short temp path. The runner now uses long paths.

## Files

| File | Content |
| --- | --- |
| [SKILL.md](SKILL.md) | The procedure |
| [profiles.md](profiles.md) | The shared policy: profiles, check gates, assignments, substitutions, receipts, context lifecycle, run record, escalation |
| [providers/](providers/) | One file per provider: assignment + profile → model and effort, values per harness |
| [harnesses/](harnesses/) | One file per harness: tools, callbacks, leaf rule, metrics, context support, orchestrator launch. `codex-launch.md` holds the Codex launch steps. |
| [prompts.md](prompts.md) | Prompt templates for workers, checkers and fixes |
| [scripts/](scripts/) | Each in sh and PowerShell: `state-id` for receipt state, `run-check` for a check and its receipt in one call, `codex-usage` for measured tokens per Codex agent, `codex-launch` for an independent Codex orchestrator |
| [agents/leaf.md](agents/leaf.md) | The leaf agent for Claude Code plugin installs |

## Add a provider or a harness

| Add | Steps |
| --- | --- |
| Provider | 1. Copy a file in `providers/`. 2. Fill every route cell with a model id and an effort. 3. Add a "Values per harness" row for each harness it runs in. 4. Add its file to the provider line in `orchestrate/SKILL.md` §2 and `dispatch/SKILL.md` §4. |
| Harness | 1. Copy a file in `harnesses/`. 2. Fill the tools, model and effort, leaf rule, metrics, context and launch sections. Write "Unknown" or "Not supported" for a capability you cannot show. 3. Add a detection row in `SKILL.md` §2 and in `dispatch/routing.md`. 4. Add a row to each provider file. 5. Add a row to "Tested". |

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
