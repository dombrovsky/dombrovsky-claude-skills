# Dispatch

A light entry point that picks the smallest execution that can do a task well.

```mermaid
flowchart LR
    T[Task] --> C{Classify}
    C --> R[Resolve profile and route model]
    R -- independent streams or stages --> O[Orchestrate]
    R -- current model meets the route --> D[Direct]
    R -- it does not --> A[One agent]
    D --> G{Check gate applies?}
    A --> G
    G -- yes --> V[Independent checker]
    G -- no --> E[Run record]
    V --> E
```

## Use

```text
/dispatch fix the off-by-one in the pager
/dispatch profile=deep find why the import job loses rows
/dispatch route=orchestrate migrate the three services to the new client
```

In Codex, use `$dispatch` instead of `/dispatch`.

To make it the default entry point, add this to your global agent instructions (`AGENTS.md` or
`CLAUDE.md`):

```text
For every task that changes files, load the dispatch skill first. Skip it for questions.
```

## Requirements

- Install it beside [orchestrate](../orchestrate/README.md). It reads that skill's policy, provider
  and harness files through relative links.
- A trivial task (`inventory`, `mechanical-edit`, `mechanical-verification` under Economy or
  Balanced) reads only `SKILL.md` and the two config files. Every model meets those routes. Under
  Deep, `inventory` and `mechanical-edit` also route to the lowest model at `low`, so the session
  still does them itself, and Deep's check gates apply.
- Other direct work reads `SKILL.md`, the policy file and one provider file.

## Decision complexity

Known mechanical edits stay at Low. Finding a safe version, diagnosing an unknown cause, or
selecting a new method after an unexpected blocker is a decision task even when the eventual edit
is one line. An authorized cheap fallback may be attempted once before escalation; do not retry
blindly or treat one failed tool as proof that the outcome is impossible. Economy remains Economy:
only the affected assignment escalates, with approval before materially costlier work.

## Profiles are not routes

The profile sets how much the run spends on models and checks. The task sets the route. A `deep`
profile does not turn a simple task into an orchestration. High risk adds an independent check, not
an orchestration.
