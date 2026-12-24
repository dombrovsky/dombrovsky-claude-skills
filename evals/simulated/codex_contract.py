"""Simulated runtime eval: the real Codex CLI against a scripted model server.

It checks the Codex tool contract that the skills depend on. No OpenAI account is used, and no
model reasons: the server answers with fixed tool calls. Passing proves the harness behavior, not
that a real model follows the skills.

It also runs the exact launcher scripts, scripts/codex-launch.sh and codex-launch.ps1, in sh and
pwsh, and the usage extractors, scripts/codex-usage.sh and codex-usage.ps1, on real rollout files.
scenario_overhead prints the bytes that every request carries before any work: tool schemas, base
instructions, the skill list and an injected skill. Only the current Codex is supported (tested: 0.180.0).

Usage: python evals/simulated/codex_contract.py [--codex <path to codex>] [--old-codex <path>]
--old-codex checks that the launcher refuses a Codex without exec --effort.
"""
import itertools, json, os, shutil, socket, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

args = sys.argv[1:]
CODEX = args[args.index('--codex') + 1] if '--codex' in args else shutil.which('codex')
LAUNCH = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'skills', 'orchestrate', 'scripts'))
if not CODEX:
    sys.exit('codex not found: install @openai/codex or pass --codex')
fails = []


def check(ok, name):
    print(('PASS ' if ok else 'FAIL ') + name)
    if not ok:
        fails.append(name)


class Script:
    """Answers each request by role. A role is chosen by a marker in the first user message."""

    def __init__(self, steps, all_root=False):
        self.steps, self.requests, self.slow, self.users = steps, [], set(), []
        self.all_root = all_root  # the launcher scenario has no children

    def answer(self, body):
        raw = json.dumps(body)
        user = ' '.join(c.get('text', '') for i in body['input'] if i.get('role') == 'user'
                        for c in i.get('content', []) if isinstance(c, dict))
        root = self.all_root or 'You are `/root`, the primary' in raw
        self.users.extend(c.get('text', '') for i in body['input'] if i.get('role') == 'user'
                          for c in i.get('content', []) if isinstance(c, dict))
        role = next((m for m in self.steps if m in user), 'other') if root else 'leaf'
        if not root and 'LEAF2' in raw:
            role = 'leaf2'
        done = sum('call_output' in i.get('type', '') for i in body['input'])
        self.requests.append({'role': role, 'model': body['model'], 'effort': body.get('reasoning', {}).get('effort'),
                              'raw': raw, 'outputs': [json.dumps(i) for i in body['input'] if 'call_output' in i.get('type', '')]})
        if role in self.slow:
            time.sleep(8)
        steps = self.steps.get(role, [])
        if done < len(steps):
            name, arguments = steps[done]
            ns = 'functions' if name == 'list_agent_models' else 'collaboration'
            return {'type': 'function_call', 'id': 'f', 'call_id': f'c{len(self.requests)}', 'name': name,
                    'namespace': ns, 'arguments': json.dumps(arguments)}
        return {'type': 'message', 'role': 'assistant', 'id': 'm',
                'content': [{'type': 'output_text', 'text': f'DONE {role}: finished | outputs: none | needs-user: no'}]}


