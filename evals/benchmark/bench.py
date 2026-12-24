"""Benchmark: run fixed tasks through one or more versions of the skills in Claude Code.

Each arm is a git ref or the working tree. The entry skill is dispatch when the arm has it, else
orchestrate. Hidden tests are added after each run. Needs a working Claude Code login. The runs are
unattended: each one may edit files and run Bash in its own temporary copy of a fixture, with a
spending limit per run.

Usage: python evals/benchmark/bench.py [--arm worktree] [--arm main] [--tasks t1,t2,t3] [--out results.json]
"""
import json, os, shutil, subprocess, sys, tarfile, tempfile, time, io
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
TASKS = {
    't1': ('haiku', 'medium', 2, "Fix page_count in pager.py: it returns one page too many when total is an exact multiple of size, and 0 items must give 0 pages. Add a regression test."),
    't2': ('haiku', 'medium', 5, "In schedule.py add next_run(expr, after): the first minute strictly after the datetime `after` that matches a 5-field cron expression (minute hour day-of-month month day-of-week), returned with zero seconds and microseconds. Extend parse_field to support lists, ranges, and steps such as */15 and 1-10/4. Day-of-week is 0-7, where 0 and 7 are Sunday. When both day fields are restricted, either may match, as in standard cron. Raise ValueError for an invalid expression and for one that can never match. It must handle 29 February. Add tests."),
    't3': ('opus', 'high', 15, "Add cursor pagination and customer filtering across store, api, client and docs. GET /orders takes limit (1-100, default 50), cursor and customer, and returns {orders, next}; next is an opaque cursor or None on the last page. Pages must stay correct when orders are deleted between requests. A cursor is only valid with the filter it was issued for. Invalid limit or cursor gives 400 with an error. Client.orders(customer=None) must return all matching orders by following cursors. Update docs/api.md with the contract and examples, write docs/migration.md for existing API callers, and add tests for each component."),
}
TEST = 'python -m unittest discover -s tests -t .'
CONTEXT_KEYS = ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')
args = sys.argv[1:]


def long_temp(prefix):
    """A temp folder with its long path. Claude Code refuses edits under 8.3 short names on Windows."""
    d = tempfile.mkdtemp(prefix=prefix)
    if os.name == 'nt':
        import ctypes
        buf = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.kernel32.GetLongPathNameW(d, buf, len(buf)):
            d = buf.value
    return d
arms = [args[i + 1] for i, a in enumerate(args) if a == '--arm'] or ['worktree']
tasks = (args[args.index('--tasks') + 1] if '--tasks' in args else 't1,t2,t3').split(',')
out_path = args[args.index('--out') + 1] if '--out' in args else None


def arm_plugin(arm):
    d = long_temp(f'bench-{arm}-')
    os.makedirs(os.path.join(d, '.claude-plugin'))
    if arm == 'worktree':
        for s in ('dispatch', 'orchestrate'):
            if os.path.isdir(os.path.join(ROOT, 'skills', s)):
                shutil.copytree(os.path.join(ROOT, 'skills', s), os.path.join(d, 'skills', s))
    else:
        data = subprocess.run(['git', '-C', ROOT, 'archive', arm, 'skills'], capture_output=True, check=True).stdout
        tarfile.open(fileobj=io.BytesIO(data)).extractall(d, filter='data')
    name = 'arm' + ''.join(ch for ch in arm if ch.isalnum())
    manifest = {'name': name, 'version': '0.0.0'}
    if os.path.exists(os.path.join(d, 'skills', 'orchestrate', 'agents', 'leaf.md')):
        manifest['agents'] = ['./skills/orchestrate/agents/leaf.md']
    with open(os.path.join(d, '.claude-plugin', 'plugin.json'), 'w') as f:
        json.dump(manifest, f)
    entry = 'dispatch' if os.path.isdir(os.path.join(d, 'skills', 'dispatch')) else 'orchestrate'
    return d, f'/{name}:{entry}'


