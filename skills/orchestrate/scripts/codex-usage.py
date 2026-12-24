"""Print measured token use per agent of one Codex session, from its rollout files.

    python3 codex-usage.py SESSION_ID [--home CODEX_HOME]

codex-usage.sh runs this file. codex-usage.ps1 follows the same rules and prints the same output.

Rules:
- The root rollout is the file named rollout-*-<SESSION_ID>.jsonl. Only files changed after the root
  started are opened, and only their first line, to find the files of the same session.
- A line is parsed as JSON when it holds a marker of a record that is read (turn_context,
  token_count, compacted), and the last line always. A read line that does not parse, such as an
  unfinished last line, is skipped and counted. Other record types are ignored.
- A token event is a token_count record whose total differs from the one before. A repeated total is
  not counted again. A lower total starts a new counter segment ("restarts" in notes). Totals are the
  sum over segments of the last total minus the segment's carried start.
- "token events" is what the rollout shows, not a confirmed request count. In Codex 0.180.0 each
  finished request wrote one event, but a killed process lost its last events.
- A rollout of the session that is neither the root nor a child is "other:<source>", for example a
  reviewer. It is not added to the root or the children.
- The output holds agent paths, model ids, efforts and counts only, never prompt or tool content.
"""
import json, os, re, sys
from datetime import datetime, timezone

COLS = ('input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_output_tokens')
U = 'unknown'
MARKERS = ('turn_context', 'token_count', 'compacted')


def label(value, default):
    value = str(value) if value else default
    return re.sub(r'[^\w/.:-]', '_', value)[:80]


