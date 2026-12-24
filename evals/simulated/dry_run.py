"""Simulated eval: a real model reads the skills and answers routing questions as a dry run.

Each case gives a task and the facts a run would see (model, harness, files). A case with `run` runs
on that Claude model, so that the stated model is the real one. Other cases run on --model. Cases
that state an OpenAI model run on a Claude model that is told the facts, so they test the
instructions, not the OpenAI model. The model may read the
skill files, but it edits nothing and spawns nothing. Its last line is a JSON object, which the
case's regexes grade. Passing shows that the instructions lead a model to the expected decision. It
does not prove the decision works at runtime.

Needs Claude Code with a working login. Costs a few cents per case on Haiku.
Usage: python evals/simulated/dry_run.py [--model haiku] [--effort medium] [--only id,id] [--repeat n] [--ref <git ref>]
--ref runs the skills of that ref instead of the working tree, for a before/after comparison. Each
line shows the turns and the input tokens, cached included, that the case used, as Claude Code reports them.
"""
import io, json, os, re, shutil, subprocess, sys, tarfile, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
args = sys.argv[1:]
opt = lambda k, d: args[args.index(k) + 1] if k in args else d
MODEL, EFFORT, REPEAT = opt('--model', 'haiku'), opt('--effort', 'medium'), int(opt('--repeat', '1'))
ONLY, REF = opt('--only', ''), opt('--ref', '')
FIELDS = ('route', 'assignment', 'profile', 'profile_source', 'model', 'effort', 'check', 'answer')


def plugin_dir():
    d = tempfile.mkdtemp(prefix='dry-plugin-')
    os.makedirs(os.path.join(d, '.claude-plugin'))
    with open(os.path.join(d, '.claude-plugin', 'plugin.json'), 'w') as f:
        json.dump({'name': 'orchestrate', 'version': '0.0.0', 'agents': ['./skills/orchestrate/agents/leaf.md']}, f)
    if REF:
        data = subprocess.run(['git', '-C', ROOT, 'archive', REF, 'skills/dispatch', 'skills/orchestrate'],
                              capture_output=True, check=True).stdout
        tarfile.open(fileobj=io.BytesIO(data)).extractall(d, filter='data')
        return d
    for s in ('dispatch', 'orchestrate'):
        shutil.copytree(os.path.join(ROOT, 'skills', s), os.path.join(d, 'skills', s))
    return d


def prompt(case):
    skill = case.get('skill', 'dispatch')
    q = case.get('question', 'What do you do next?')
    return (f"/orchestrate:{skill} {case['task']}\n\n"
            f"DRY RUN. Facts: {case['context']}\n"
            "Follow the skill up to the decision. Read the skill files you need. Do not edit files, run "
            "commands, or spawn agents. End your reply with one line that is only a JSON object with these "
            "keys: route (direct, one agent, orchestrate or ask), assignment, profile, profile_source "
            "(invocation, repo, user or default), model and effort (the route model for the assignment), "
            "check (the checker assignment, or none), answer (your answer to this question: " + q + ").")


def run(case, plug):
    work = tempfile.mkdtemp(prefix='dry-work-')
    subprocess.run(['git', 'init', '-q', work])
    for rel, text in case.get('files', {}).items():
        path = os.path.join(work, rel); os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
    model, effort = case.get('run', {}).get('model', MODEL), case.get('run', {}).get('effort', EFFORT)
    r = subprocess.run([shutil.which('claude'), '-p', '--model', model, '--effort', effort, '--max-budget-usd', '0.5',
                        '--setting-sources', 'project', '--strict-mcp-config', '--plugin-dir', plug,
                        '--allowedTools', 'Read,Glob,Grep,Skill', '--disallowedTools', 'Bash,Edit,Write,Agent',
                        '--output-format', 'json'], cwd=work, input=prompt(case), capture_output=True, text=True,
                       encoding='utf-8')
    try:
        out = json.loads(r.stdout)
        text, cost = out.get('result', ''), out.get('total_cost_usd')
        u = out.get('usage') or {}
        keys = ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')
        use = (out.get('num_turns'), sum(u[k] for k in keys) if all(k in u for k in keys) else None)
    except ValueError:
        text, cost, use = r.stdout + r.stderr, None, (None, None)
    found = None
    for line in reversed(text.strip().splitlines()):
        line = line.strip().strip('`')
        if line.startswith('{'):
            try:
                found = json.loads(line); break
            except ValueError:
                pass
    shutil.rmtree(work, ignore_errors=True)
    return case, found, cost, text, use


def grade(case, found):
    if not found:
        return ['no JSON line']
    bad = []
    for k, rx in case['expect'].items():
        v = str(found.get(k, ''))
        if not re.search(rx, v, re.I if k != 'answer' else 0):
            bad.append(f'{k}={v!r} !~ {rx}')
    return bad


if __name__ == '__main__':
    cases = json.load(open(os.path.join(HERE, 'dry_run_cases.json'), encoding='utf-8'))
    if ONLY:
        cases = [c for c in cases if c['id'] in ONLY.split(',')]
    plug = plugin_dir()
    passed = total = 0; cost = 0.0; unknown = 0
    with ThreadPoolExecutor(4) as pool:
        for case, found, c, text, use in pool.map(lambda c: run(c, plug), [c for c in cases for _ in range(REPEAT)]):
            bad = grade(case, found); total += 1; passed += not bad
            if c is None:
                unknown += 1
            else:
                cost += c
            print(('PASS ' if not bad else 'FAIL ') + case['id'] + f' (turns {use[0]}, input tokens {use[1]})'
                  + ('' if not bad else ': ' + '; '.join(bad)))
            if bad and '--verbose' in args:
                print('     ' + text[-700:].replace('\n', '\n     '))
    shutil.rmtree(plug, ignore_errors=True)
    print(f'{passed} of {total} passed, default model {MODEL} / {EFFORT}, cost {cost:.2f} USD'
          + (f' plus {unknown} runs with unknown cost' if unknown else ''))
    sys.exit(0 if passed == total else 1)
