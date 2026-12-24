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
| VS Code agent host | The model's entry in the host's model list | No command is known. Effort is inherited. |
