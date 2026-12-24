"""Static checks for the dispatch and orchestrate skills. No model and no network.

Usage: python evals/static/check_skills.py [--catalog <codex debug models JSON>]
Without --catalog, it runs `codex debug models` when codex is on PATH, else skips that check.
"""
import json, os, re, shutil, subprocess, sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), '..', '..'))
SKILLS = os.path.join(ROOT, 'skills')
EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max']
fails = []


def check(ok, name):
    print(('PASS ' if ok else 'FAIL ') + name)
    if not ok:
        fails.append(name)


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def md_files():
    out = [os.path.join(ROOT, 'README.md')]
    for base in ('dispatch', 'orchestrate'):
        for d, _, fs in os.walk(os.path.join(SKILLS, base)):
            out += [os.path.join(d, f) for f in fs if f.endswith('.md')]
    return out


def slug(h):
    return re.sub(r'[^\w\- ]', '', h.lower()).replace(' ', '-')


def links():
    bad = []
    for f in md_files():
        for t in re.findall(r'\]\(([^)\s]+)\)', read(f)):
            if t.startswith(('http://', 'https://')):
                continue
            p, _, a = t.partition('#')
            q = os.path.normpath(os.path.join(os.path.dirname(f), p)) if p else f
            if not os.path.exists(q):
                bad.append(f'{f}: {t}')
            elif a and os.path.isfile(q) and a not in [slug(h) for h in re.findall(r'^#+ (.+)$', read(q), re.M)]:
                bad.append(f'{f}: #{a}')
    check(not bad, 'every relative link and anchor resolves' + (': ' + '; '.join(bad) if bad else ''))


def table_rows(text, heading):
    m = re.search(r'^## ' + heading + r'\n(.*?)(?=^## |\Z)', text, re.M | re.S)
    return re.findall(r'^\| `([\w-]+)` \| (.+?) \|\s*$', m.group(1), re.M) if m else []


def routes(catalog):
    policy = read(os.path.join(SKILLS, 'orchestrate', 'profiles.md'))
    names = [n for n, _ in table_rows(policy, 'Assignments')]
    check(len(names) == 15, f'policy lists 15 assignments (found {len(names)})')
    for p in ('anthropic', 'openai'):
        text = read(os.path.join(SKILLS, 'orchestrate', 'providers', p + '.md'))
        rows = table_rows(text, 'Routes')
        check([n for n, _ in rows] == names, f'{p}: route rows match the assignment list')
        order = re.findall(r'^\| (\d) \| \w+ \| (.+?) \|\s*$', text, re.M)
        known = {i: int(r) for r, ids in order for i in re.findall(r'`([^`]+)`', ids)}
        check(bool(known), f'{p}: capability order is present')
        cells_ok, rank_ok = True, True
        for n, cells in rows:
            cs = [c.strip() for c in cells.split('|')]
            if len(cs) != 3:
                cells_ok = False
                continue
            ranks = []
            for c in cs:
                m, _, e = c.partition(' / ')
                if m not in known or e not in EFFORTS[:4]:
                    cells_ok = False
                    print(f'     bad cell {p} {n}: {c}')
                elif catalog and p == 'openai' and (m not in catalog or e not in catalog[m]):
                    cells_ok = False
                    print(f'     not in catalog {p} {n}: {c}')
                ranks.append((known.get(m, 0), EFFORTS.index(e) if e in EFFORTS else 0))
            if ranks != sorted(ranks):
                rank_ok = False
                print(f'     column order {p} {n}: {cs}')
        check(cells_ok, f'{p}: every cell names a ranked model and an effort no higher than xhigh'
              + (' that the Codex catalog offers' if catalog and p == 'openai' else ''))
        check(rank_ok, f'{p}: Economy <= Balanced <= Deep for every assignment')


def frontmatter():
    for name in ('dispatch', 'orchestrate'):
        text = read(os.path.join(SKILLS, name, 'SKILL.md'))
        m = re.match(r'---\nname: (.+)\ndescription: (.+)\n', text)
        check(bool(m) and m.group(1) == name and len(m.group(2)) <= 1024, f'{name}: frontmatter name and description')
        check(len(text.splitlines()) < 500, f'{name}: SKILL.md under 500 lines')


