# Routing

Read this only for the one-agent route, the orchestrate route, or an independent check.

## Find the harness

Test the rows in order. Take the first match. Run each test; tool presence alone never skips a row.

| Priority | Harness | Test | Harness file in the `orchestrate` skill |
| --- | --- | --- | --- |
| 1 | Herdr | Shell: `HC_TERMINAL_ID` is set and `hc server status` returns JSON | [herdr.md](../orchestrate/harnesses/herdr.md) |
| 2 | VS Code agent host | Tools `create_session`, `send_message`, `get_current_session` from a `host` server | [vscode-host.md](../orchestrate/harnesses/vscode-host.md) |
| 3 | Claude Code (fallback) | Tools `Agent` and `SendMessage` | [claude-code.md](../orchestrate/harnesses/claude-code.md) |
| 4 | Codex | Tools `spawn_agent` and `wait_agent` | [codex.md](../orchestrate/harnesses/codex.md) |
| 5 | None | No test matched | No delegation. If your model meets the route, do the work directly. If not, tell the user, and give the route model. |

Herdr takes its values from the provider file's "Herdr" section.
Read the harness file. Spawn every child as a leaf, with the runtime restriction that the file
names.

## Spawn a child

1. Take the model and the effort from the route you resolved. Check that the harness offers them.
   If not, follow the substitution rules in
   [profiles.md](../orchestrate/profiles.md#models-efforts-and-substitutions). Ask the user before
   any substitution that costs more.
2. Pass the model and the effort explicitly, in the form that the provider file gives for the
   harness. If the harness cannot set the model, do not spawn. Report the limit.
3. Use this prompt, and the receipt block from [prompts.md](../orchestrate/prompts.md#receipt-block):

   ```text
   You are a dispatched agent. Do this assignment yourself. Do not spawn agents or start sessions.
   Load first: <the instruction files and skills that apply>
   Task: <the user's request, with every constraint they gave>
   Context: <paths and facts you already found>
   Done means: <checkable criteria, and the commands that check them>
   Do not commit, push or send anything outward unless the task says so.
   Final reply: what changed (paths), open doubts, then the receipt block.
   ```

## One agent

1. Spawn one child (above) for the assignment.
2. When it reports, read the diff. Compute the state id with the same scope and excludes as the
   receipt, and compare. If the state id and the inputs match, reuse the receipts. Run only the checks that are missing or no
   longer valid.
3. Send corrections to the same child or to a fresh one, by the reuse rule in the
   [context lifecycle](../orchestrate/profiles.md#context-lifecycle). Stop at the profile's
   fix-round limit.
4. Return to the dispatch skill. Its §6 decides whether an independent check runs.

## Check

You own this check only for the direct and the one-agent routes. Run it once per result.

1. Choose the checker assignment by the claim: `mechanical-verification`, `semantic-verification` or
   `security-review`. Take its route from the provider file.
2. Spawn one child with the checker prompt from
   [prompts.md](../orchestrate/prompts.md#checker-prompt). Give it the claims, the contract, the
   diff range and the receipts. Do not give it the worker's reasoning.
3. Triage the verdict. Fix accepted findings yourself or with the worker. Stop at the profile's
   fix-round limit, then give the user the open findings.
4. An `unverifiable` high-risk claim is not accepted. Get the evidence or ask the user.

## Orchestrate

The orchestrator needs full session capabilities and a model that meets the `orchestration` route.
It is never a child subagent of this session. Take the first option that applies:

1. **Current session.** Your model and effort meet the `orchestration` route. Load the `orchestrate`
   skill here and follow it.
2. **Independent session.** The harness file's "Launch an orchestrator" section says how. Follow it
   with the request, the profile, the constraints and your callback address. Then wait or yield as
   it says.
3. **Neither.** Stop. Tell the user which capability is missing, and give the command from the
   harness file with the request filled in.

Do not coordinate the work yourself on a model that does not meet the route.

If the orchestrator ends with `CONTINUE`, it has stopped at a safe checkpoint. Launch a new
orchestrator by the same option, with the request `resume <plan file>` and the same profile, model,
effort and callback. The harness file's "Context" section says whether that is supported. Never run
two orchestrators on one plan.

The orchestrator owns every check of its run. When it reports, do not run another independent check
on its result. Relay its verdicts and its run record. Run a check yourself only for a gate that the
orchestrator reports it could not run.