def serve(script):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            self.send_response(404); self.end_headers()

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get('content-length', 0))))
            item = script.answer(body)
            try:
                self.send_response(200); self.send_header('content-type', 'text/event-stream'); self.end_headers()
                usage = {'input_tokens': 100, 'input_tokens_details': {'cached_tokens': 40}, 'output_tokens': 10,
                         'output_tokens_details': {'reasoning_tokens': 3}, 'total_tokens': 110}
                for t, x in [('response.created', {'response': {'id': 'r'}}),
                             ('response.output_item.done', {'output_index': 0, 'item': item}),
                             ('response.completed', {'response': {'id': 'r', 'usage': usage}})]:
                    self.wfile.write(f"event: {t}\ndata: {json.dumps({'type': t, **x})}\n\n".encode())
            except OSError:
                pass
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    srv = ThreadingHTTPServer(('127.0.0.1', port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def setup(script, config=''):
    srv, port = serve(script)
    home = tempfile.mkdtemp(prefix='codex-home-')
    work = os.path.join(home, 'work'); os.makedirs(work)
    with open(os.path.join(home, 'config.toml'), 'w') as f:
        f.write(f'model="gpt-6.2-sol"\nmodel_provider="mock"\n{config}\n[model_providers.mock]\nname="mock"\n'
                f'base_url="http://127.0.0.1:{port}/v1"\nwire_api="responses"\nrequires_openai_auth=false\n')
    return home, work, dict(os.environ, CODEX_HOME=home), srv


def codex(script, prompt, extra=(), config='', timeout=60, resume=None):
    srv, port = serve(script)
    home = tempfile.mkdtemp(prefix='codex-home-')
    work = os.path.join(home, 'work'); os.makedirs(work)
    with open(os.path.join(home, 'config.toml'), 'w') as f:
        f.write(f'model="gpt-6.2-sol"\nmodel_provider="mock"\n{config}\n[model_providers.mock]\nname="mock"\n'
                f'base_url="http://127.0.0.1:{port}/v1"\nwire_api="responses"\nrequires_openai_auth=false\n')
    env = dict(os.environ, CODEX_HOME=home)
    cmd = [CODEX, 'exec', '--skip-git-repo-check', '--json', '-s', 'workspace-write', '-C', work, *extra, prompt]
    try:
        out = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', timeout=timeout,
                             stdin=subprocess.DEVNULL, shell=False).stdout
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b'').decode('utf-8', 'replace') if isinstance(e.stdout, bytes) else (e.stdout or '')
    return out, home, work, env, srv


def by_role(script, role):
    return [r for r in script.requests if r['role'] == role]


def scenario_spawn():
    s = Script({'SPAWN': [('list_agent_models', {}),
                          ('spawn_agent', {'task_name': 's1', 'message': 'LEAF task', 'model': 'gpt-6-luna',
                                           'reasoning_effort': 'low', 'fork_turns': 'none'}),
                          ('wait_agent', {'timeout_ms': 20000}), ('list_agents', {})]})
    codex(s, 'SPAWN root task')[4].shutdown()
    leaf = by_role(s, 'leaf')
    check(bool(leaf) and all((r['model'], r['effort']) == ('gpt-6-luna', 'low') for r in leaf),
          'spawn_agent applies the requested model and effort to the child')
    check(bool(leaf) and 'SPAWN root task' not in leaf[0]['raw'], 'fork_turns "none" keeps the parent history out of the child')
    last = by_role(s, 'SPAWN')[-1]['outputs']
    check(any('/root/s1' in o and 'DONE leaf' in o for o in last), 'list_agents shows the finished child and its final answer')


def scenario_invalid():
    s = Script({'BAD': [('spawn_agent', {'task_name': 'a', 'message': 'LEAF x', 'model': 'no-such-model',
                                         'reasoning_effort': 'low', 'fork_turns': 'none'}),
                        ('spawn_agent', {'task_name': 'b', 'message': 'LEAF x', 'model': 'gpt-6-luna',
                                         'reasoning_effort': 'ultra', 'fork_turns': 'none'})]})
    codex(s, 'BAD root task')[4].shutdown()
    outs = by_role(s, 'BAD')[-1]['outputs']
    check(any('Unknown model' in o for o in outs), 'spawn_agent rejects an unknown model and lists valid ones')
    check(any('not supported for model' in o for o in outs), 'spawn_agent rejects an unsupported effort and lists valid ones')
    check(not by_role(s, 'leaf'), 'no child starts after a rejected spawn')


