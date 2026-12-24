# VS Code agent host

The tools come from the `host` server. Children are visible chats.

## Tools

| Job | Tool |
| --- | --- |
| Spawn | `create_session` without `relationship`, so the child is a nested chat |
| Callback | The child calls `send_message` to your address with `delivery: "queue"` |
| Read a report | `get_session_context` with `detail: "digest"`, `transcriptLimit: 1`. Page a shortened reply by `responseTurnId`. |
| Follow-up | `send_message` |
| List | `list_sessions` |
| Close | `archive_chat`, after acceptance. Keep a chat with an open question. |

## Callback address

Call `get_current_session`. In the main chat, use the `openLink` of the entry with `main: true`. In a
nested chat, use that chat's own `openLink`, the one with `?chat=<id>`. The bare session URI
delivers to the main chat.

## Model and effort

- Children run on the vendor of the parent session. `create_session` has no vendor parameter. If
  `get_current_session` does not state the vendor, ask the user once.
- Always pass `model`, in the form that the provider file gives. A wrong value gives
  `model must match an available model id or name for provider "<vendor>"`.
- `create_session` has no effort field. If the provider file gives an effort command:
  1. Send the command alone as the child's first message.
  2. After its first reply, send the task with `send_message`.
  3. If the level it reports is wrong, send the command once more. Then record what it reports.
- If the provider file gives no effort command, the child inherits effort. Follow the inherited
  effort rule in [profiles.md](../profiles.md#models-efforts-and-substitutions).
- On the first spawn of each model in a run, the child states its model id and effort in its first
  reply. Record them as `self-reported`. If the model or the vendor is wrong, archive the child and
  stop.

## Workspace

Omit `workspace` and `worktree` when the child works in your folder. A worktree leaves the output
outside the main checkout, so plan its merge.

## Leaf rule

Prompt only. A child session has the `host` tools and can start sessions. Call `list_sessions` once
for each batch of callbacks, before you accept any of them. A session that you did not start breaks
the rule.

Do not use an in-process subagent for a worker or a checker, because the user cannot see it.

## Context

| Capability | Support |
| --- | --- |
| Compaction | Unknown. The `host` tools offer none. |
| Fresh continuation | Only where "Launch an orchestrator" below works. Otherwise, at a stop, tell the user to open a new agent session and send `/orchestrate resume <plan file>`. |
| Children at a checkpoint | Child chats keep running after the old session stops. Running children are allowed. The new session sends each one its callback address once. |
| Metrics | None known. Record `unknown`. Decide compaction or continuation by the signals in the [context lifecycle](../profiles.md#context-lifecycle): context growth, stages done, work left. |

## Launch an orchestrator

A dispatcher can start one only if `create_session` offers a relationship that is not nested, and the
new session has the `host` tools. Otherwise, tell the user: open a new agent session, select the
model and effort, and send `/orchestrate <request>`.
