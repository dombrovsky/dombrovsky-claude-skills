# Native Codex: launch an orchestrator

Read this only to start, resume or continue an independent orchestrator.

The launcher needs the current Codex: it stops with "Update Codex" if `codex exec` has no `--effort`.

| Item | Rule |
| --- | --- |
| Launcher | [codex-launch.sh](../scripts/codex-launch.sh) in sh or bash, [codex-launch.ps1](../scripts/codex-launch.ps1) in PowerShell. Same options, same output. |
| Prompt | Write it to a file. The launcher sends the file on stdin, so `$orchestrate`, quotes and newlines reach Codex as written. Never put the prompt on a command line. |
| Run folder | The launcher makes a new one per launch under `--runs`, for example `<plan folder>/runs/`. Never reuse a result or an event file from another run. |
| Sandbox | Pass your own sandbox mode with `--sandbox`. Never pass a bypass flag. |
| Effort | `--effort`, checked against `codex exec --help` before the run starts |

## Start

1. Write the prompt file: `$orchestrate profile=<profile> <request>`, the constraints, and the
   autonomy level. Add: "You run non-interactively. At every stop for the user, end your turn with
   the callback line and `needs-user`."
2. Run the launcher with `exec_command`:

   ```text
   sh <skill>/scripts/codex-launch.sh --runs <plan folder>/runs --prompt-file <file>
     --workspace <repo> --sandbox <your mode> --model <model> --effort <effort>
   ```

   The orchestrator needs network access and writes to the Codex home. If your sandbox blocks
   either, set `sandbox_permissions: "require_escalated"` and a `justification` that names the
   model, the effort and the run folder. Do not set `prefix_rule`: approve this one command, not
   every `codex exec`.
3. Record the `run-dir:` line in the ledger at once. Record the `session-id:` line as soon as it
   appears. The launcher also writes it to `<run folder>/session-id` before the run ends.
4. Wait with `write_stdin` and the longest wait the tool allows. Do not edit the workspace while the
   orchestrator runs.
5. At `exit-code: 0`, read `<run folder>/result.md`. Its last line is the callback line. Run
   `codex-usage` with the session id for the run record. Do not read `events.jsonl` into your
   context.

## Stops, questions and recovery

| Event | Do |
| --- | --- |
| `needs-user` in the callback: a stage approval or a question | Ask the user. Only the user's own message is an approval. Put the answer in a new prompt file and resume. |
| `BLOCKED` without `needs-user` | Read the report. Re-scope in a new prompt and resume, or tell the user. |
| The user cancels | Send Ctrl+C with `write_stdin`, or stop the process. Record `cancelled` with the session id. |
| Exit code not 0, or the dispatcher stopped | Read `stderr.log` and `events.jsonl`. If `session-id` exists, resume. If not, the run did not start: launch again. |
| Resume | Run the launcher with `--resume <session id>` and the same `--model` and `--effort`. It makes a new run folder. |
| `CONTINUE` in the callback | Ask the user first if `needs-user` has a question. Then launch a new run, without `--resume`, with the same options and the prompt `$orchestrate resume <plan file>`, plus the answer. Record the old and the new session id. |

Inside `codex exec`, every approval request is rejected. The orchestrator works inside its sandbox
and reports `BLOCKED` when it needs more. It uses the user's Codex login and configuration.
`codex resume --include-non-interactive` shows the session to the user.

If the launch is not allowed or fails before a session id exists, give the user the command in
[codex.md](codex.md#command-for-the-user).
