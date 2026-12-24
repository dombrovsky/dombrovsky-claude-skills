"""Deterministic tests for metrics parsing: the benchmark transcript and codex-usage. Missing values stay None or unknown."""
import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'benchmark'))
sys.argv = [sys.argv[0]]
from bench import summarize  # noqa: E402

fails = []


def check(ok, name):
    print(('PASS ' if ok else 'FAIL ') + name)
    if not ok:
        fails.append(name)


empty = summarize('')
check(empty['cost_usd'] is None and empty['tokens'] is None and empty['reported_duration_s'] is None,
      'no result event: cost, tokens and duration are None')
check(empty['observed_models'] is None and empty['children'] == 0, 'no result event: no observed model, no children')

partial = summarize(json.dumps({'type': 'result', 'result': 'ok',
                                'modelUsage': {'m1': {'outputTokens': 5}}}))
t = partial['tokens']['m1']
check(t['output'] == 5 and t['uncached_input'] is None and t['cached_input'] is None and t['thinking'] is None,
      'missing token fields stay None, present ones are kept')
check(partial['cost_usd'] is None, 'a result without cost has cost None, not 0')

spawn = {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Agent',
         'input': {'subagent_type': 'x:leaf', 'model': 'sonnet', 'effort': 'medium'}}]}}
full = summarize('\n'.join(json.dumps(e) for e in [spawn, {
    'type': 'result', 'result': 'ok', 'total_cost_usd': 0.0, 'duration_ms': 1500,
    'modelUsage': {'claude-sonnet': {'inputTokens': 1, 'cacheCreationInputTokens': 2, 'cacheReadInputTokens': 3,
                                     'outputTokens': 4, 'thinkingTokens': 0}}}]))
check(full['cost_usd'] == 0.0 and full['reported_duration_s'] == 2, 'a reported zero stays zero')
check(full['requested_children'] == [{'agent': 'x:leaf', 'model': 'sonnet', 'effort': 'medium'}]
      and full['observed_models'] == ['claude-sonnet'], 'requested child values and observed models are kept apart')
check(full['tokens']['claude-sonnet'] == {'uncached_input': 3, 'cached_input': 3, 'output': 4, 'thinking': 0},
      'token fields are summed and mapped')
check(empty['by_role']['root'] == {'requests': None, 'peak_context': None, 'uncached_input': None, 'cached_input': None},
      'no request: requests, peak context and role tokens are None')


def req(mid, usage, parent=None):
    return json.dumps({'type': 'assistant', 'parent_tool_use_id': parent,
                       'message': {'id': mid, 'usage': usage, 'content': [{'type': 'text', 'text': 'x'}]}})


u = lambda i, c, r: {'input_tokens': i, 'cache_creation_input_tokens': c, 'cache_read_input_tokens': r, 'output_tokens': 1}
roles = summarize('\n'.join([req('m1', u(2, 100, 0)), req('m1', u(2, 100, 0)), req('m2', u(1, 50, 100)),
                              req('c1', u(3, 40, 0), parent='toolu_1')]))['by_role']
check(roles['root']['requests'] == 2 and roles['children']['requests'] == 1,
      'requests are counted once per message id and split by parent_tool_use_id')
check(roles['root']['peak_context'] == 151 and roles['children']['peak_context'] == 43,
      'peak context is the largest input + cache creation + cache read of one request')
check(roles['root']['uncached_input'] == 153 and roles['root']['cached_input'] == 100
      and roles['children']['uncached_input'] == 43, 'root and child input tokens are kept apart')
check('output' not in roles['root'], 'per-request output is not reported, because stream events undercount it')

gap = summarize('\n'.join([req('m1', u(2, 100, 0)), req('m2', {'input_tokens': 5})]))['by_role']['root']
check(gap['requests'] == 2 and gap['peak_context'] is None and gap['cached_input'] is None,
      'a request without full usage keeps the count and leaves peak and totals None')
none = summarize(req('m1', u(2, 100, 0)))['by_role']['children']
check(none['requests'] == 0 and none['uncached_input'] == 0 and none['peak_context'] is None,
      'no child request in a known transcript: zero requests, zero tokens, no peak')
# codex-usage.sh (Python) and codex-usage.ps1 on synthetic rollout files in the Codex 0.180.0 format.
import shutil, subprocess, tempfile, time  # noqa: E402

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'skills', 'orchestrate', 'scripts')
SID = '0000-root'
STAMP = time.strftime('%Y-%m-%dT%H:%M:%S.000Z', time.gmtime())


def rollout(home, name, meta, events, compact=True, tail=''):
    d = os.path.join(home, 'sessions', '2026', '12', '24'); os.makedirs(d, exist_ok=True)
    lines = [{'timestamp': STAMP, 'type': 'session_meta', 'payload': {'session_id': meta.pop('sid', SID), 'timestamp': STAMP, **meta}}] + events
    dump = (lambda x: json.dumps(x, separators=(',', ':'))) if compact else (lambda x: json.dumps(dict(reversed(list(x.items())))))
    path = os.path.join(d, f'rollout-2026-12-24T00-00-00-{name}.jsonl')
    with open(path, 'w', newline='\n') as f:
        f.write('\n'.join(dump(x) for x in lines) + '\n' + tail)
    return path


