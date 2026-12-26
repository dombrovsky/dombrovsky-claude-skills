# Claude Code Skills

Personal collection of development workflow skills for Claude Code.

## Installation

### Claude Code

```bash
claude plugin install orchestrate --marketplace dombrovsky/dombrovsky-claude-skills
claude plugin install git-atomic-workflow --marketplace dombrovsky/dombrovsky-claude-skills
claude plugin install csharp-code-cleanup --marketplace dombrovsky/dombrovsky-claude-skills
```

The `orchestrate` plugin contains the `dispatch` and `orchestrate` skills, and a leaf agent that
cannot delegate.

### Native Codex

```bash
git clone https://github.com/dombrovsky/dombrovsky-claude-skills.git
mkdir -p ~/.agents/skills
cp -r dombrovsky-claude-skills/skills/{dispatch,orchestrate} ~/.agents/skills/
```

For one repo only, copy them to `.agents/skills/` in that repo. Keep both folders side by side.
Start them with `$dispatch` and `$orchestrate`.

### Manual copy for Claude Code

```bash
cp -r dombrovsky-claude-skills/skills/* ~/.claude/skills/
```

## Skills

### git-atomic-workflow

Maintains clean git history using atomic commits, fixup workflow, and interactive rebase with autosquash.

**What it does:**
- Guides atomic commit creation (one logical change per commit)
- Creates fixup commits for small fixes to previous commits
- Uses `git rebase -i --autosquash` to clean up history
- Syncs feature branches with main using rebase (not merge)
- Detects unsafe scenarios (protected branches, multiple authors, existing merges)

**When to use:**
- Creating commits
- Fixing earlier commits
- Cleaning up history before PR
- Syncing branch with main

[Full Documentation](skills/git-atomic-workflow/README.md) • [Examples](examples/git-atomic-workflow-example.md)

### csharp-code-cleanup

Automated C# code cleanup using ReSharper CLI to fix StyleCop violations and maintain consistent code style. **C# ONLY**.

**What it does:**
- Fixes StyleCop violations (SA#### errors) automatically
- Formats C# code using ReSharper cleanup profiles
- Uses project's `.DotSettings`, `.editorconfig`, and `stylecop.json` configuration
- Detects violations from build output and offers to fix them
- Supports modified files, specific files, or entire solution cleanup

**When to use:**
- Build fails with StyleCop violations
- Before committing C# code changes
- After modifying C# files to ensure consistent style
- When you see SA#### errors in build output

**Commands:**
- `/csharp-cleanup` - Clean up modified C# files
- `/csharp-cleanup --all` - Clean up entire solution
- `/csharp-cleanup --verify` - Preview changes without applying
- `/resharper-cleanup` - Alias for csharp-cleanup
- `/stylecop-fix` - Alias for csharp-cleanup

[Full Documentation](skills/csharp-code-cleanup/README.md)

### dispatch

Picks the smallest execution that can do a task well.

**What it does:**
- Classifies scope, complexity, risk, ambiguity and independent workstreams
- Resolves the profile and the model route before it decides
- Runs work directly when the current model meets the route
- Hands work to one stronger agent when it does not
- Starts full orchestration only for independent workstreams or dependent stages
- Adds an independent check when the risk needs one

**Commands:**
- `/dispatch <task>` - Choose a route and start
- `/dispatch route=<direct|agent|orchestrate> profile=<economy|balanced|deep> <task>` - Override

[Full Documentation](skills/dispatch/README.md)

### orchestrate

Runs multi-step work as an architect orchestrator with worker, checker and fix agents.

**What it does:**
- Plans the work in a plan file with a ledger of every child
- Sets model and effort per assignment from an Economy, Balanced or Deep profile
- Runs deterministic checks first, then independent checks by risk
- Bounds parallel children and fix loops
- Records the known token, time and verification results

**Works with:**
- Claude Code, native Codex, the VS Code agent host and Herdr. See
  [harnesses](skills/orchestrate/README.md#harnesses) and the [evaluations](evals/README.md).

**Commands:**
- `/orchestrate <goal>` - Plan and run the work

[Full Documentation](skills/orchestrate/README.md)

## License

MIT
