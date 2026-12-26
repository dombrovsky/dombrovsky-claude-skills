---
name: dispatch
description: Route a task to the smallest execution that can do it well - direct work, one stronger agent, or full orchestration - with checks by risk. Use for "/dispatch" or "$dispatch", when agent instructions name it as the entry point, or when it is unclear whether a task needs delegation. Not for questions or for work a dispatcher or an orchestrator assigned.
license: MIT
metadata:
  author: Volodymyr Dombrovskyi
  version: "1.4.0"
---

# Dispatch

Choose the minimum sufficient execution, then start it. Do not plan the work here.

If your prompt says you are a worker, a checker, a fix worker or a dispatched agent, stop reading.
Do the assignment yourself.

## 1. Load the rules

Read the repo's and the user's instruction files (`AGENTS.md`, `CLAUDE.md`) only if they are not
already in your context. Some harnesses inject them, and this file, at the start. They apply to every
route, and every child gets them.

## 2. Read overrides

| The user says | Do |
| --- | --- |
| `route=direct`, `route=agent`, `route=orchestrate`, or the same in words | Use that route in §5, even when the task looks small. Still do §3 and §4 for the assignment and the checks. A route override never skips [routing.md](routing.md). Do not load the `orchestrate` skill before §6. |
| `profile=economy`, `profile=balanced`, `profile=deep` | Use that profile in §4. It never changes the route. |

## 3. Classify

Use the request and what you already know. If that is not enough, make at most three cheap lookups,
such as a file listing or a search. Do not read the codebase to classify.

| Signal | Low | High |
| --- | --- | --- |
| Scope | One place, or one repeated edit | Several components or deliverables |
| Decision complexity | Exact safe change and method are specified | Cause, remedy, compatible version, or fallback method must be selected |
| Risk | Easy to revert, covered by checks | A high-risk claim (see the policy file in §4) |
| Ambiguity | One reading | Different readings give different results |
| Independent workstreams | One | Two or more that do not need each other's context |

Name the assignment that the work needs: the row of its hardest part in the assignment table of
the policy file. A small eventual diff does not make unknown solution selection a mechanical edit.
If a task asks you to **find** a safe fix, classify the discovery, not the edit that might follow.

## 4. Resolve the profile and the route

Do this before you choose a route, even for a small task. Without it you cannot know whether your
model may do the work.

First read `.agents/orchestrate.json` in the repo and `~/.agents/orchestrate.json` in one batch. `~`
is the user's home folder: `$HOME`, or `%USERPROFILE%` on Windows. A missing file sets nothing. If a
file exists but you cannot read it, say so, and do not assume what it sets. Stop and tell the user
if a file is not valid JSON, has a key other than `profile`, `maxConcurrent`, `routes` and
`context`, or names an unknown profile. The profile is the invocation's (§2), else the repo file's,
else the user file's, else `balanced`.

**Fast path.** Skip the policy files when all of these hold:

- The assignment is `inventory`, `mechanical-edit` or `mechanical-verification`.
- The profile is `economy` or `balanced`. Under `deep`, the full lookup applies its check gates.
- No config file has `routes`. Route overrides need the full lookup, which validates them.
- No high-risk claim (security, secrets, data loss, migration, public contract, production).
- No route override other than `route=direct`, and no model or effort that the user asked for.

These cells are the lowest rank at `low` in every provider file, so any model meets them. Do the task
directly (§6). In the route line, write `route model: lowest / low (fast path)`.

Otherwise, read these two files of the `orchestrate` skill, and nothing else from it yet:

