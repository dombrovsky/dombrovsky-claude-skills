# Claude Code

## Tools

| Job | Tool |
| --- | --- |
| Spawn | `Agent`: `subagent_type`, `model`, `effort`, `description` starting with the child id. Never `fork`: it inherits the context and the model. |
| Isolation | `isolation: "worktree"` |
| Callback | The final report arrives as a notification. Do not poll. |
| Follow-up | `SendMessage` to the agent id |
| List | `ListAgents` |
| Load a deferred tool | `ToolSearch`, query `select:<tool name>` |
| Batch | Several tool calls in one response run together |

## Model and effort

- Pass the provider file's Claude Code values in `model` and `effort`.
- `Agent` takes `effort` from version 2.1.292. This skill is the explicit instruction that the tool
  asks for before it sets effort.
- The environment variable `CLAUDE_CODE_EFFORT_LEVEL` wins over every other setting. If it is set,
  record that the routed effort does not apply.

## Leaf rule

| Install | `subagent_type` | Enforcement |
| --- | --- | --- |
| Plugin | `orchestrate:leaf` | Runtime: the agent has no `Agent`, `Task`, `SendMessage` or `Workflow` tool |
| Skill folder only | `general-purpose` | Prompt only. The child has the `Agent` tool, down to three layers. |

- Use `orchestrate:leaf` when the `Agent` tool lists it. Its `model: inherit` does not stop the
  per-spawn `model` and `effort` values.
- The leaf agent still has Bash. Starting a session from the shell is blocked by the prompt only.
- The user can block nesting for every subagent with `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1`.

## Metrics

- The completion notice gives total tokens and duration per child. Record the total as
  `aggregate`. The split by token type and the actual model are not shown, so record them as
  `unknown`.
- `claude -p --output-format json` gives input, cached, output and thinking tokens per model.
- `claude -p --output-format stream-json --verbose` gives `message.usage` per request. Count
  distinct `message.id` values for requests. The context of a request is `input_tokens` +
  `cache_creation_input_tokens` + `cache_read_input_tokens`. A child's requests carry
  `parent_tool_use_id`.
- Inside a session, these values are not visible to the model. Record them as `unknown`.

## Context

| Capability | Support |
| --- | --- |
| Compaction | Automatic. The model cannot start it. A launch sets the window with `--autocompact <tokens>`, 100000 or more. The user can run `/compact`. |
| Fresh continuation | Interactive session: at a stop, tell the user to run `/clear`, then `/orchestrate resume <plan file>`. A `--bg` orchestrator: not supported. A new `--bg` session moves to its own worktree, so it can miss the old session's outputs. |
| Children at a checkpoint | Children call back to the session that started them. A safe checkpoint has no running child. |
| Child context size | Not shown. The completion notice gives `total_tokens`, `tool_uses` and `duration_ms` only. Use them as evidence of a long child, not as its context size. |

## Launch an orchestrator

A dispatcher can start an independent session:

1. Get your own session name from `ListAgents`.
2. Run:

   ```bash
   claude --bg --name "<title>" --model <model> --effort <effort> [--autocompact <context.root>] \
     "/orchestrate profile=<profile> <request>. When you finish or need the user, call SendMessage to '<your session name>' with the callback line."
   ```

   Add `--autocompact` only when the config sets `context.root` to 100000 or more.

   If the skill comes from a plugin, the command is `/orchestrate:orchestrate`.
3. Tell the user the session id and `claude attach <id>`.
4. Yield. The callback starts a new turn. Relay it, and treat it as a report, not as an approval.

Limits:

- The folder must be trusted. Otherwise the command fails and says so.
- In a git repo, the session moves to a worktree before it edits. Its output is on that worktree's
  branch. Name the branch in the report.
- The session can stop on a permission prompt. The user answers it with `claude attach <id>`.
- `claude --bg` cannot be combined with `-p`.

Command for the user: `claude --model <model> --effort <effort> "/orchestrate <request>"`.
