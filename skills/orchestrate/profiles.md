# Execution policy

This file holds the rules that every route shares: direct work, one agent and orchestration. A
profile sets how much a run spends on model capability, parallel work and independent checks. It
does not depend on the provider or on how hard the task is.

## Resolve the profile

Take the first source that sets a value:

1. The invocation: `profile=economy`, `profile=balanced` or `profile=deep`, or the same in words.
2. The repo: `.agents/orchestrate.json`.
3. The user: `~/.agents/orchestrate.json`.
4. The default: `balanced`.

Record the profile and its source. Never change the profile because a task looks hard or easy. To
spend more on one assignment, escalate that assignment ([below](#assignment-escalation)).

Config format. Every key is optional. Each key resolves separately, so a repo file can set routes
while the user file sets the profile.

```json
{
  "profile": "economy",
  "maxConcurrent": 2,
  "routes": {
    "anthropic": { "implementation": { "model": "opus", "effort": "medium" } },
    "openai": { "implementation": { "model": "gpt-6.2-sol", "effort": "high" } }
  },
  "context": { "root": 250000, "worker": 120000, "margin": 2 }
}
```

- `routes` replaces single cells of a provider's route table. Keys are provider file names and
  [assignment names](#assignments).
- `context` tunes the [context lifecycle](#context-lifecycle). `root` and `worker` are optional
  limits in tokens of context per request. They have no default. `margin` defaults to 2.
- If the file is not valid JSON, or names an unknown profile, assignment or key, stop and tell the
  user.

## What each profile sets

| Setting | Economy | Balanced | Deep |
| --- | --- | --- | --- |
| Model and effort | Economy column | Balanced column | Deep column |
| Concurrent children, maximum | 2 | 3 | 4 |
| Fix rounds per output, maximum | 1, or 2 when the first round made progress | 2 | 2 |
| Independent check: high-risk claim | Yes | Yes | Yes |
| Independent check: material change or stage, complex deliverable | No | Yes | Yes |
| Independent check: every stage boundary and the final deliverable | No | No | Yes |
| Deterministic checks first | Yes | Yes | Yes |

The checks apply to every route. Direct work and one-agent work do not skip a check that applies.

**High-risk claim:** security, authorization, secrets, data loss, migration, concurrency, public
contract or production. Also a statement that something is absent or impossible, when a decision
rests on it, and content that leaves the repo.

**Material change:** a later step depends on it, or it changes behavior in a way that the
deterministic checks do not cover. A change that the tests fully cover is not material.

**Complex deliverable:** several components, or code together with its documentation and migration
notes.

## Assignments

Each provider file in [providers/](providers/) maps assignment + profile to a model and an effort.

| Assignment | Produces |
| --- | --- |
| `dispatch` | A route decision |
| `orchestration` | Plan, contracts, review, integration |
| `inventory` | Lists, counts, extraction to a fixed schema |
| `exploration` | How something works, with sources; include finding a solution or viable version not already specified |
| `mechanical-edit` | A listed edit, a rename, formatting, or a small fix whose cause **and exact change** are known; not discovering the remedy |
| `documentation` | Docs from known facts |
| `implementation` | A behavior change that must be designed, with its tests |
| `tests` | Tests for existing behavior |
| `debugging` | Determine an unknown cause or why a fix/restore/build fails, then remediate it |
| `architecture` | A design position or a decision record |
| `mechanical-verification` | A check with one right answer: recount, link, quote |
| `semantic-verification` | A judgment that a claim or a change is correct |
| `security-review` | A judgment that a change is safe |
| `fix` | Accepted findings fixed |
| `synthesis` | One result from several outputs |

- Choose the row by what the assignment must produce, not by the size of the task.
- Judge **decision complexity**, not edit size: a one-line pin chosen by the user is `mechanical-edit`; choosing the safe patched version for a vulnerable transitive dependency is `exploration` or `debugging`, then a mechanical edit. A requested installation with an identified source and method is mechanical; choosing an alternate retrieval approach after an unexpected failure is not.
- When one assignment covers several rows, use the row for its hardest part, including solution selection. Do not route an unspecified fix as `mechanical-edit` merely because the final diff might be small.
- Keep one provider per run.

## Meet a route

A model meets a route when both hold:

- Its rank in the provider file's capability order is the same as the route model's, or higher.
- Its effort is the same as the route effort, or higher. Effort order: `low`, `medium`, `high`,
  `xhigh`, `max`.

A higher rank does not make up for a lower effort. If you do not know your own model or your
effort, you meet only a route with the lowest rank at `low`.

## Models, efforts and substitutions

- Check that the harness offers the model and the effort before the first spawn that uses them.
- Pass the model and the effort explicitly. Never omit them to get past an error. An omitted value
  inherits the parent's, which can be the most expensive one.
- Never use `max` or any level above `xhigh`, unless the user asks.

| Problem | Do |
| --- | --- |
| The model is not offered | Follow the provider file's fallback order. Ask the user before you use a model of a higher rank. |
| The effort is not supported | Use the highest supported level below it. Ask the user before you use a higher level. |
| The harness cannot set effort, so the child inherits it | Before the first such spawn, tell the user the requested and the inherited level. If the inherited level is higher, ask for approval. If it is lower for a check of a high-risk claim, ask. |
| Nothing that the rules allow is offered | Ask the user. Do not spawn. |

Record each substitution with its reason. Record the requested and the actual values separately
([run record](#run-record)).

## Verification receipts

A receipt records one deterministic check, so that nobody repeats it without need:

```text
<command> | <result line> | state: <state id> | inputs: <other inputs, or none> | by: <id>
```

- Get the state id with [scripts/state-id.sh](scripts/state-id.sh) or
  [scripts/state-id.ps1](scripts/state-id.ps1), run in the repo. Both give the same id. It hashes
  the raw bytes of every tracked and untracked file in scope that git does not ignore, and it
  records deletions and modes.
- Scope it to what the check reads:
  - Always exclude the run's bookkeeping: `--exclude <plan folder>` (`-Exclude` in PowerShell). A
    ledger update then leaves receipts valid.
  - Give pathspecs when the check reads only part of the repo, for example `src tests`.
  - Add ignored files that the check reads with `--include`, for example `.env`.
- Take the state id right before the check. Take it again right after. If the two differ, the check
  changed its own inputs. The receipt is not valid: record the second id and run the check again.
- [scripts/run-check.sh](scripts/run-check.sh) or [scripts/run-check.ps1](scripts/run-check.ps1) does
  all three in one call. It takes the state-id options, keeps the full output in a log file, and
  prints the receipt line, plus the last lines of the output when the check fails.
- `inputs` names what the state id does not cover and the check depends on: tool versions,
  environment variables, services.
- Reuse a receipt when its command is reproducible, a fresh state id with the same scope matches,
  its inputs are unchanged, and the raw result is in the report. Otherwise run the check.
- After a change, a merge or an integration, rerun only the checks that the change can affect. Run
  the full set once on the final state.
- A receipt proves that a command passed. It does not replace a semantic or a security check.

## Context lifecycle

Every request processes its whole context again, cached or not. A run costs about the sum of the
context sizes of its requests. These rules apply to every route and every child.

**Bound the context.**

- Keep state in files: the ledger, the checkpoint, the child reports and the receipts.
- Read scoped evidence: line ranges, `--stat`, counts, the failing lines of a log. Write long output
  to a file and read the part you need.
- Read each child report once. Never read a transcript, or a file already in your context.
- Hand off paths, facts, findings and receipts, not logs, diffs or transcripts.

**Spend fewer requests.**

- Discover the harness, the models and the config once per run, into the run header.
- Make independent tool calls in one turn, or in one command where the harness composes calls.
- Update the ledger, the checkpoint and the run record in one edit per event.
- Run each deterministic check in one call that also gives its receipt.

**Reuse or a fresh child.** Send follow-up work to the same child only when both hold:

| Condition | Holds when |
| --- | --- |
| Continuity | The work is on the child's own outputs, and needs what it learned that a short handoff cannot carry |
| Efficiency | The child's context is small next to a fresh child's, or unknown and its work was narrow |

Otherwise spawn a fresh child with a compact handoff: findings, paths and lines, contract, receipts.

**Checkpoint.** The orchestrator keeps a `## Checkpoint` block under the ledger: `Owner: <session
id> active` (or `released`), the next action, each user decision, each open finding, each running
child with its address. Update it at each acceptance, each stage boundary, and before a compaction
or a continuation. It is safe when it is current, every arrived report is saved, and no child runs
that the harness file says must finish first.

**Compact or continue.** Decide at a safe checkpoint, once per stage.

- With the harness's token values, use this guide: let `C` be the context of your last request, `F`
  a fresh start (instructions, skill files, checkpoint), `N` the remaining requests, at least one per
  planned child. Act when `N × (C − F)` is above `margin × F`, or `C` is above the `context` limit.
- Without reliable values, do not estimate. Act when the context grew large (many long reads or
  stages done) and much work remains.
- Choose what the harness file supports. Compaction can drop detail. A continuation pays a fresh
  start. Neither is always cheaper. If only the user can start it, tell them at the next stop.
- After a compaction, read the run header, the ledger and the checkpoint again.
- In a continuation, the old owner writes `released`, then stops writing. A new session writes
  nothing while another owner is `active`, until the session list or the user confirms that it
  stopped.

A child cannot compact or continue. If its assignment outgrows it, it reports `BLOCKED` with a
proposed split.

## Run record

Every route ends with a run record. Use the same fields for direct work, one agent and
orchestration. Write `unknown` for a value the harness does not show. Never estimate one.

Mark each value by its source: no mark for `measured` (the harness or a script reads it from usage
data), `self-reported` (only the child says so), `aggregate` (one total that covers several requests
or token types), `unknown`. Never split an aggregate into parts.

```text
Route: <direct | one agent | orchestrate> | Profile: <name> (<source>) | Children: <n> | Elapsed: <time or unknown>
Requests: root <n> / children <n> | Peak context: root <tokens> / children <tokens>
Tokens, input / cached / output / reasoning: root <values> / children <values>
| Id | Assignment | Requested | Actual | Requests | Peak context | Input | Cached | Output | Reasoning | Checks | Accepted |
Context events: <id>: <compaction | continuation | fresh child | reuse> at <step>, <C before → after, or unknown>, <reason>
Outcomes: <accepted> of <assignments> accepted | Repeats: <a check rerun on an unchanged state, or discovery done twice, or none>
```

- One row per worker, checker and fix, and one row `root` for your own session. For an independent
  orchestrator, its row comes from its own report. A child's totals are never added to its parent's.
- Activity of a built-in security reviewer goes in a row `other`, when the harness shows it apart.
  It is not part of the root or the children.
- `Requested` is the model and effort from the route. `Actual` is what the harness reports, marked
  `self-reported` when only the child says so.
- `Peak context` is the largest context of one request. `Checks` lists each receipt result and each
  checker verdict.

Metrics may inform context lifecycle decisions, child reuse and batching, and remove redundant
work. They never lower a profile, a route, a check gate, a fix-round limit or a review, and they
never skip a required check. No decision uses account limits or spend.

## Assignment escalation

Keep the chosen profile and its check gates. Escalate **one assignment**, not the whole run,
when its decision complexity exceeds the selected cell. Permitted evidence:

- A review or a check rejected the output because of reasoning, not missing context.
- The contract requires nontrivial remedy selection, diagnosis or trade-off judgment that the
  selected cell cannot handle reliably. Recognize this before spawning when the request already
  makes it clear; do not wait for a failed worker.
- An unexpected blocker invalidates the known execution approach, or a second attempt encounters
  the same unresolved failure class after a distinct cheap recovery.
- The user requested escalation.

First distinguish a missing fact, missing permission, invalid credentials, or service outage
from inadequate reasoning. Recover the former within the permitted scope; do not spend more model
effort on an inaccessible resource. For the latter, move one step (the next effort level or model
rank), record the evidence, and pass the facts and attempts already gathered. If the current
session cannot change its model/effort, hand off only through an available explicitly configurable
route. Never silently pretend that the running model was upgraded.

**Bounded obstacle recovery, before declaring blocked:**

1. Name the failing operation and classify the failure as access/permission, missing input,
   execution, or unknown solution. An error is evidence about that operation, not proof that the
   requested outcome is impossible.
2. Try at most one distinct, low-cost, authorized alternative that directly advances the same
   objective. For example, use complete API file content when a Git clone is blocked; for a
   transitive vulnerability, check compatible patched releases of the affected dependency before
   assuming the parent package must change. Do not repeat unchanged failing commands.
3. Verify the alternative against the original acceptance criteria. If unavailable, insufficient,
   or still failing, report the precise blocker and candidate next step. Do not bypass sandbox,
   permission, authentication, security, or user-imposed investigation limits.

A Low worker may perform that bounded recovery without delegation. A genuinely new solution
search, a second unresolved blocker, or an altered design should be reassigned at Medium (or the
next available stronger route) rather than repeatedly attempted at Low. Ask for approval **before**
a materially costlier model, investigation, or architectural approach under
[Ask before an expensive path](#ask-before-an-expensive-path). Do not interrupt routine cheap
recovery or mandatory verification. Treat total completion cost, including retries and user
interventions, as the objective; never sacrifice correctness or checks for cheaper calls.

## Ask before an expensive path

When viable approaches differ materially in compute, investigation depth, implementation complexity
or architectural consequences, and the user's preference is not known, ask before you take the
expensive one. Give the options, their tradeoffs and your recommendation.

- This applies at routing and during the work, for example when unexpected complexity or repeated
  failures expand the task.
- Do not ask for routine steps, cheap reversible choices or required checks.
- An answer never lowers correctness, security or a required check.