def tc(total, last_in, carried=0):
    usage = lambda i: {'input_tokens': i, 'cached_input_tokens': i // 2, 'output_tokens': 5, 'reasoning_output_tokens': 2}
    t = {k: v + (carried if k == 'input_tokens' else 0) for k, v in usage(total).items()}
    t['total_tokens'] = t['input_tokens'] + 5
    return {'type': 'event_msg', 'payload': {'type': 'token_count', 'info': {'total_token_usage': t, 'last_token_usage': usage(last_in)}}}


ctx = lambda m, e: {'type': 'turn_context', 'payload': {'model': m, 'effort': e}}
home = os.path.join(tempfile.mkdtemp(prefix='codex usage '), 'home with spaces')
# Root: a repeated total, an empty event, an unknown type, a compaction, then a counter restart.
rollout(home, SID, {'id': SID, 'thread_source': 'user'}, [ctx('gpt-6.2-sol', 'medium'), tc(100, 100), tc(100, 100),
        {'type': 'event_msg', 'payload': {'type': 'token_count', 'info': None}}, {'type': 'something_new', 'payload': {}},
        tc(350, 250), {'type': 'compacted', 'payload': {'message': 'SECRET-SUMMARY'}}, tc(80, 80)])
# Child: written with spaces and reversed key order, and an unfinished last line.
rollout(home, 's1', {'id': 's1', 'parent_thread_id': SID, 'agent_path': '/root/s1'}, [ctx('gpt-6-luna', 'low'), tc(40, 40), tc(100, 60)],
        compact=False, tail='{"type":"event_msg","payload":{"type":"token_')
rollout(home, 'x1', {'id': 'x1', 'parent_thread_id': 's1', 'source': {'subagent': {'thread_spawn': {'agent_path': '/root/s1/x1', 'depth': 2}}}},
        [ctx('gpt-6-luna', 'low'), tc(30, 30)])
# A child forked with carried totals: only its own work counts.
rollout(home, 's3', {'id': 's3', 'parent_thread_id': SID, 'agent_path': '/root/s3', 'forked_from_id': SID},
        [ctx('gpt-6-luna', 'low'), tc(20, 20, carried=500)])
rollout(home, 'g1', {'id': 'g1', 'parent_thread_id': SID, 'source': {'guardian': {}}}, [tc(70, 70)])
rollout(home, 'zz', {'id': 'zz', 'sid': 'another-session'}, [tc(999, 999)])
old = rollout(home, 'old', {'id': 'old'}, [tc(5, 5)])
os.utime(old, (0, 0))  # same session id, changed long before the root started: not opened
expect = '\n'.join([
    'agent | model | effort | token events | peak input | input | cached | output | reasoning | notes',
    '/root | gpt-6.2-sol | medium | 3 | 250 | 430 | 215 | 10 | 4 | restarts 1; compactions 1',
    '/root/s1 | gpt-6-luna | low | 2 | 60 | 100 | 50 | 5 | 2 | skipped 1',
    '/root/s1/x1 | gpt-6-luna | low | 1 | 30 | 30 | 15 | 5 | 2 | -',
    '/root/s3 | gpt-6-luna | low | 1 | 20 | 20 | 10 | 5 | 2 | forked, may hold copied history',
    'other:guardian | unknown | unknown | 1 | 70 | 70 | 35 | 5 | 2 | -',
    'children | - | - | 4 | 60 | 150 | 75 | 15 | 6 | -',
    'nested: /root/s1/x1'])
runs = {'sh': ['sh', os.path.join(SCRIPTS, 'codex-usage.sh'), SID, '--home', home]}
if shutil.which('pwsh'):
    runs['pwsh'] = ['pwsh', '-NoProfile', '-File', os.path.join(SCRIPTS, 'codex-usage.ps1'), SID, '-CodexHome', home]
for shell, cmd in runs.items():
    out = subprocess.run(cmd, capture_output=True, text=True).stdout.replace('\r', '').strip()
    check(out == expect, f'[{shell}] codex-usage: spaces in paths, any JSON layout, a repeated or empty event, an unknown '
          'type, an unfinished last line, a restart, a compaction, a carried total, a reviewer, nesting, an old file')
    check('SECRET' not in out, f'[{shell}] codex-usage prints no record content')
    if out != expect:
        print(out)
quiet = rollout(home, 's2', {'id': 's2', 'parent_thread_id': SID, 'agent_path': '/root/s2'}, [])
for shell, cmd in runs.items():
    out = subprocess.run(cmd, capture_output=True, text=True).stdout.replace('\r', '').splitlines()
    check('/root/s2 | unknown | unknown | 0 | unknown | unknown | unknown | unknown | unknown | -' in out
          and out[-2].startswith('children | - | - | 4 | unknown'), f'[{shell}] a child without token events is unknown, and so are the child sums')
    bad = subprocess.run(cmd[:-3] + ['no-such-session'] + cmd[-2:], capture_output=True, text=True)
    check(bad.returncode == 1 and not bad.stdout.strip(), f'[{shell}] an unknown session exits 1 and prints no rows')
print(f'failures: {len(fails)}')
sys.exit(1 if fails else 0)
