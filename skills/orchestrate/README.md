# Orchestrate

An agent skill that runs multi-step work as an architect orchestrator. The orchestrator plans,
delegates each coherent outcome to a child session, reviews every result, and verifies the important ones with an
independent checker.

## What it does

- Keeps a plan file with a ledger: one row per child, with status, tier, effort and a receipt.
- Bundles related work and checks, reuses workers for fixes, and groups claims by review gate.
- Waits for completion callbacks instead of repeatedly reading active chats.
- Picks the cheapest model tier and effort that can meet each contract. It escalates one tier only
  when a review rejects for reasoning quality.
- Runs deterministic checks (tests, link checks, recounts) before it spends a checker session.
- Gives checkers only the contract, the output and the check results. It does not pass the worker's
  reasoning.
- Stops a fix loop after two rounds, or when the same finding fails twice.
- At the end, proposes a permanent fix for each failure class: a rule, a hook, a test or a tier change.

```mermaid
flowchart LR
    P[Plan + ledger] --> W[Worker]
    W --> R{Review}
    R --> S{Sensors}
    S -- fail --> F[Fix worker]
    S -- gate trips --> V[Checker]
    V --> T{Triage}
    T -- fix --> F
    F --> V
    T -- clean --> A[Accept]
    S -- no gate --> A
```

## Transports

| Mode | When | Children |
| --- | --- | --- |
| Host | The VS Code agent host `host` tools are available | Visible nested chats. Children report back with `send_message`. |
| Agent | Any other harness with an in-process subagent tool | Background subagents. The final report is the callback. |

## Providers

The skill works in abstract tiers (`small`, `medium`, `large`). [providers.md](providers.md) maps them
to models, effort settings and tools.

| Provider | Status |
| --- | --- |
| Anthropic (Claude) | Verified in host mode on Claude Code |
| OpenAI (GPT) | Mapping template. No run recorded yet. |

## Files

| File | Content |
| --- | --- |
| [SKILL.md](SKILL.md) | The procedure |
| [prompts.md](prompts.md) | Templates for worker, checker, fix and re-check prompts, plus receipt and callback blocks |
| [providers.md](providers.md) | Tier, effort and tool mapping per provider |

## Use

```text
/orchestrate <the goal, the stages, and where to write output>
```

The orchestrator shows the plan and the ledger, then waits for your go before the first spawn.