def summarize(stdout):
    """Turn a stream-json transcript into observed metrics. A value the transcript lacks is None."""
    res, spawns, requests = None, [], {}
    for line in stdout.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get('type') == 'result':
            res = e
        if e.get('type') == 'assistant':
            m = e['message']
            # One request can arrive as several events with the same message id and the same usage.
            key = m.get('id') or f'no-id-{len(requests)}'
            requests[key] = ('children' if e.get('parent_tool_use_id') else 'root', m.get('usage') or {})
            for c in m.get('content', []):
                if c.get('type') == 'tool_use' and c['name'] in ('Agent', 'Task'):
                    i = c['input']
                    spawns.append({'agent': i.get('subagent_type'), 'model': i.get('model'), 'effort': i.get('effort')})
    res = res or {}
    usage = {}
    for model, v in (res.get('modelUsage') or {}).items():
        uncached = None
        if v.get('inputTokens') is not None and v.get('cacheCreationInputTokens') is not None:
            uncached = v['inputTokens'] + v['cacheCreationInputTokens']
        usage[model] = {'uncached_input': uncached, 'cached_input': v.get('cacheReadInputTokens'),
                        'output': v.get('outputTokens'), 'thinking': v.get('thinkingTokens')}
    per_role = {}
    for role in ('root', 'children'):
        rows = [u for r, u in requests.values() if r == role]

        def total(keys):
            vals = [u.get(k) for u in rows for k in keys]
            return sum(vals) if requests and None not in vals else None
        sizes = [(sum(u[k] for k in CONTEXT_KEYS) if all(u.get(k) is not None for k in CONTEXT_KEYS) else None)
                 for u in rows]
        # No request in the transcript: every value is unknown. A missing field keeps its total unknown.
        # Output is left out: stream events carry partial output counts, which undercount.
        per_role[role] = {'requests': len(rows) if requests else None,
                          'peak_context': max(sizes) if sizes and None not in sizes else None,
                          'uncached_input': total(('input_tokens', 'cache_creation_input_tokens')),
                          'cached_input': total(('cache_read_input_tokens',))}
    duration = res.get('duration_ms')
    return {'children': len(spawns), 'requested_children': spawns, 'by_role': per_role,
            'observed_models': sorted(usage) or None,
            'cost_usd': res.get('total_cost_usd'),
            'reported_duration_s': None if duration is None else round(duration / 1000),
            'tokens': usage or None, 'final': (res.get('result') or '')[-1500:] or None}


def run(job):
    arm, (plug, entry), task = job
    model, effort, budget, text = TASKS[task]
    work = long_temp(f'bench-{task}-')
    shutil.copytree(os.path.join(HERE, 'fixtures', task), work, dirs_exist_ok=True)
    for c in (['init', '-q'], ['add', '-A'], ['-c', 'user.name=bench', '-c', 'user.email=bench@example.com', 'commit', '-qm', 'base']):
        subprocess.run(['git', '-C', work] + c, check=True, capture_output=True)
    prompt = (f"{entry} {text} Test command: {TEST}\n"
              "This run is approved: do not wait for a go. If you need a plan file, use plans/plan.md. Autonomy: run. Do not commit.")
    t0 = time.time()
    r = subprocess.run([shutil.which('claude'), '-p', '--model', model, '--effort', effort, '--output-format', 'stream-json',
                        '--verbose', '--max-budget-usd', str(budget), '--setting-sources', 'project', '--strict-mcp-config',
                        '--plugin-dir', plug, '--permission-mode', 'acceptEdits', '--allowedTools',
                        'Bash,Read,Edit,Write,Glob,Grep,Agent,SendMessage,ListAgents,Skill'],
                       cwd=work, input=prompt, capture_output=True, text=True, encoding='utf-8')
    wall = round(time.time() - t0)
    metrics = summarize(r.stdout)
    for f in os.listdir(os.path.join(HERE, 'hidden')):
        if task in f:
            shutil.copy(os.path.join(HERE, 'hidden', f), os.path.join(work, 'tests', f))
    t = subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'tests', '-t', '.'], cwd=work,
                       capture_output=True, text=True, timeout=120)
    lines = t.stderr.strip().splitlines()
    tests = (next((l for l in lines if l.startswith('Ran ')), 'Ran ?') + ' ' + (lines[-1] if lines else '?'))
    ok = lines[-1:] == ['OK'] if lines else False
    if ok or '--keep' not in args:
        shutil.rmtree(work, ignore_errors=True)
    return {'arm': arm, 'task': task, 'requested_session': {'model': model, 'effort': effort}, 'wall_s': wall,
            'tests': tests, 'kept': None if ok or '--keep' not in args else work, **metrics}


if __name__ == '__main__':
    if not tasks or '--help' in args:
        sys.exit(__doc__)
    plugins = {a: arm_plugin(a) for a in arms}
    jobs = [(a, plugins[a], t) for t in tasks for a in arms]
    with ThreadPoolExecutor(min(6, len(jobs))) as pool:
        results = list(pool.map(run, jobs))
    for r in results:
        print(json.dumps(r))
    if out_path:
        json.dump(results, open(out_path, 'w'), indent=1)
    for d, _ in plugins.values():
        shutil.rmtree(d, ignore_errors=True)
