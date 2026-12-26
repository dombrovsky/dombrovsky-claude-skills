# Anthropic

## Routes

| Assignment | Economy | Balanced | Deep |
| --- | --- | --- | --- |
| `dispatch` | haiku / low | haiku / medium | haiku / high |
| `orchestration` | sonnet / low | sonnet / medium | opus / high |
| `inventory` | haiku / low | haiku / low | haiku / low |
| `exploration` | haiku / medium | haiku / medium | sonnet / medium |
| `mechanical-edit` | haiku / low | haiku / low | haiku / low |
| `documentation` | haiku / medium | sonnet / low | sonnet / medium |
| `implementation` | sonnet / low | sonnet / medium | opus / medium |
| `tests` | haiku / medium | sonnet / medium | sonnet / high |
| `debugging` | sonnet / medium | sonnet / high | opus / high |
| `architecture` | sonnet / high | opus / high | opus / xhigh |
| `mechanical-verification` | haiku / low | haiku / low | haiku / medium |
| `semantic-verification` | sonnet / medium | sonnet / medium | opus / high |
| `security-review` | opus / medium | opus / high | opus / xhigh |
| `fix` | sonnet / low | sonnet / medium | sonnet / high |
| `synthesis` | sonnet / low | sonnet / medium | opus / medium |

The names are family aliases. The harness resolves each to a version.

## Capability order

Use this order to decide whether a model meets a route (see [profiles.md](../profiles.md#meet-a-route)).

| Rank | Family | Alias |
| --- | --- | --- |
| 1 | Haiku | `haiku` |
| 2 | Sonnet | `sonnet` |
| 3 | Opus | `opus` |

## Fallback

The harness resolves an alias to a version, so there is no list of versions to try. If an alias is
not offered, ask the user. A model of a higher rank costs more. Use it only with the user's
approval.

## Values per harness

| Harness | Model value | Effort |
| --- | --- | --- |
| Claude Code | `haiku`, `sonnet`, `opus` | The spawn tool's effort value |
| Herdr | `--model haiku`, `--model sonnet`, `--model opus` on the agent command ([Herdr](#herdr)) | `--effort <level>` on the same command |
| VS Code agent host | `@provider=anthropic:haiku`, `@provider=anthropic:sonnet`, `@provider=anthropic:opus` | First message `/effort <level>` alone |

- In the VS Code agent host, raw model ids fail validation. A display name can route to another
  provider that lists the same model.
- A model that does not support a level runs at the highest level it supports below it.

## Herdr

| Item | Value |
| --- | --- |
| Agent command | `claude --model <model> --effort <effort> --disallowed-tools Agent Workflow -- "<first message>"` |
| Leaf restriction | `--disallowed-tools Agent Workflow` removes native subagents and workflows |
| Verify model and effort | `hc read <name> --lines 0`. The start banner reads `<Model> <version> with <effort> effort`. |
| Effort override | `CLAUDE_CODE_EFFORT_LEVEL` wins over `--effort` |
| Skill command | `/orchestrate`, or `/orchestrate:orchestrate` from a plugin |
| Fresh continuation | `/clear`, then `/orchestrate resume <plan file>` |
| Allow rule for `hc run` | `Bash(hc run:*)` and `Bash(MSYS_NO_PATHCONV=1 hc run:*)` in `permissions.allow` |
| Usage source | `~/.claude/projects/<cwd slug>/<session id>.jsonl`. Each assistant line has `message.usage`. Count distinct `message.id` values for requests. |

- `--disallowed-tools` takes several values. End it with `--`, or the first message becomes a tool
  name.
- Auto mode can deny an `hc run` that starts agents, as "Undermining Oversight". The allow
  rule prevents that. Only the user adds it.

## Version pins

On Amazon Bedrock, Google Vertex AI or Microsoft Foundry, an alias can lag behind the newest model.
Pin each family in the user's `settings.json` `env`: `ANTHROPIC_DEFAULT_OPUS_MODEL`,
`ANTHROPIC_DEFAULT_SONNET_MODEL`, `ANTHROPIC_DEFAULT_HAIKU_MODEL`. Pin only models that the
installed harness version recognizes.
