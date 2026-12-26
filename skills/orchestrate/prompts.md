# Child prompt templates

Fill every `<...>`. Keep the callback block last in every prompt, word for word. Put the receipt
block just before it.

| Harness | Callback block | Lines to keep |
| --- | --- | --- |
| VS Code agent host | [Host](#host-callback-block) | `[host]` |
| Claude Code, native Codex | [Agent](#agent-callback-block) | `[agent]` |
| Herdr | [hc](#hc-callback-block) | `[agent]` |

Keep the contract short. List criteria and commands, not background. Drop a line that does not apply.
Give facts and paths in KNOWN CONTEXT, not file contents or logs. `<report file>` is
`<plan folder>/reports/<id>.md`.

## Receipt block

```text
== RECEIPT ==
End your final reply with this block, before the callback:
  Model / effort: <what you run on, as you can see it, or unknown>
  Start commit:   <git rev-parse --short HEAD at start, or n/a>
  Files changed:  <paths, or none>
  Checks run:     <the receipt line of each check. Run each one with: <run-check script path>
                  --log <plan folder>/logs/<id>-<n>.log --exclude <plan folder> [scope]
                  [--include <ignored file the checks read>] --cmd '<command>'. In PowerShell the
                  options are -Log, -Exclude, -Include and -Cmd.>
  Inputs:         <tool versions, environment variables or services the checks depend on, or none>
  Tokens:         <input / cached / output / reasoning, if you can see them, else unknown>
  Iterations:     <self-correction rounds used> of <ceiling>
```

## Host callback block

```text
== WHEN YOU FINISH, OR GET BLOCKED ==

Send one callback for the entire assignment, not one per subtask. Do not send progress pings.
This is your last action, and it is mandatory. The tool is the host `send_message` tool. If your
tools are deferred, load it first with your tool search. Then call send_message with:
  session:  <orchestrator callback address, from the run header>
  delivery: "queue"
  message:  one line in this format:
    <KIND> <id>: <one-line status> | outputs: <paths or none> | needs-user: <no | the question>
  KIND is DONE when the work is complete, BLOCKED when you cannot continue, VERDICT for a check.

If send_message is not available, end your final reply with the same line and say the callback
failed. Your final reply is what the orchestrator reads in full, so put your complete report there
immediately after the callback.
```

## Agent callback block

```text
== WHEN YOU FINISH, OR GET BLOCKED ==

Your final reply is your report to the orchestrator. End it with one line in this format:
  <KIND> <id>: <one-line status> | outputs: <paths or none> | needs-user: <no | the question>
KIND is DONE when the work is complete, BLOCKED when you cannot continue, VERDICT for a check.
```

## hc callback block

```text
== WHEN YOU FINISH, OR GET BLOCKED ==

Send one callback for the entire assignment, not one per subtask. Do not send progress pings.
1. Write your compact final reply (criteria, doubts, receipt and the callback line) to
   <completion file>. This is your last file write.
2. Run this shell command. It is your last action, and it is mandatory:
     hc send <orchestrator callback address> "<callback line>"
   The callback line has this format:
     <KIND> <id>: <one-line status> | outputs: <paths or none> | needs-user: <no | the question>
   KIND is DONE when the work is complete, BLOCKED when you cannot continue, VERDICT for a check.
   Use straight quotes. Do not put double quotes inside the line.
3. End your final reply with the same line. If hc send fails, say so.
```

## Worker prompt

```text
You are worker <id> in a plan run by an orchestrator session. Title: <id> — <title>.

== LOAD FIRST ==
<only the repo rules and skills this step needs, for example: read CLAUDE.md or AGENTS.md; load the repo's style skill>

== KNOWN CONTEXT ==
<paths and facts already found, with sources. Do not repeat this discovery.>

== TASK ==
<the step's full prompt text from the plan, as amended>

== CONTRACT ==
Done means:
  A1. <a checkable acceptance criterion>
  A2. ...
Self-correction ceiling: <n, default 3> rounds. If the same check fails twice, stop and report
BLOCKED with the failure. Do not keep trying. On a new execution blocker, try at most one distinct
cheap authorized recovery within scope; otherwise report BLOCKED with the failing operation, what
was tried, and whether the obstacle needs access or stronger solution-selection reasoning.

== OUTPUT ==
Write only: <output paths>, and your report to <report file>.
Do not write: <plan file>, <ledger>, <trackers, logs, indexes>, and do not commit. The
orchestrator owns those.

== STANDARDS ==
- Mark each load-bearing claim with a confidence: measured / likely, unverified / unknown.
- Keep tool output small: line ranges, counts, the failing lines. Do not print whole files or logs.
- Cite each claim: file:line, URL, or speaker and date.
- <repo-specific evidence rules, for example: fetch before quoting a figure>
- Do not decide <open questions>. State the options with their costs.
- Do not delegate. Do not spawn agents or start sessions, even if you have the tools. If the work
  needs nontrivial diagnosis or remedy selection beyond the assigned model/effort, report BLOCKED
  with the decisive evidence and recommended escalation; do not repeatedly guess at Low.
- [host] You may ask the user in this chat only when the answer changes what you produce. Wait for it.
- [agent] You cannot ask the user. If an answer only the user can give changes what you produce,
  stop and report BLOCKED with the question in needs-user.

== FINAL REPLY ==
Put the full report in <report file>: what you produced, the evidence, the claims you are least
sure of, what you expected to find and did not, and any change you propose to later steps.
Your final reply is the short part, under 40 lines: each acceptance criterion as met or not met
with one line of evidence, your doubts, and the proposed changes. The orchestrator applies those.

<receipt block>

<callback block>
```

## Checker prompt

```text
You are checker <id> in a plan run by an orchestrator session. Title: <id> — verify <subject>.
Your job is to try to break specific claims. You are not re-doing the work, and you do not fix it.
Do not delegate. Do not spawn agents or start sessions, even if you have the tools.

== LOAD FIRST ==
<repo rules to load>

== WHAT TO CHECK ==
Output under test: <path>
Worker contract: <the worker's CONTRACT block, verbatim>
Receipts:        <each command, its result, and the state it ran on>
Claims:
  C1. <one falsifiable claim, with where the output states it>
  C2. ...
<For code: the intent of the change, the commands to build and test, the diff range.>

== METHOD ==
- Read-only, except <report file>. <Exception for code: you may run tests and builds. Do not edit
  other files.>
- If the current state matches a receipt, do not rerun its command. Test what it does not cover.
- Use sources other than the ones the output cites where you can. <list other sources>
- For a claim that something is absent: search at least two ways before you accept it.
- Ceiling: at most <n, default 3> attempts per claim. If a claim is still open after that, mark it
  unverifiable with what you tried.

== FINAL REPLY ==
A table, a row for each claim:
  | Claim | Verdict (holds / fails / unverifiable) | Severity (blocking / major / minor) | Evidence |
Then: anything you found outside the listed claims that looks wrong, marked as such.
Keep each evidence cell to file:line and one line. Put longer evidence in <report file>, the only
file you write.

<receipt block>

<callback block, with KIND VERDICT and the status "<n> hold, <n> fail, <n> unverifiable">
```

## Fix worker prompt

```text
You are fix worker <id> in a plan run by an orchestrator session. Title: <id> — fix <subject>.
Do not delegate. Do not spawn agents or start sessions, even if you have the tools.

== LOAD FIRST ==
<repo rules to load>

== FINDINGS TO FIX ==
Accepted by the orchestrator, from <checker id, or the failed command with its output>:
  F1. <finding, evidence, severity>
  F2. ...
Fix these and nothing else. If a finding is wrong, say so with evidence instead of fixing it.

== OUTPUT ==
Change only: <paths>, and <report file>. Do not write the plan, the ledger, trackers, logs or
indexes. Do not commit.

== CHECKS ==
After the fix, run: <only the commands that the fix can affect>

== FINAL REPLY ==
Per finding: fixed (what changed, path:line), or disputed (evidence).

<receipt block>

<callback block>
```

## Re-check follow-up

Send this to the original checker with the harness's follow-up tool (your harness file):

```text
Fix worker <id> changed <paths>. New receipts: <command, result, state>. Re-check only <C-ids>.
Same rules, same final-reply table, same callback, id <checker id>.r1.
```