def leaf_rule():
    prompts = read(os.path.join(SKILLS, 'orchestrate', 'prompts.md'))
    for t in ('Worker prompt', 'Checker prompt', 'Fix worker prompt'):
        m = re.search(r'^## ' + t + r'\n(.*?)(?=^## |\Z)', prompts, re.M | re.S)
        check(bool(m) and 'Do not spawn agents or start sessions' in m.group(1), f'prompts: {t} forbids delegation')
    routing = read(os.path.join(SKILLS, 'dispatch', 'routing.md'))
    check('Do not spawn agents or start sessions' in routing, 'dispatch: child prompt forbids delegation')
    agent = read(os.path.join(SKILLS, 'orchestrate', 'agents', 'leaf.md'))
    check(re.search(r'^disallowedTools:.*\bAgent\b', agent, re.M) is not None, 'leaf agent removes the Agent tool')
    market = json.loads(read(os.path.join(ROOT, '.claude-plugin', 'marketplace.json')))
    entry = next(p for p in market['plugins'] if p['name'] == 'orchestrate')
    check('./skills/orchestrate/agents/leaf.md' in entry.get('agents', []), 'marketplace ships the leaf agent')


def launch_and_ownership():
    scripts = os.path.join(SKILLS, 'orchestrate', 'scripts')
    check(all(os.path.exists(os.path.join(scripts, f)) for f in ('codex-launch.sh', 'codex-launch.ps1', 'state-id.sh', 'state-id.ps1')),
          'launcher and state-id scripts exist for sh and PowerShell')
    launch = read(os.path.join(SKILLS, 'orchestrate', 'harnesses', 'codex-launch.md'))
    check('codex-launch.sh' in launch and 'Do not set `prefix_rule`' in launch and '"$orchestrate' not in launch,
          'Codex launch uses the launcher, sends the prompt by file, and sets no reusable approval prefix')
    for f in ('codex-launch.sh', 'codex-launch.ps1'):
        text = read(os.path.join(scripts, f))
        check('bypass' not in text.lower() and 'prefix' not in text.lower(), f'{f} passes no bypass flag')
    dispatch = read(os.path.join(SKILLS, 'dispatch', 'SKILL.md'))
    check('| Orchestrate | The orchestrator' in dispatch, 'dispatch names one check owner per route')
    routing = read(os.path.join(SKILLS, 'dispatch', 'routing.md'))
    one_agent = routing[routing.index('## One agent'):routing.index('## Check')]
    check('"Check"' not in one_agent and 'follow "Check"' not in one_agent, 'the one-agent steps do not start a second check')


def no_old_terms():
    hits = []
    for f in md_files():
        if f.endswith(os.path.join('orchestrate', 'README.md')):
            continue
        for i, line in enumerate(read(f).splitlines(), 1):
            if re.search(r'\btiers?\b|\bhost mode\b|\bagent mode\b|\bsensors?\b', line, re.I):
                hits.append(f'{os.path.relpath(f, ROOT)}:{i}')
    check(not hits, 'no 1.x terms (tier, host mode, agent mode, sensor)' + (': ' + ', '.join(hits) if hits else ''))
    core = ['SKILL.md', 'prompts.md', 'profiles.md'] + ['harnesses/' + h for h in os.listdir(os.path.join(SKILLS, 'orchestrate', 'harnesses'))]
    hits = []
    for c in core:
        for i, line in enumerate(read(os.path.join(SKILLS, 'orchestrate', c)).splitlines(), 1):
            if i > 4 and re.search(r'\b(haiku|sonnet|opus|gpt-[\w.-]+|copilot)\b', line, re.I) and '"routes"' not in line and '"anthropic"' not in line and '"openai"' not in line:
                hits.append(f'{c}:{i}')
    check(not hits, 'core files name no models' + (': ' + ', '.join(hits) if hits else ''))


def config_example():
    text = read(os.path.join(SKILLS, 'orchestrate', 'profiles.md'))
    m = re.search(r'```json\n(.*?)```', text, re.S)
    try:
        d = json.loads(m.group(1))
        ok = (d['profile'] in ('economy', 'balanced', 'deep') and set(d['routes']) <= {'anthropic', 'openai'}
              and set(d['context']) <= {'root', 'worker', 'margin'})
    except Exception:
        ok = False
    check(ok, 'policy config example is valid JSON with known keys')