def usage(home, sid):
    out = {}
    for shell, cmd in (('sh', [shutil.which('sh'), os.path.join(LAUNCH, 'codex-usage.sh'), sid, '--home', home]),
                       ('pwsh', [shutil.which('pwsh') or '', '-NoProfile', '-File', os.path.join(LAUNCH, 'codex-usage.ps1'), sid, '-CodexHome', home])):
        if cmd[0]:
            out[shell] = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8').stdout.replace('\r', '').strip()
    return out


def visible_text(body):
    """The text the model reads: every input item except the tool schemas."""
    return json.dumps([i for i in body['input'] if i.get('type') != 'additional_tools'])


def scenario_overhead():
    s = Script({'OVH': [('spawn_agent', {'task_name': 's1', 'message': 'LEAF task', 'model': 'gpt-6-luna',
                                         'reasoning_effort': 'low', 'fork_turns': 'none'}), ('wait_agent', {'timeout_ms': 20000})]})
    srv, port = serve(s)
    home, work, env, _ = setup(Script({}))
    with open(os.path.join(home, 'config.toml'), 'w') as f:
        f.write(f'model="gpt-6.2-sol"\nmodel_provider="mock"\n[model_providers.mock]\nname="mock"\n'
                f'base_url="http://127.0.0.1:{port}/v1"\nwire_api="responses"\nrequires_openai_auth=false\n')
    subprocess.run(['git', 'init', '-q', work], check=True)
    for k in ('dispatch', 'orchestrate'):
        shutil.copytree(os.path.join(LAUNCH, '..', '..', k), os.path.join(work, '.agents', 'skills', k))
    out = subprocess.run([CODEX, 'exec', '--skip-git-repo-check', '--json', '-s', 'workspace-write', '-C', work, '-m', 'gpt-6.2-sol',
                          '--effort', 'medium', 'OVH $dispatch fix the typo'], env=env, capture_output=True, text=True,
                         encoding='utf-8', timeout=90, stdin=subprocess.DEVNULL).stdout
    srv.shutdown()
    root, leaf = by_role(s, 'OVH'), by_role(s, 'leaf')
    if not root or not leaf:
        check(False, 'the overhead run has a root and a leaf request'); return
    print('     bytes per request before any work (JSON):')
    for name, r in (('root', root[0]), ('leaf', leaf[0])):
        b = json.loads(r['raw']); parts = {}
        for i in b['input']:
            text = json.dumps(i)
            key = ('tool schemas' if i.get('type') == 'additional_tools' else 'injected skill' if '<skill>' in text
                   else 'base instructions' if 'You are Codex' in text else 'skill list' if '<skills_instructions>' in text
                   else 'multi-agent' if 'multi_agent' in text else 'other')
            parts[key] = parts.get(key, 0) + len(text)
        print(f'     {name}: total {len(r["raw"])} | ' + ' | '.join(f'{k} {v}' for k, v in sorted(parts.items())))
    first = json.loads(root[0]['raw'])
    check('<name>dispatch</name>' in visible_text(first) and 'Escalate on evidence' in visible_text(first),
          'observed: $dispatch injects the whole SKILL.md, so the skill must not tell the model to read it')
    check('gpt-6.2-sol' not in visible_text(first) and 'medium' not in visible_text(first),
          'observed: the model does not see its own model id or effort')
    turns = [json.loads(l)['usage'] for l in out.splitlines() if '"turn.completed"' in l]
    check(len(turns) == 1 and turns[0]['input_tokens'] == 100 * len(root),
          'observed: turn.completed counts the root requests only, not the child')
    sid = next((json.loads(l)['thread_id'] for l in out.splitlines() if '"thread.started"' in l), '')
    rows = usage(home, sid)
    want = [f'/root | gpt-6.2-sol | medium | {len(root)} | 100 | {100 * len(root)} | {40 * len(root)} | {10 * len(root)} | {3 * len(root)} | -',
            '/root/s1 | gpt-6-luna | low | 1 | 100 | 100 | 40 | 10 | 3 | -', 'children | - | - | 1 | 100 | 100 | 40 | 10 | 3 | -', 'nested: none']
    for shell, text in rows.items():
        check(all(w in text.splitlines() for w in want),
              f'[{shell}] codex-usage gives requests, peak, tokens, model and effort per agent from real rollouts')
        if not all(w in text.splitlines() for w in want):
            print(text)


