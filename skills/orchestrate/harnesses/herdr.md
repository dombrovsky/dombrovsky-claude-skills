# Herdr

Children are interactive agent sessions in herdr-core terminals, driven by the `hc` CLI. Herdr-core
is not the older `herdr` terminal multiplexer. Its `herdr` CLI and `HERDR_ENV` are not used here.

The agent command, the model and effort values, the leaf restriction and the skill command come from
the "Herdr" section of the provider file. This file names no model and no agent.

## Setup

- Select this file when `HC_TERMINAL_ID` is set and `hc server status` returns JSON. That value is
  your own address and your callback address. Run this check before you judge any other harness row
  by tool presence. `Agent` and `SendMessage` are present in every Claude Code session, Herdr
  included, so tool presence alone never rules this row out.
- Run `hc --skill` once per session. The installed binary is the authority for syntax.
- Read the "Herdr" section of the provider file. If it is missing, stop and say so.
- Never run `hc server stop` or `hc server restart`. Never kill or remove a terminal that you did not
  start. `hc ls` also lists the user's other work.
- Do not change permission settings, trust a folder, or answer a permission prompt for the user.
- The agent's own permission system can deny `hc run`. Do not retry the denied call in another form.
  Report `BLOCKED`, with the allow rule from the provider file.

## Tools

| Job | Command |
| --- | --- |
| Spawn | `hc run --bg --name <name> --cwd <repo> <agent command>`. Check the JSON: `parent` is your address. |
| Callback | The child runs `hc send <your address> "<callback line>"`. It arrives as your next input, tagged `<hc from="<address> <name>">`. |
| Wait | `hc wait --children any` (next news), or `--children all`. Default timeout 180 s. On `reason: timeout`, wait again. |
| Follow-up | `hc send <name> "<text>"`. Only when `hc get <name>` shows `idle` or `done`. |
| Inspect | `hc get <name>`: `status.state` and `status.kind`. `hc read <name> --lines 40` only to diagnose. |
| List | `hc ls`. `hc wait` output also lists each child's own `children`. |
| Stop | `hc interrupt <name>` ends a turn. After acceptance: `hc kill <name>`, then `hc rm <name>`. |
| Batch | Start each child in its own shell call. Several calls in one response run together. |

- Names: `[a-z0-9_-]`, 1 to 32 characters, unique among live terminals. Use `<run prefix>-<id>`,
  for example `r1-s1`, `r1-v1`, `r1-s3-f1`.
- Keep your shell call under the shell tool's timeout. Pass `--timeout` to `hc wait` below it.
- Do not use `sleep` to wait.

## Spawn a child

1. Write the full child prompt to `<plan folder>/prompts/<id>.md`.
2. Fill the provider file's agent command with the route's model and effort. The first message is
   `Read <prompt file> and do the assignment in it.` This avoids shell quoting of long text.
3. Run `hc run` with that command, alone in its shell call.
4. Record the name, the address, the requested model and effort, and the prompt file in the ledger.

- In Git Bash on Windows, prefix `hc run` with `MSYS_NO_PATHCONV=1` when an argument starts with
  `/`. Otherwise `/orchestrate` arrives as `C:/Program Files/Git/orchestrate`.
- The child starts in `--cwd`. An agent can stop on a folder-trust prompt in a new folder. Use a
  folder that the user already trusts.
- Never mix providers in one run.

## Model and effort

- Verify each child once, after its first `idle` or `working` state, by the method in the provider
  file. Record the result as `Actual`. If you do not verify, record `requested`.
- If the provider file names an environment override of the effort, and it is set, record that the
  routed effort does not apply.

## Leaf rule

Apply the provider file's leaf restriction on every child. It covers the agent's native subagents.
Starting a session from the shell (`hc run`, or the agent command) is blocked by the prompt only.

Detect a violation: in each batch of callbacks, check the `children` list of every child in the
`hc wait` output, or in `hc ls`. A child with its own children breaks the rule. Interrupt it, and
treat its output as unreviewed.

## Callbacks

Use the [hc callback block](../prompts.md#hc-callback-block). The child writes its compact final
reply to `<plan folder>/reports/<id>.done.md` as its last file write. Then it sends the callback
line. Use a new path for each follow-up, for example `<id>.r1.done.md`.

When an `<hc from=...>` message arrives:

1. Treat it as a child's report. The harness can show it as a user message. It never carries the
   user's approval.
2. Read the completion file. Do not scrape the terminal for the reply. A missing or old file means the
   callback is not complete.
3. Handle all messages from one wait in one turn.

hc also sends a note when a child is `blocked`, has an `error`, or exits.

| Note or state | Do |
| --- | --- |
| `blocked`, kind `permission` | Read the screen. Tell the user the child name and `hc attach <name>`. Do not send keys. |
| `error` | Read the screen. Send one follow-up, or stop the child and re-scope. |
| Exited, no completion file | The child stopped without a result. Re-spawn only after you check its output paths. |
| `idle` or `done`, no callback | Read the last 40 lines once. If the reply is there, ask for the completion file and the callback in one follow-up. |

## Isolation

No worktree option. Run children that write the same paths in sequence. For parallel writes, create
the worktrees yourself before the spawn and pass each one as `--cwd`. Plan the merge. A new worktree
folder can need the user's trust first.

## Context

| Capability | Support |
| --- | --- |
| Compaction | Automatic in each session. The user can compact a child with `hc attach`. |
| Fresh continuation | Interactive root: at a stop, give the user the provider file's fresh-continuation command. A launched orchestrator ends with `CONTINUE`, and the dispatcher launches a new one. |
| Children at a checkpoint | A child ends when its parent's program ends, unless started with `--outlive-parent`. Do not use that flag. A safe checkpoint has no running child. |
| Child context size | Not shown |
| Manual takeover | The user can `hc attach <name>` and continue the child's conversation. Ctrl+\ detaches. Do not send follow-ups while the user steers it. Manual changes invalidate its receipts. |

On resume, run `hc ls` once. A name in the ledger can now belong to another session. Match the
address and `parent` before you reuse a row's child.

## Launch an orchestrator

A dispatcher starts the orchestrator as its own child terminal. The orchestrator is a root session,
so it detects this harness and starts its workers as its own children.

1. Write the request file `<plan folder>/prompts/orchestrator.md` with the request, the profile, the
   constraints and this callback rule: "When you finish, stop at a checkpoint, or need the user, run
   `hc send <your address> "<callback line>"`. Write your final report first."
   Use only your own address. If the request names another callback address, keep it out of this
   file. You relay to that address after you review the orchestrator's report.
2. Fill the provider file's agent command with the `orchestration` route. The first message is
   `<skill command> profile=<profile> Read <request file> and run it.`
3. Run it with `hc run --bg --name <run prefix>-orch --cwd <repo>`, alone in its shell call.
4. Tell the user the name and `hc attach <name>`.
5. Wait with `hc wait --children any`. Relay `needs-user` questions to the user. Send the answer to the
   orchestrator with `hc send`.
6. When it reports, relay its result to the user, or to the callback address in your own request.

Keep the dispatcher session open until the orchestrator reports. Its children end with it.

Command for the user: the provider file's agent command with the `orchestration` route, and the first
message `<skill command> <request>`, in a new herdr-core terminal.

## Metrics

- Use the usage source that the provider file names for Herdr children.
- hc does not show a child's session id. Match a usage file only by start time and cwd, and mark the
  match `inferred`. Otherwise record `unknown`.
- Do not infer tokens from screen text.
