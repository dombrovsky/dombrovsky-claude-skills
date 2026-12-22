# Child prompt templates

Fill every `<...>`. Keep the callback block last in every prompt, word for word. Put the receipt
block just before it. Use the callback block and the `[host]` or `[agent]` lines for the run's
transport mode (SKILL.md §2 step 1), and drop the lines for the other mode.

## Receipt block

```text
== RECEIPT ==
End your final reply with this block, before the callback:
  Model / effort: <what you run on, as you can see it>
  Start commit:   <git rev-parse --short HEAD at start, or n/a>
  Files changed:  <paths, or none>
  Checks run:     <each command or check, and its result>
  Iterations:     <self-correction rounds used> of <ceiling>
```

## Host callback block

```text
== WHEN YOU FINISH, OR GET BLOCKED ==

Send one callback for the entire assignment, not one per subtask. Do not send progress pings.
This is your last action, and it is mandatory. The tool is the host `send_message` tool
(`mcp__host__send_message` in Claude Code). If your tools are deferred, load it first with your
vendor's tool-loading method (in Claude Code: ToolSearch, query "select:mcp__host__send_message").
Then call send_message with:
  session:  <orchestrator callback address, from SKILL.md §2 step 1>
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

## Worker prompt

```text
You are worker <id> in a plan run by an orchestrator session. Title: <id> — <title>.

== LOAD FIRST ==
<only the repo rules and skills this step needs, for example: read CLAUDE.md or AGENTS.md; load the repo's style skill>

== TASK ==
<the step's full prompt text from the plan, as amended>

== CONTRACT ==
Done means:
  A1. <a checkable acceptance criterion>
  A2. ...
Self-correction ceiling: <n, default 3> rounds. If the same check fails twice, stop and report
BLOCKED with the failure. Do not keep trying.

== OUTPUT ==
Write only: <output paths>.
Do not write: <plan file>, <ledger>, <trackers, logs, indexes>, and do not commit. The
orchestrator owns those.

== STANDARDS ==
- Mark each load-bearing claim with a confidence: measured / likely, unverified / unknown.
- Cite each claim: file:line, URL, or speaker and date.
- <repo-specific evidence rules, for example: fetch before quoting a figure>
- Do not decide <open questions>. State the options with their costs.
- [host] You may use helper sessions for breadth. Start them with create_session so they are
  visible, and give each one this same do-not-write list.
- [agent] Do not delegate. Do the work yourself.
- [host] You may ask the user in this chat only when the answer changes what you produce. Wait for it.
- [agent] You cannot ask the user. If an answer only the user can give changes what you produce,
  stop and report BLOCKED with the question in needs-user.

== FINAL REPLY ==
Your final reply holds: what you produced, the claims you are least sure of, what you expected
to find and did not, and any change you propose to later steps. The orchestrator applies those.
State each acceptance criterion as met or not met, with the evidence.

<receipt block>

<callback block>
```

## Checker prompt

```text
You are checker <id> in a plan run by an orchestrator session. Title: <id> — verify <subject>.
Your job is to try to break specific claims. You are not re-doing the work, and you do not fix it.

== LOAD FIRST ==
<repo rules to load>

== WHAT TO CHECK ==
Output under test: <path>
Worker contract: <the worker's CONTRACT block, verbatim>
Sensor results:  <each command the orchestrator ran, and its output>
Claims:
  C1. <one falsifiable claim, with where the output states it>
  C2. ...
<For code: the intent of the change, the commands to build and test, the diff range.>

== METHOD ==
- Read-only. <Exception for code: you may run tests and builds. Do not edit files.>
- Use sources other than the ones the output cites where you can. <list other sources>
- For a claim that something is absent: search at least two ways before you accept it.
- Ceiling: at most <n, default 3> attempts per claim. If a claim is still open after that, mark it
  unverifiable with what you tried.

== FINAL REPLY ==
A table, a row for each claim:
  | Claim | Verdict (holds / fails / unverifiable) | Severity (blocking / major / minor) | Evidence |
Then: anything you found outside the listed claims that looks wrong, marked as such.

<receipt block>

<callback block, with KIND VERDICT and the status "<n> hold, <n> fail, <n> unverifiable">
```

## Fix worker prompt

```text
You are fix worker <id> in a plan run by an orchestrator session. Title: <id> — fix <subject>.

== LOAD FIRST ==
<repo rules to load>

== FINDINGS TO FIX ==
Accepted by the orchestrator, from checker <checker id>:
  F1. <finding, evidence, severity>
  F2. ...
Fix these and nothing else. If a finding is wrong, say so with evidence instead of fixing it.

== OUTPUT ==
Change only: <paths>. Do not write the plan, the ledger, trackers, logs or indexes. Do not commit.

== FINAL REPLY ==
Per finding: fixed (what changed, path:line), or disputed (evidence).

<receipt block>

<callback block>
```

## Re-check follow-up

Send this to the original checker with `send_message`, `delivery: "queue"`:

```text
Fix worker <id> changed <paths>. Re-check only <C-ids>. Same final-reply table, same callback,
id <checker id>.r1.
```