def scenario_leaf_violation():
    s = Script({'NEST': [('spawn_agent', {'task_name': 's1', 'message': 'LEAF task', 'model': 'gpt-6-luna',
                                          'reasoning_effort': 'low', 'fork_turns': 'none'}),
                         ('wait_agent', {'timeout_ms': 20000}), ('list_agents', {})],
                'leaf': [('spawn_agent', {'task_name': 'x1', 'message': 'LEAF2 nested', 'model': 'gpt-6-luna',
                                          'reasoning_effort': 'low', 'fork_turns': 'none'})]})
    out, home, _, _, srv = codex(s, 'NEST root task', config='[agents]\nmax_depth = 1\n')
    srv.shutdown()
    check(bool(by_role(s, 'leaf2')), 'observed: a child can spawn its own child, even with agents.max_depth = 1')
    last = by_role(s, 'NEST')[-1]['outputs']
    check(any('/root/s1/x1' in o for o in last), 'list_agents exposes the nested path, so the orchestrator can detect it')
    sid = next((json.loads(l)['thread_id'] for l in out.splitlines() if '"thread.started"' in l), '')
    for shell, text in usage(home, sid).items():
        check('nested: /root/s1/x1' in text, f'[{shell}] codex-usage lists the nested child')


def scenario_launch_and_resume():
    s = Script({'ORCH': [('spawn_agent', {'task_name': 's1', 'message': 'LEAF task', 'model': 'gpt-6-luna',
                                          'reasoning_effort': 'low', 'fork_turns': 'none'}),
                         ('wait_agent', {'timeout_ms': 20000})]})
    result = os.path.join(tempfile.mkdtemp(prefix='codex-result-'), 'result.md')
    out, home, work, env, srv = codex(s, 'ORCH run the plan', extra=['-m', 'gpt-6.2-sol', '--effort', 'medium', '-o', result])
    srv.shutdown()
    orch = by_role(s, 'ORCH')
    check(bool(orch) and all((r['model'], r['effort']) == ('gpt-6.2-sol', 'medium') for r in orch),
          'codex exec starts a root session on the requested model and effort')
    check(any('"name":"spawn_agent"' in r['raw'] or '"name": "spawn_agent"' in r['raw'] for r in orch),
          'the launched session has the agent tools')
    check(bool(by_role(s, 'leaf')), 'the launched session can spawn a leaf')
    check(os.path.exists(result) and open(result).read().startswith('DONE ORCH'), 'the -o file holds the final callback line')
    check('"turn.completed"' in out and '"reasoning_output_tokens"' in out, 'the JSON stream reports input, cached, output and reasoning tokens')

    s2 = Script({'ORCH': [('spawn_agent', {'task_name': 's1', 'message': 'LEAF task', 'model': 'gpt-6-luna',
                                           'reasoning_effort': 'low', 'fork_turns': 'none'}),
                          ('wait_agent', {'timeout_ms': 20000})]})
    s2.slow.add('leaf')
    out, home, work, env, srv = codex(s2, 'ORCH run the plan', extra=['-m', 'gpt-6.2-sol', '--effort', 'medium'], timeout=5)
    tid = next((json.loads(l)['thread_id'] for l in out.splitlines() if '"thread.started"' in l), None)
    check(tid is not None, 'a cancelled launch reports its session id first')
    time.sleep(9)
    s2.slow.clear(); n = len(s2.requests)
    res = subprocess.run([CODEX, 'exec', 'resume', '--skip-git-repo-check', '--json', tid, 'continue'], env=env, cwd=work,
                         capture_output=True, text=True, encoding='utf-8', timeout=60, stdin=subprocess.DEVNULL)
    if '--verbose' in args:
        print(res.stdout[-800:], res.stderr[-800:])
    srv.shutdown()
    after = [r for r in s2.requests[n:] if r['role'] == 'ORCH' or 'continue' in r['raw']]
    check(bool(after) and all((r['model'], r['effort']) == ('gpt-6.2-sol', 'medium') for r in after),
          'codex exec resume continues the session on the same model and effort')
    rows = usage(home, tid)
    sent = len(by_role(s2, 'ORCH'))
    for shell, text in rows.items():
        line = next((l for l in text.splitlines() if l.startswith('/root |')), '')
        events = int(line.split(' | ')[3]) if line else 0
        check(0 < events <= sent and line.endswith('| -'),
              f'[{shell}] observed: after a kill and a resume, one rollout holds {events} token events for {sent} root '
              'requests, with no restart. A killed process can lose its last events, so events are no confirmed request count')


