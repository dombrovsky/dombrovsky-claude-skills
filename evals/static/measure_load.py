"""Bytes of skill text that each route loads into context, for a git ref and the working tree.

No model. The read lists follow what the skills tell a model to read. They give instruction size
only: a smaller number is no proof of a cheaper run, because requests and tool output also count.
Every later request of the session carries these bytes again.

Usage: python evals/static/measure_load.py [--ref <git ref>] [--harness codex] [--provider openai]
"""
import os, re, subprocess, sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
args = sys.argv[1:]
opt = lambda k, d: args[args.index(k) + 1] if k in args else d
REF, HARNESS, PROVIDER = opt('--ref', 'main'), opt('--harness', 'codex'), opt('--provider', 'openai')


def reader(ref):
    def read(rel):
        if ref is None:
            p = os.path.join(ROOT, rel)
            return open(p, 'rb').read().decode('utf-8') if os.path.exists(p) else None
        r = subprocess.run(['git', '-C', ROOT, 'show', f'{ref}:{rel}'], capture_output=True)
        return r.stdout.decode('utf-8') if r.returncode == 0 else None
    return read


def routes(read):
    d, o = 'skills/dispatch/', 'skills/orchestrate/'
    policy = [o + 'profiles.md', o + f'providers/{PROVIDER}.md']
    spawn = [d + 'routing.md', o + f'harnesses/{HARNESS}.md', o + 'prompts.md']
    fast = '**Fast path.**' in (read(d + 'SKILL.md') or '')
    return {
        'dispatch, trivial task': [d + 'SKILL.md'] + ([] if fast else policy),
        'dispatch, direct after lookup': [d + 'SKILL.md'] + policy,
        'dispatch, one agent': [d + 'SKILL.md'] + policy + spawn,
        'orchestrator setup': [o + 'SKILL.md'] + policy + [o + f'harnesses/{HARNESS}.md', o + 'prompts.md'],
    }


def descriptions(read):
    n = 0
    for s in ('dispatch', 'orchestrate'):
        m = re.search(r'^description: (.+)$', read(f'skills/{s}/SKILL.md') or '', re.M)
        n += len(m.group(1).encode()) if m else 0
    return n


def measure(ref):
    read = reader(ref)
    size = lambda files: sum(len((read(f) or '').encode()) for f in files)
    out = {k: size(v) for k, v in routes(read).items()}
    out['skill list entries, every request'] = descriptions(read)
    return out


before, after = measure(REF), measure(None)
print(f'Harness file: {HARNESS}, provider file: {PROVIDER}. Bytes of UTF-8 text.')
print(f'| Route | {REF} | working tree | change |')
print('| --- | --- | --- | --- |')
for k in after:
    b, a = before.get(k, 0), after[k]
    print(f'| {k} | {b} | {a} | {a - b:+d} ({(a - b) / b * 100:+.0f}%) |' if b else f'| {k} | {b} | {a} | n/a |')