def section(text, heading, level='##'):
    m = re.search(r'^' + level + ' ' + re.escape(heading) + r'\n(.*?)(?=^' + level + r' |\Z)', text, re.M | re.S)
    return m.group(1) if m else ''


def context_lifecycle():
    o = os.path.join(SKILLS, 'orchestrate')
    policy = read(os.path.join(o, 'profiles.md'))
    ctx = section(policy, 'Context lifecycle')
    check(bool(ctx), 'policy has a context lifecycle section')
    words = len(ctx.split())
    check(0 < words <= 520, f'context lifecycle stays under 520 words of prompt overhead (found {words})')
    hits = re.findall(r'(\bclaude code|codex|vs code|anthropic|openai|/compact|/clear|/new|--autocompact|spawn_agent|SendMessage)', ctx, re.I)
    check(not hits, 'context lifecycle names no provider, harness, command or tool' + (f': {hits}' if hits else ''))
    for rel in (('dispatch', 'SKILL.md'), ('dispatch', 'routing.md'), ('orchestrate', 'SKILL.md')):
        check('profiles.md#context-lifecycle' in read(os.path.join(SKILLS, *rel)), f'{"/".join(rel)} links the context lifecycle')
    rows = ('Compaction', 'Fresh continuation', 'Children at a checkpoint')
    for h in sorted(f for f in os.listdir(os.path.join(o, 'harnesses')) if f != 'codex-launch.md'):
        c = section(read(os.path.join(o, 'harnesses', h)), 'Context')
        check(all(re.search(r'^\| ' + r + r' \|', c, re.M) for r in rows), f'{h}: Context section states compaction, continuation and child rules')
    record = section(policy, 'Run record')
    check(all(k in record for k in ('Requests:', 'Peak context', 'Context events:', 'root <values> / children <values>', 'one row `root`')),
          'run record has requests, peak context, root and child tokens, and context events')
    check('never skip a required check' in record and 'never lower' in record.lower() and 'account limits' in record,
          'metrics may inform context decisions but never lower quality, skip a check, or use account limits')
    bad = []
    for f in md_files():
        for i, line in enumerate(read(f).splitlines(), 1):
            if re.search(r'five-hour|5-hour|weekly|\bresets?\b|subscription|credits?\b|billing|\bprices?\b|quota|allowance|rate.limit', line, re.I):
                bad.append(f'{os.path.relpath(f, ROOT)}:{i}')
    check(not bad, 'skills name no usage windows, quotas, plans, credits or prices' + (': ' + ', '.join(bad) if bad else ''))
    skill = read(os.path.join(o, 'SKILL.md'))
    check('Never run two orchestrators on one plan' in skill and 'bypass a sandbox' in skill, 'orchestrate forbids a second orchestrator and sandbox bypass')
    check('`CONTINUE`' in skill and '`CONTINUE`' in read(os.path.join(SKILLS, 'dispatch', 'routing.md'))
          and '`CONTINUE`' in read(os.path.join(o, 'harnesses', 'codex-launch.md')), 'CONTINUE is sent by the orchestrator and handled by dispatch and Codex')
    prompts = read(os.path.join(o, 'prompts.md'))
    for t in ('Worker prompt', 'Checker prompt', 'Fix worker prompt'):
        check('<report file>' in section(prompts, t), f'prompts: {t} writes a report file')