PROMPT = ('$orchestrate profile=balanced LAUNCHTEST Fix "double" and \'single\' quotes, `backticks`, $HOME, '
          '%PATH%, $(whoami) & | ; < > \\ end\nSecond line\twith a tab and Unicode: na\u00efve \u2013 \u2713\n')


def launcher(shell, codex_bin, run_args):
    if shell == 'sh':
        return [shutil.which('sh'), os.path.join(LAUNCH, 'codex-launch.sh'), '--codex', codex_bin.replace('\\', '/')] + run_args
    names = {'--runs': '-Runs', '--prompt-file': '-PromptFile', '--workspace': '-Workspace', '--sandbox': '-Sandbox',
             '--model': '-Model', '--effort': '-Effort', '--resume': '-Resume'}
    return [shutil.which('pwsh'), '-NoProfile', '-File', os.path.join(LAUNCH, 'codex-launch.ps1'), '-Codex', codex_bin] + \
        [names.get(a, a) for a in run_args]


def kill_tree(proc):
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
    else:
        os.killpg(proc.pid, 9)


def scenario_launcher(shell, codex_bin):
    version = subprocess.run([codex_bin, '--version'], capture_output=True, text=True).stdout.strip()
    tag = f'{shell}, {version}'
    s = Script({'LAUNCHTEST': []}, all_root=True)
    home, work, env, srv = setup(s)
    subprocess.run(['git', 'init', '-q', work], check=True)
    runs = os.path.join(home, 'runs'); pf = os.path.join(home, 'prompt.md')
    with open(pf, 'w', encoding='utf-8', newline='\n') as f:
        f.write(PROMPT)
    base = ['--runs', runs, '--prompt-file', pf, '--workspace', work]
    out = subprocess.run(launcher(shell, codex_bin, base + ['--sandbox', 'workspace-write', '--model', 'gpt-6.2-sol',
                                                              '--effort', 'high']), env=env, capture_output=True,
                         text=True, encoding='utf-8', timeout=90, stdin=subprocess.DEVNULL)
    lines = out.stdout.splitlines()
    run = next((l.split(': ', 1)[1] for l in lines if l.startswith('run-dir: ')), None)
    check(out.returncode == 0 and run is not None and 'exit-code: 0' in lines, f'[{tag}] launcher exits 0 and prints the run folder')
    if out.returncode != 0:
        print('     ' + (out.stdout + out.stderr)[-600:])
        if run and os.path.exists(os.path.join(run, 'stderr.log')):
            print('     ' + open(os.path.join(run, 'stderr.log'), encoding='utf-8', errors='replace').read()[-600:])
        srv.shutdown(); return
    check(any(PROMPT.strip() == u.strip() for u in s.users), f'[{tag}] the prompt reaches Codex literally: $orchestrate, quotes, newlines, Unicode')
    root = by_role(s, 'LAUNCHTEST')
    if root and not all((r['model'], r['effort']) == ('gpt-6.2-sol', 'high') for r in root):
        print('     requests:', [(r['model'], r['effort']) for r in root])
    check(bool(root) and all((r['model'], r['effort']) == ('gpt-6.2-sol', 'high') for r in root),
          f'[{tag}] model and effort apply')
    files = set(os.listdir(run)) if run else set()
    check({'prompt.md', 'command.txt', 'events.jsonl', 'session-id', 'result.md', 'exit-code'} <= files,
          f'[{tag}] the run folder holds the session id, events, result and exit code')
    first = next((l for l in lines if l.startswith(('session-id: ', 'exit-code: '))), '')
    check(first.startswith('session-id: '), f'[{tag}] the session id is printed before the exit code')
    out2 = subprocess.run(launcher(shell, codex_bin, base + ['--sandbox', 'workspace-write', '--model', 'gpt-6.2-sol',
                                                               '--effort', 'high']), env=env, capture_output=True,
                          text=True, encoding='utf-8', timeout=90, stdin=subprocess.DEVNULL)
    run2 = next((l.split(': ', 1)[1] for l in out2.stdout.splitlines() if l.startswith('run-dir: ')), None)
    check(run2 is not None and run2 != run, f'[{tag}] a second launch gets its own run folder')

    s.slow.add('LAUNCHTEST')
    proc = subprocess.Popen(launcher(shell, codex_bin, base + ['--sandbox', 'workspace-write', '--model', 'gpt-6.2-sol',
                                                                 '--effort', 'high']), env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True, encoding='utf-8',
                            start_new_session=os.name != 'nt')
    run3 = proc.stdout.readline().strip().split(': ', 1)[-1]
    sid_file, deadline = os.path.join(run3, 'session-id'), time.time() + 20
    while not os.path.exists(sid_file) and time.time() < deadline:
        time.sleep(0.2)
    kill_tree(proc); proc.wait(timeout=10)
    sid = open(sid_file).read().strip() if os.path.exists(sid_file) else None
    check(sid is not None and not os.path.exists(os.path.join(run3, 'exit-code')),
          f'[{tag}] the session id is on disk while the run is still going, before any exit')
    time.sleep(9); s.slow.clear(); n = len(s.requests)
    with open(pf, 'w', encoding='utf-8', newline='\n') as f:
        f.write('continue')
    out4 = subprocess.run(launcher(shell, codex_bin, base + ['--model', 'gpt-6.2-sol', '--effort', 'high', '--resume', sid or 'none']), env=env, capture_output=True,
                          text=True, encoding='utf-8', timeout=90, stdin=subprocess.DEVNULL)
    after = s.requests[n:]
    check(out4.returncode == 0 and bool(after) and all((r['model'], r['effort']) == ('gpt-6.2-sol', 'high') for r in after),
          f'[{tag}] resume through the launcher continues on the same model and effort')
    srv.shutdown()


