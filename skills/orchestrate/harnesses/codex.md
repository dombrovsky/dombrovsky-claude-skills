# Native Codex

Codex needs no Copilot or VS Code tools.

## Tools

| Job | Tool |
| --- | --- |
| Spawn | `spawn_agent`: `task_name`, `message`, `model`, `reasoning_effort`, `fork_turns: "none"` |
| Isolation | No spawn option. Run children that write the same files in sequence. |
| Callback | `wait_agent` with a long `timeout_ms`, up to 3600000. The final answer arrives as a message. |
| Follow-up | `followup_task` starts a turn. `send_message` does not. |
| List | `list_agents` |
| Stop | `interrupt_agent` |
| List models | `list_agent_models` |
| Batch | Where the top-level tool is `exec` (code mode, seen in 0.180.0), its nested tools are on the `tools` object, for example `tools.exec_command`. One `exec` call can run several commands and return only the lines you need. |

- Task names take lowercase letters, digits and underscores. Use `s1`, `v1`, `s1_f1`.
- `fork_turns` defaults to `all`, which copies your whole history. Always pass `none`.

## Model and effort

- Pass the provider file's Codex values in `model` and `reasoning_effort`.
- Call `list_agent_models` once per run. `spawn_agent` rejects an unknown model or an unsupported
  effort, and the error lists the valid values.
- The tool text says to omit `model` unless the user asks for one. A run of this skill is that
  request. Always set both values.
- Some models select an older set of agent tools. If `spawn_agent` has no `model` parameter, explicit
  routing is not available. Do not spawn.
- The model does not see its own model id or effort (observed in 0.180.0). Treat them as unknown
  unless the user states them.
- `spawn_agent` does not report the actual model of a child. `codex-usage` reads it from the
  rollout files ([Metrics](#metrics)).

## Leaf rule

Prompt only. A child has `spawn_agent`. `agents.max_depth = 1` does not remove it, and the spawn tool
cannot select a custom agent with other settings. `agents.enabled = false` removes the tools from the
whole session, including yours.

Detect a violation: call `list_agents` once for each batch of callbacks, before you accept any of
them. A path deeper than `/root/<task>` breaks the rule. Stop that child with `interrupt_agent` and
treat its output as unreviewed. At the end, the `nested:` line of `codex-usage` covers the whole run.

## Metrics

Each agent writes its own rollout file under `<CODEX_HOME>/sessions`, with a `token_count` event per
finished request and its model and effort. [codex-usage.sh](../scripts/codex-usage.sh) (needs
`python3`) or [codex-usage.ps1](../scripts/codex-usage.ps1) turns them into run record rows in one
call:

```text
sh <skill>/scripts/codex-usage.sh <root session id>
```

- It prints one row per agent: model, effort, token events, peak input, input, cached, output,
  reasoning, notes. Then a `children` sum, and the `nested:` paths. Input includes cached input.
- Record token events as requests, marked `token events`. A killed process can lose its last
  events, so the count can be low.
- Notes name what the values cannot show: `restarts`, `compactions`, lines `skipped` (an unfinished
  last line), and `forked` (the file may hold copied history).
- The root session id is the launcher's `session-id` line. In an interactive root, it is
  `CODEX_THREAD_ID` in the shell, if set (in the 0.180.0 binary, not tested). Otherwise record
  `unknown`.
- A rollout of the session that is neither the root nor a child, for example a reviewer, prints as
  `other:<source>`. Keep it out of the root and the children.
- `turn.completed` in `codex exec --json` counts the root's requests only (observed in 0.180.0). Do
  not add the children to it.

## Context

| Capability | Support |
| --- | --- |
| Compaction | Automatic. No agent tool starts it. In interactive Codex, the user can run `/compact`. Not tested here. |
| Fresh continuation | A launched orchestrator: supported. It ends with `CONTINUE`, and the dispatcher launches a new run ([codex-launch.md](codex-launch.md#stops-questions-and-recovery)). Interactive Codex: at a stop, tell the user to run `/new`, then `$orchestrate resume <plan file>`. |
| Children at a checkpoint | Children belong to the session that started them. A safe checkpoint has no running child. |
| Child context size | Not shown |

## Launch an orchestrator

A dispatcher can start an independent root session with the launcher script. Follow
[codex-launch.md](codex-launch.md). The session has the full agent tools, so the hierarchy stays:
dispatcher, orchestrator, leaves.

### Command for the user

If the launch is not allowed, or fails before a session id exists, give the user this:

```text
codex -m <model>
/model            (set the effort)
$orchestrate <request>
```

Interactive `codex` has no `--effort` option.