def efficiency():
    """Rules that keep per-request overhead small and installed copies working."""
    out = []
    for base in ('dispatch', 'orchestrate'):
        for d, _, fs in os.walk(os.path.join(SKILLS, base)):
            for f in (x for x in fs if x.endswith('.md')):
                path = os.path.join(d, f)
                for t in re.findall(r'\]\(([^)\s#]+)', read(path)):
                    if t.startswith(('http://', 'https://')):
                        continue
                    rel = os.path.relpath(os.path.normpath(os.path.join(d, t)), SKILLS).replace(os.sep, '/')
                    if rel.split('/')[0] not in ('dispatch', 'orchestrate'):
                        out.append(f'{os.path.relpath(path, ROOT)}: {t}')
    check(not out, 'no relative link leaves the installed dispatch and orchestrate folders' + (': ' + '; '.join(out) if out else ''))
    for name in ('dispatch', 'orchestrate'):
        m = re.search(r'^description: (.+)$', read(os.path.join(SKILLS, name, 'SKILL.md')), re.M)
        check(bool(m) and len(m.group(1)) <= 400, f'{name}: description under 400 characters, because the skill list goes into every request')
    fast = ('inventory', 'mechanical-edit', 'mechanical-verification')
    dispatch = read(os.path.join(SKILLS, 'dispatch', 'SKILL.md'))
    four = section(dispatch, '4. Resolve the profile and the route')
    check(all(f'`{a}`' in four for a in fast), 'dispatch names the fast-path assignments')
    check('not valid JSON' in four.split('**Fast path.**')[0] and 'No config file has `routes`' in four
          and 'The profile is `economy` or `balanced`' in four,
          'dispatch validates the config before the fast path, and route overrides take the full lookup')
    check(os.path.exists(os.path.join(SKILLS, 'orchestrate', 'scripts', 'codex-usage.py')), 'codex-usage.py exists for codex-usage.sh')
    policy_text = read(os.path.join(SKILLS, 'orchestrate', 'profiles.md'))
    ask = section(policy_text, 'Ask before an expensive path')
    check(bool(ask) and 'recommendation' in ask and 'required check' in ask and 'during the work' in ask,
          'policy asks before an expensive path, during the work too, and never skips a required check')
    skill_text = read(os.path.join(SKILLS, 'orchestrate', 'SKILL.md'))
    check('Spawn it again only when it has stopped' in skill_text and 'ask the user' in skill_text,
          'resume does not respawn a child that may still run')
    for p in ('anthropic', 'openai'):
        text = read(os.path.join(SKILLS, 'orchestrate', 'providers', p + '.md'))
        order = re.findall(r'^\| (\d) \| \w+ \| (.+?) \|\s*$', text, re.M)
        lowest = {i for r, ids in order if r == '1' for i in re.findall(r'`([^`]+)`', ids)}
        rows = dict(table_rows(text, 'Routes'))
        cols = {'inventory': 3, 'mechanical-edit': 3, 'mechanical-verification': 2}
        ok = all(c.strip().partition(' / ')[0] in lowest and c.strip().endswith('/ low')
                 for a in fast for c in rows.get(a, '|||').split('|')[:cols[a]])
        check(ok, f'{p}: fast-path cells are the lowest rank at low in Economy and Balanced, and inventory and '
              'mechanical-edit also in Deep, so any model meets them')
    scripts = os.path.join(SKILLS, 'orchestrate', 'scripts')
    check(all(os.path.exists(os.path.join(scripts, f'{n}.{x}')) for n in ('run-check', 'codex-usage') for x in ('sh', 'ps1')),
          'run-check and codex-usage exist for sh and PowerShell')
    policy = read(os.path.join(SKILLS, 'orchestrate', 'profiles.md'))
    ctx, record = section(policy, 'Context lifecycle'), section(policy, 'Run record')
    check('Owner:' in ctx and 'released' in ctx and 'active' in ctx, 'the checkpoint names one owner, and a handoff releases it')
    check(all(k in record for k in ('`measured`', '`self-reported`', '`aggregate`', '`unknown`', 'never added', 'row `other`', 'Outcomes:', 'Repeats:')),
          'run record marks each value by source, keeps children and a security reviewer apart, and counts outcomes and repeats')
    hosts = [read(os.path.join(SKILLS, 'orchestrate', 'harnesses', h)) for h in ('codex.md', 'vscode-host.md')]
    check(all('once' in h and 'batch of callbacks' in h and 'after each callback' not in h for h in hosts),
          'leaf-rule listing runs once per batch of callbacks, not after each one')


def load_catalog(argv):
    if '--catalog' in argv:
        path = argv[argv.index('--catalog') + 1]
        data = json.loads(read(path))
    elif shutil.which('codex'):
        data = json.loads(subprocess.run(['codex', 'debug', 'models'], capture_output=True, text=True, encoding='utf-8', shell=os.name == 'nt').stdout)
    else:
        print('SKIP OpenAI cells against the Codex catalog (no codex, no --catalog)')
        return None
    return {m['slug']: [e['effort'] for e in m['supported_reasoning_levels']] for m in data['models']}


if __name__ == '__main__':
    cat = load_catalog(sys.argv)
    links(); routes(cat); frontmatter(); leaf_rule(); launch_and_ownership(); no_old_terms(); config_example(); context_lifecycle(); efficiency()
    print(f'failures: {len(fails)}')
    sys.exit(1 if fails else 0)
