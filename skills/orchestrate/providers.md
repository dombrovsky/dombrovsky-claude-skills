# Provider mappings

[SKILL.md](SKILL.md) works in abstract tiers (`small`, `medium`, `large`) and effort levels. This
file maps them to each provider's models and tools. Add a section to support a new provider.

On the first run with a provider, the orchestrator confirms the mapping against the host's model
list and records it in the plan file. A host error such as
`model must match an available model id or name for provider "<vendor>"` means the value is wrong.

## Anthropic (Claude)

Status: verified in host mode on Claude Code. Agent mode has no end-to-end run recorded.

### Anthropic tiers

| Tier | Family | Host mode `model` | Agent mode `model` |
| --- | --- | --- | --- |
| `small` | Haiku | `@provider=anthropic:haiku` | `haiku` |
| `medium` | Sonnet | `@provider=anthropic:sonnet` | `sonnet` |
| `large` | Opus | `@provider=anthropic:opus` | `opus` |

- Use the `@provider=anthropic:` selector in host mode. A host that also offers Claude models
  through another provider lists each model twice. A display name can then route to the other
  provider.
- Raw model ids fail host validation. Display names validate, but may route to another provider.
- On Amazon Bedrock, Google Vertex AI or Microsoft Foundry, the family aliases resolve to Claude
  Code's built-in defaults, which can lag behind the newest model. Pin each family in the user's
  `settings.json` `env`: `ANTHROPIC_DEFAULT_OPUS_MODEL`, `ANTHROPIC_DEFAULT_SONNET_MODEL`,
  `ANTHROPIC_DEFAULT_HAIKU_MODEL`. Pin only models the installed Claude Code version recognizes.
  A `[1m]` suffix on a pin selects the 1M context window where the model has it.

### Anthropic effort

| Mode | How |
| --- | --- |
| Host | First message `/effort <level>` alone, then the task by `send_message` |
| Agent | The `Agent` tool's `effort` parameter |

Levels: `low`, `medium`, `high`, `xhigh`, `max`. `max` is the maximum level in §3a.

### Agent-mode tools (Claude Code)

| Job | Tool |
| --- | --- |
| Spawn | `Agent`, `subagent_type: "general-purpose"`, never `fork` |
| Worktree | `isolation: "worktree"` |
| Follow-up | `SendMessage` to the agent id |
| List | `ListAgents` |
| Tool loading | `ToolSearch`, query `select:<tool name>` |

## OpenAI (GPT)

Status: unverified. No run has been recorded. Fill the cells on the first run and record them in
the plan file.

### OpenAI tiers

| Tier | Choose | Host mode `model` | Agent mode `model` |
| --- | --- | --- | --- |
| `small` | The host's smallest current GPT model, usually a `mini` variant | The display name from the host's model list | Per harness |
| `medium` | The current general GPT model | The display name from the host's model list | Per harness |
| `large` | The current top reasoning GPT model | The display name from the host's model list | Per harness |

- In a VS Code agent host, GPT models run under the Copilot vendor. Start every child as a Copilot
  agent session.
- Use a provider selector if the host lists the same model under more than one provider.

### OpenAI effort

- GPT reasoning models take a reasoning-effort setting (`low`, `medium`, `high`, and on some models
  more levels). How a child session sets it depends on the harness. Check the harness's commands or
  settings on the first run.
- If no per-child setting exists, the child inherits effort. Tier by model only, and say so in the
  first report.

### OpenAI agent-mode tools

- Use the harness's in-process subagent tool if it has one. It must accept a model, return an id,
  and report back when the child finishes.
- If the harness has no such tool, agent mode is not available. Use host mode.

## Adding a provider

Copy the OpenAI section and fill in:

1. A model for each tier, in host-mode and agent-mode form.
2. How to set effort per child, and the provider's maximum level.
3. The agent-mode tool for each job: spawn, follow-up, list.
4. Any routing quirk, such as one model listed under two providers.