1. [profiles.md](../orchestrate/profiles.md): validate the config, read the check gates and the
   [context lifecycle](../orchestrate/profiles.md#context-lifecycle), and look up the assignment.
2. The provider file for your own model's vendor:
   [anthropic.md](../orchestrate/providers/anthropic.md) or
   [openai.md](../orchestrate/providers/openai.md). Take the assignment's route from the profile's
   column, after any route override from the config.

Then decide whether your own model and effort meet that route. Find your model's rank in the
provider file's capability order:

| Your model | Meets the route |
| --- | --- |
| Same or higher rank than the route model, and same or higher effort | Yes |
| Lower rank, or lower effort | No. A higher rank does not make up for a lower effort. |
| Model or effort unknown | Only if the route is the lowest rank at `low` |

## 5. Choose the route

Take the first row that matches.

| Route | When |
| --- | --- |
| The route the user named | The user gave a route override (§2). It wins over every row below. |
| Ask one question | High ambiguity that a lookup cannot settle, and a wrong guess is expensive. Or viable routes differ materially in cost, and the user's preference is unknown: give options and a recommendation. |
| **Orchestrate** | Two or more independent workstreams, or dependent stages that each need acceptance. Go to the "Orchestrate" section of [routing.md](routing.md). Do not open the `orchestrate` skill first. |
| **Direct** | Your model and effort meet the assignment's route from §4. A stronger model than the route needs also meets it: do the work yourself, do not hand it down. |
| **One agent** | Your model or effort does not meet the route |

- Many files do not mean orchestration. One coherent change across ten files is cohesive work.
- High risk does not mean orchestration. It means an independent check (§6).
- When two routes look equal, take the lighter one. Escalate on evidence (§7).

State the choice in one line before you edit anything. Every field comes from §3 and §4:

```text
Route: <route> | assignment: <name> | profile: <name> (<source>) | route model: <model> / <effort> | check: <assignment of the checker, or none>
```

## 6. Run the route

**Direct.** Do the task now. Keep the context small: scoped reads, and long output in a file. Run
the deterministic checks the repo documents, each one through
[run-check.sh](../orchestrate/scripts/run-check.sh) or
[run-check.ps1](../orchestrate/scripts/run-check.ps1): one call gives the state id, the result and
the receipt line, and keeps the full log in a file.

**One agent or orchestrate.** Read [routing.md](routing.md) first, then follow the section for the
route. Do not start either route from memory.

- Orchestrate in this session only if your model meets the `orchestration` route. Look up that
  route in the provider file and compare it by the §4 table. Otherwise
  [routing.md](routing.md) says how to start an independent orchestrator or what to tell the user.
  A Haiku dispatcher never meets an `orchestration` route of Sonnet or Opus.
- When an orchestrator that you started calls back, read the "Orchestrate" section of
  [routing.md](routing.md) again. `CONTINUE` needs a new launch, not a resume of the old session.

**Independent check.** One owner runs each check, once:

| Route | Owner of the deterministic and the independent checks |
| --- | --- |
| Direct | You |
| One agent | You, after the child's report |
| Orchestrate | The orchestrator, including the review of the integrated result |

If you own the result and a check gate in the policy file applies, follow "Check" in
[routing.md](routing.md) after the deterministic checks pass. Never repeat an independent check
without a new reason: a later change to the checked state, or a finding that the check missed.

End with the run record from the policy file. On the fast path, end with the route line and the
receipts.

## 7. Escalate on evidence

| Evidence | Change |
| --- | --- |
| A known, cheap recovery resolves an execution obstacle | Stay on the route; verify the original criteria |
| An unexpected blocker invalidates the method, or solution choice proves nontrivial | Reclassify the remaining decision work; hand off to a sufficient model/effort when needed |
| The same failure class remains after one distinct cheap recovery | Escalate the decision work once; do not retry blindly |
| The work splits into independent parts, or into stages that need acceptance | Direct or one agent → orchestrate |
| A high-risk claim appears | Add an independent check |

Follow [bounded obstacle recovery](../orchestrate/profiles.md#assignment-escalation) before claiming the outcome is impossible. A failed clone need not prevent an authorized API retrieval; a failed build is not proof that no compatible fix exists. Distinguish access limits from reasoning difficulty, and never bypass permissions. Pass on what was tried and the failing output; do not restart discovery. Escalate at most once per step, and tell the user why. Never change the profile. Ask before a materially costlier path under [Ask before an expensive path](../orchestrate/profiles.md#ask-before-an-expensive-path).
