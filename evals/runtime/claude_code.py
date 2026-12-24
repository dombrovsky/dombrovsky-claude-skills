"""Runtime eval in Claude Code. Needs a working login. Costs well under 1 USD.

Checks the harness features that the skills rely on:
- a child spawned with an explicit model runs on that model (per-model usage)
- the plugin's leaf agent has no Agent tool
- per-request usage, which the run record reads for requests and peak context

Usage: python evals/runtime/claude_code.py
"""
import json, os, shutil, subprocess, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'simulated'))
from dry_run import plugin_dir  # noqa: E402

fails = []


def check(ok, name):
    print(('PASS ' if ok else 'FAIL ') + name)
    if not ok:
        fails.append(name)


def claude(prompt, plug, model='haiku'):
    work = tempfile.mkdtemp(prefix='cc-runtime-')
    r = subprocess.run([shutil.which('claude'), '-p', '--model', model, '--effort', 'low', '--max-budget-usd', '0.5',
                        '--setting-sources', 'project', '--strict-mcp-config', '--plugin-dir', plug,
                        '--allowedTools', 'Agent', '--output-format', 'stream-json', '--verbose'],
                       cwd=work, input=prompt, capture_output=True, text=True, encoding='utf-8')
    shutil.rmtree(work, ignore_errors=True)
    events = []
    for line in r.stdout.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            pass
    return events


def notices(events):
    return [e for e in events if e.get('type') == 'system' and e.get('subtype') == 'task_notification']


if __name__ == '__main__':
    plug = plugin_dir()
    ev = claude("Call the Agent tool once: subagent_type 'general-purpose', model 'sonnet', effort 'low', "
                "description 'S1 probe', prompt 'Reply with the word OK. Use no tools.' Then stop.", plug)
    usage = next((e.get('modelUsage', {}) for e in ev if e.get('type') == 'result'), {})
    check(any('sonnet' in k for k in usage), f'a child with model sonnet runs on Sonnet (models used: {sorted(usage)})')
    reqs = [e for e in ev if e.get('type') == 'assistant' and 'cache_read_input_tokens' in (e['message'].get('usage') or {})]
    check(any(e.get('parent_tool_use_id') for e in reqs) and any(not e.get('parent_tool_use_id') for e in reqs)
          and all(e['message'].get('id') for e in reqs),
          'stream-json gives usage and a message id per request, and marks child requests with parent_tool_use_id')

    ev = claude("Call the Agent tool once: subagent_type 'orchestrate:leaf', model 'haiku', effort 'low', "
                "description 'S1 leaf probe', prompt 'If a tool named Agent is in your tool list, reply HAS_AGENT. "
                "Otherwise reply NO_AGENT. Use no tools.' Then stop.", plug)
    started = [e for e in ev if e.get('type') == 'system' and e.get('subtype') == 'task_started']
    check(any(e.get('subagent_type') == 'orchestrate:leaf' for e in started), 'the plugin leaf agent type is available')
    text = ' '.join(n.get('summary', '') for n in notices(ev))
    check('NO_AGENT' in text and 'HAS_AGENT' not in text, f'the leaf agent reports no Agent tool (self-report: {text.strip()[:60]!r})')
    shutil.rmtree(plug, ignore_errors=True)
    print(f'failures: {len(fails)}')
    sys.exit(1 if fails else 0)
