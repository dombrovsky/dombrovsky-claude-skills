# OpenAI

## Routes

| Assignment | Economy | Balanced | Deep |
| --- | --- | --- | --- |
| `dispatch` | gpt-6-luna / low | gpt-6-luna / medium | gpt-6-luna / high |
| `orchestration` | gpt-6.2-sol / low | gpt-6.2-sol / medium | gpt-6.3-astra / high |
| `inventory` | gpt-6-luna / low | gpt-6-luna / low | gpt-6-luna / low |
| `exploration` | gpt-6-luna / medium | gpt-6-luna / medium | gpt-6.2-sol / medium |
| `mechanical-edit` | gpt-6-luna / low | gpt-6-luna / low | gpt-6-luna / low |
| `documentation` | gpt-6.1-terra / low | gpt-6.1-terra / medium | gpt-6.2-sol / medium |
| `implementation` | gpt-6.2-sol / low | gpt-6.2-sol / medium | gpt-6.3-astra / medium |
| `tests` | gpt-6-luna / medium | gpt-6.2-sol / medium | gpt-6.2-sol / high |
| `debugging` | gpt-6.2-sol / medium | gpt-6.2-sol / high | gpt-6.3-astra / high |
| `architecture` | gpt-6.2-sol / high | gpt-6.3-astra / high | gpt-6.3-astra / xhigh |
| `mechanical-verification` | gpt-6-luna / low | gpt-6-luna / low | gpt-6-luna / medium |
| `semantic-verification` | gpt-6.2-sol / medium | gpt-6.2-sol / medium | gpt-6.3-astra / high |
| `security-review` | gpt-6.3-astra / medium | gpt-6.3-astra / high | gpt-6.3-astra / xhigh |
| `fix` | gpt-6.2-sol / low | gpt-6.2-sol / medium | gpt-6.2-sol / high |
| `synthesis` | gpt-6.2-sol / low | gpt-6.2-sol / medium | gpt-6.3-astra / medium |

`gpt-6.1-terra` is documented for clear writing, visual understanding and computer use. It is not
documented for code, so the tables use it only for `documentation`.

## Capability order

Use this order to decide whether a model meets a route (see [profiles.md](../profiles.md#meet-a-route)).

| Rank | Family | Ids, newest first |
| --- | --- | --- |
| 1 | Luna | `gpt-6-luna`, `gpt-5.6-luna` |
| 2 | Terra | `gpt-6.1-terra` |
| 3 | Sol | `gpt-6.2-sol`, `gpt-6.1-sol`, `gpt-6-sol` |
| 4 | Astra | `gpt-6.3-astra`, `gpt-6.2-astra`, `gpt-6-astra` |

## Fallback

If a routed model is not offered, try the other ids of the same family, newest first. If none is
offered, ask the user. A model of a higher rank costs more. Use it only with the user's approval.

## Values per harness

| Harness | Model value | Effort |
| --- | --- | --- |
| Native Codex | The model id from the table | The spawn tool's `reasoning_effort` |
| Herdr | `-m <model id>` on the agent command ([Herdr](#herdr)) | `-c model_reasoning_effort="<effort>"` on the same command |
| VS Code agent host | The model's entry in the host's model list | No command is known. Effort is inherited. |

## Herdr

| Item | Value |
| --- | --- |
| Agent command | `codex --no-daemon -m <model> -c model_reasoning_effort="<effort>" "<first message>"` |
| Leaf restriction | None. Prompt only. A Codex child keeps `spawn_agent`. |
| Verify model and effort | `hc read <name> --lines 0` after start. Read the model and effort from the Codex start screen. If they are not shown, record `requested`. |
| Effort override | None known |
| Skill command | `$orchestrate` |
| Fresh continuation | `/new`, then `$orchestrate resume <plan file>` |
| Allow rule for `hc run` | Follow the user's Codex approval settings. Do not change them. |
| Usage source | Rollout files under `<CODEX_HOME>/sessions`, with [codex-usage](../scripts/codex-usage.sh) per session id |

- Codex must run with `--no-daemon`, or its commands run outside hc.
- The `hc` leaf check cannot see native subagents of a Codex child. Use the `nested:` line of
  `codex-usage` for its session.
- Before the first run, check the agent command against `codex --help` and the start screen.