if __name__ == '__main__':
    for sc in (scenario_spawn, scenario_invalid, scenario_leaf_violation, scenario_launch_and_resume, scenario_overhead):
        print(f'== {sc.__name__}')
        sc()
    shells = [sh for sh in ('sh', 'pwsh') if shutil.which(sh)]
    for shell in shells:
        print(f'== scenario_launcher {shell}')
        scenario_launcher(shell, CODEX)
    if '--old-codex' in args:
        old = args[args.index('--old-codex') + 1]
        for shell in shells:
            tmp = tempfile.mkdtemp(prefix='codex-old-'); pf = os.path.join(tmp, 'p.md')
            open(pf, 'w').write('x')
            o = subprocess.run(launcher(shell, old, ['--runs', os.path.join(tmp, 'runs'), '--prompt-file', pf, '--workspace', tmp,
                                                      '--sandbox', 'workspace-write', '--model', 'm', '--effort', 'high']),
                               capture_output=True, text=True, encoding='utf-8', timeout=60, stdin=subprocess.DEVNULL)
            check(o.returncode == 2 and 'Update Codex' in o.stderr and not os.path.exists(os.path.join(tmp, 'runs')),
                  f'[{shell}] the launcher refuses a Codex without exec --effort, before it creates a run folder')
    print(f'failures: {len(fails)}')
    sys.exit(1 if fails else 0)
