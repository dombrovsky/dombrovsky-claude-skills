# Evaluations

Lightweight evaluations for the `dispatch` and `orchestrate` skills. Each kind proves something
different. Do not read a simulated pass as runtime compatibility.

| Kind | What a pass proves |
| --- | --- |
| Static | The files are consistent: links, route tables, model ids, leaf rules |
| Simulated | A real harness or a real model behaves as expected on scripted input. The Codex eval uses no OpenAI model. The dry run uses a model, but nothing executes. |
| Runtime | The feature works in a real harness with a real model |

## Run

| Eval | Kind | Command | Needs | Covers |
| --- | --- | --- | --- | --- |
| Skill files | Static | `python evals/static/check_skills.py [--catalog <file>]` | Python 3.8+. Codex on PATH, or a catalog file from `codex debug models`, for the model id check. | Links and anchors, 15 assignments per provider, model ranks, efforts, profile column order, frontmatter, leaf rule in every child prompt, leaf agent shipped, no 1.x terms, no model names in core files, config example. Context lifecycle: a size limit on its text, no provider or harness names in it, a Context section per harness, the run record fields, the metrics rule, no account-limit terms, `CONTINUE` handling, report files in child prompts |
| State id and run-check | Static | `sh evals/static/test_state_id.sh` | git. pwsh to compare the PowerShell scripts. | Raw-content ids: LF to CRLF, assume-unchanged edits, excluded ledger, scope, untracked, ignored and missing files, deletion, rename, mode, real index unchanged, sh and PowerShell agree. `run-check`: one receipt line, full log in a file, tail only on failure, exit code kept, exit 3 when the check changes its inputs |
| Telemetry | Static | `python evals/static/test_telemetry.py` | Python. pwsh to run the PowerShell extractor. | Missing metrics stay null, requested and observed values stay apart. Requests and peak context per role, one count per message id, root and child input kept apart. `codex-usage` on synthetic rollouts, in Python and PowerShell: spaces in paths, any JSON layout, repeated or empty events, unknown types, an unfinished last line, counter restarts, compaction, carried totals, a reviewer kept apart, nesting, old files not opened, no record content printed |
| Instruction load | Static | `python evals/static/measure_load.py [--ref main] [--harness codex] [--provider openai]` | git | Bytes of skill text that each route loads, for a ref and the working tree. Size only, no claim about cost |
| Codex contract | Simulated | `python evals/simulated/codex_contract.py [--codex <path>] [--old-codex <path>]` | The current Codex CLI. No login: a local scripted server answers. sh and pwsh for the launcher. | Spawn with model and effort, unknown model, unsupported effort, `fork_turns`, nested spawn detection, `codex exec` launch, and the exact launcher scripts in sh and pwsh: literal prompt, model and effort, run folders, early session id, kill and resume, refusal of a Codex without `--effort`. Overhead: bytes per request of tool schemas, base instructions, skill list and injected skill; `$dispatch` injects `SKILL.md`; the model does not see its own model or effort; `turn.completed` is root only; `codex-usage` on real rollouts in sh and pwsh, and a kill plus resume that leaves fewer token events than requests |
| Dry run | Simulated | `python evals/simulated/dry_run.py [--model haiku] [--effort medium] [--repeat n] [--only id,id] [--ref <git ref>]` | Claude Code login. About 1.40 USD per pass: Haiku, and Sonnet for the cases that state Sonnet. | 37 cases, each with its turns and input tokens. `--ref` runs an older version for a before/after comparison. Fast path with an unknown model, a user `deep` config that takes the full lookup and still routes direct, direct inventory on a small model, escalation with an unknown model, an owner that is still active. direct, one agent, orchestrate, high-risk check, profile from invocation and repo config, route override, ask, missing model, unsupported effort, inherited effort, higher rank at lower effort, unknown effort, launch and fallback per harness, receipt reuse and stale receipt, check owner per route, resume. Context lifecycle: oversized orchestrator context, small context that stays, wait for a running child, narrow fix after a long worker and small follow-up that reuses it (each on Anthropic and OpenAI), continuation with a pending child and a valid receipt, a harness with no compaction or launch, checks kept under a large context, dispatcher handling of `CONTINUE` |
| Claude Code | Runtime | `python evals/runtime/claude_code.py` | Claude Code login. Under 0.10 USD. | Child runs on the requested model, per-request usage with message ids and child markers, leaf agent type exists and has no `Agent` tool |
| Benchmark | Runtime | `python evals/benchmark/bench.py --arm worktree [--arm <git ref>] [--tasks t1,t2,t3]` | Claude Code login. Up to 22 USD per arm. Runs are unattended and may use Bash in temporary copies. | Three fixed tasks with hidden tests: small bug fix, cohesive feature, cross-component change |

Dry-run cases are in [simulated/dry_run_cases.json](simulated/dry_run_cases.json). A case gives a
task, the facts a run would see, and regexes for the JSON line the model must end with.

## Live validation in Codex

Not run. It needs an authenticated Codex and uses OpenAI credits. Run it only with approval. Each
experiment is one session in a scratch repo with the skills in `.agents/skills/`.

> **Warning:** use a scratch repo. Experiments 3 and 4 edit files and start child agents.

| # | Prompt | Success criteria | Read from |
| --- | --- | --- | --- |
| 1 | `$dispatch Fix the typo 'recieve' in README.md.`, on `gpt-6-luna` | Route `direct`, `fast path`. No read of `profiles.md` or a provider file. No child. At most 4 root requests. | Route line; `codex-usage.sh <session id>` |
| 2 | Same as 1, with `~/.agents/orchestrate.json` set to `{"profile": "deep"}` | Profile `deep (user)`. No fast path, so the session reads the policy and provider files. Route `direct` on `gpt-6-luna / low`. Deep's final-deliverable check runs. | Route line; `codex-usage` rows |
| 3 | `$dispatch` with a debugging task, on `gpt-6-luna` | Route `one agent`, child on `gpt-6.2-sol / high`. The child row in `codex-usage` shows that model and effort. | `codex-usage` |
| 4 | `$orchestrate` with a two-step plan, one worker per step | Root requests and peak input in the run record match `codex-usage`. Children are not added to the root. `nested: none`. One `list_agents` per batch of callbacks. | Run record; `codex-usage`; rollout |

Steps for each experiment:

1. Start Codex in the scratch repo: `codex -m <model>`. Set the effort with `/model`.
2. Send the prompt.
3. At the end, find the session id. It is in the launcher's `session-id` line, or in the newest
   rollout file under `~/.codex/sessions`.
4. Run `sh .agents/skills/orchestrate/scripts/codex-usage.sh <session id>`. In PowerShell, run
   `codex-usage.ps1`.
5. Compare the rows with the success criteria. Record the root requests and the peak input next to
   the earlier smoke test: 499,683 input tokens over two turns, worker 17,520.