def first_line(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return json.loads(f.readline())
    except (OSError, ValueError):
        return None


def meta_of(record):
    if isinstance(record, dict) and record.get('type') == 'session_meta' and isinstance(record.get('payload'), dict):
        return record['payload']
    return None


def agent_of(meta, sid):
    src = meta.get('source')
    spawn = src.get('subagent', {}).get('thread_spawn', {}) if isinstance(src, dict) and isinstance(src.get('subagent'), dict) else {}
    path = meta.get('agent_path') or (spawn.get('agent_path') if isinstance(spawn, dict) else None)
    if path:
        return label(path, '/root/unknown')
    if meta.get('id') == sid and not meta.get('parent_thread_id'):
        return '/root'
    kind = meta.get('thread_source') or (next(iter(src), None) if isinstance(src, dict) else src)
    return 'other:' + label(kind, 'unknown')


def num(d, k):
    v = d.get(k) if isinstance(d, dict) else None
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def parse(path):
    row = {'models': [], 'efforts': [], 'events': 0, 'peak': 0, 'peak_known': True, 'segments': [],
           'restarts': 0, 'compactions': 0, 'skipped': 0, 'forked': False}
    prev, last_line, last_read = None, None, True
    with open(path, encoding='utf-8', errors='replace') as f:
        for n, line in enumerate(f):
            if not line.strip():
                continue
            last_line, last_read = line, n == 0 or any(m in line for m in MARKERS)
            if not last_read:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                row['skipped'] += 1
                continue
            if not isinstance(rec, dict):
                continue
            kind, p = rec.get('type'), rec.get('payload') if isinstance(rec.get('payload'), dict) else {}
            if n == 0 and kind == 'session_meta':
                row['forked'] = bool(p.get('forked_from_id'))
            elif kind == 'turn_context':
                for key, out in (('model', 'models'), ('effort', 'efforts')):
                    if isinstance(p.get(key), str) and p[key] not in row[out]:
                        row[out].append(label(p[key], U))
            elif kind == 'compacted':
                row['compactions'] += 1
            elif kind == 'event_msg' and p.get('type') == 'token_count':
                info = p.get('info') if isinstance(p.get('info'), dict) else {}
                total, last = info.get('total_token_usage'), info.get('last_token_usage')
                t = num(total, 'total_tokens')
                if t is None or t == prev:
                    continue
                if prev is None or t < prev:
                    if prev is not None:
                        row['restarts'] += 1
                    start = {k: (num(total, k) - num(last, k)) if num(total, k) is not None and num(last, k) is not None else None for k in COLS}
                    row['segments'].append({'start': start, 'end': None})
                row['segments'][-1]['end'] = {k: num(total, k) for k in COLS}
                prev = t
                row['events'] += 1
                li = num(last, 'input_tokens')
                if li is None:
                    row['peak_known'] = False
                else:
                    row['peak'] = max(row['peak'], li)
    if not last_read:
        try:
            json.loads(last_line)
        except ValueError:
            row['skipped'] += 1
    return row


def totals(segments):
    out = {}
    for k in COLS:
        parts = [s['end'][k] - s['start'][k] if s['end'][k] is not None and s['start'][k] is not None else None for s in segments]
        out[k] = sum(parts) if parts and None not in parts else (0 if not parts else None)
    return out


def main(argv):
    sid, home = None, os.environ.get('CODEX_HOME') or os.path.join(os.path.expanduser('~'), '.codex')
    i = 0
    while i < len(argv):
        if argv[i] == '--home' and i + 1 < len(argv):
            home, i = argv[i + 1], i + 2
        else:
            sid, i = argv[i], i + 1
    if not sid or not re.fullmatch(r'[\w-]+', sid):
        print('need SESSION_ID (letters, digits, - and _)', file=sys.stderr); return 2
    sessions = os.path.join(home, 'sessions')
    if not os.path.isdir(sessions):
        print(f'no sessions folder in {home}', file=sys.stderr); return 2
    files = []
    for d, _, fs in os.walk(sessions):
        files += [os.path.join(d, f) for f in fs if f.startswith('rollout-') and f.endswith('.jsonl')]
    roots = [f for f in files if os.path.basename(f).endswith(f'-{sid}.jsonl')]
    root_meta = meta_of(first_line(roots[0])) if roots else None
    if not root_meta:
        print(f'no rollout for session {sid} in {sessions}', file=sys.stderr); return 1
    try:
        started = datetime.strptime(root_meta.get('timestamp', '')[:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc).timestamp() - 60
    except ValueError:
        started = 0
    rows, seen = {}, set()
    for f in sorted(files, key=lambda x: x.replace('\\', '/')):
        real = os.path.realpath(f)
        if real in seen or (f not in roots and os.path.getmtime(f) < started):
            continue
        meta = meta_of(first_line(f))
        if not meta or (meta.get('session_id') != sid and meta.get('id') != sid):
            continue
        seen.add(real)
        name, r = agent_of(meta, sid), parse(f)
        acc = rows.setdefault(name, {'models': [], 'efforts': [], 'events': 0, 'peak': 0, 'peak_known': True,
                                     'segments': [], 'restarts': 0, 'compactions': 0, 'skipped': 0, 'forked': False, 'files': 0})
        acc['files'] += 1
        for k in ('models', 'efforts'):
            acc[k] += [v for v in r[k] if v not in acc[k]]
        for k in ('events', 'restarts', 'compactions', 'skipped'):
            acc[k] += r[k]
        acc['peak'] = max(acc['peak'], r['peak']); acc['peak_known'] &= r['peak_known']
        acc['segments'] += r['segments']; acc['forked'] |= r['forked']
    print('agent | model | effort | token events | peak input | input | cached | output | reasoning | notes')
    cells = {}
    for name in sorted(rows, key=lambda n: (n != '/root', n.startswith('other:'), n)):
        r = rows[name]
        t = totals(r['segments'])
        peak = (r['peak'] if r['peak_known'] else U) if r['events'] else U
        vals = [r['events'], peak] + [(U if r['events'] == 0 or t[k] is None else t[k]) for k in COLS]
        cells[name] = vals
        notes = [f'{k} {r[k]}' for k in ('files', 'restarts', 'compactions', 'skipped') if r[k] and (k != 'files' or r[k] > 1)]
        if r['forked']:
            notes.append('forked, may hold copied history')
        print(' | '.join([name, ','.join(r['models']) or U, ','.join(r['efforts']) or U] + [str(v) for v in vals] + ['; '.join(notes) or '-']))
    kids = [v for n, v in cells.items() if n.startswith('/root/')]
    out = []
    for i in range(6):
        col = [v[i] for v in kids]
        out.append(0 if not col else U if U in col else max(col) if i == 1 else sum(col))
    print(' | '.join(['children', '-', '-'] + [str(v) for v in out] + ['-']))
    nested = [n for n in cells if re.match(r'^/root/[^/]+/', n)]
    print('nested: ' + (', '.join(nested) if nested else 'none'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
