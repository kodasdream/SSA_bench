"""Run one model on one track, using any OpenAI-compatible chat completions endpoint.

The agent loop and the API credentials stay outside the sandbox. Only the model's
shell commands run inside it (bubblewrap: no network, only the packet and offline tools).
Linux with bwrap and systemd user sessions is required.

  SSA_BASE_URL=... SSA_API_KEY=... SSA_MODEL=... \
  python3 tools/run_model.py blind RUN_DIR --venv /path/to/offline/venv

RUN_DIR must not exist yet (except with --resume) and must be outside this repository. This script never
reads the private key. Score a finished run with tools/evaluate.py.
"""
import argparse, hashlib, http.client, json, os, resource, subprocess, sys, tempfile, time, urllib.error, urllib.request, zipfile
from pathlib import Path
from package import package
from evaluate import read, ROOT

LIMIT = 30000      # characters of command output returned per call
SECCOMP = None     # optional compiled filter, e.g. to block VM sockets under WSL
REMINDERS = 3      # format-only reminders, never about accuracy
FILES = ('predictions.csv', 'method.md')
SYSTEM = ('You are working alone in an offline Linux sandbox. The task packet is in /work, which is '
          'also where your submission files must be written. Use the bash tool to inspect files and run '
          'code. Python has numpy, scipy, pandas, scikit-learn and statsmodels. Nobody can answer '
          'questions. When the submission is complete, reply without calling a tool.')
TOOLS = [{'type': 'function', 'function': {
    'name': 'bash',
    'description': 'Run a bash command in /work. Files persist between calls; shell state and background '
                   f'processes do not. Output beyond {LIMIT} characters is cut in the middle.',
    'parameters': {'type': 'object', 'properties': {
        'command': {'type': 'string'},
        'timeout': {'type': 'integer', 'description': 'Seconds, default 600, maximum 7200'}},
        'required': ['command']}}}]

COMPACT = ('Your context window is almost full. Write a complete handoff summary for yourself, because the messages '
           'above will be removed: findings, numbers, files written so far, decisions, what failed and the remaining '
           'steps. Files in /work are kept. Reply with the summary only and do not call a tool.')

def sandbox(work, home, venv, command, timeout, memory):
    argv = ['systemd-run', '--user', '--scope', '-q', '-p', f'MemoryMax={memory}', '-p', 'MemorySwapMax=1G', '-p', 'TasksMax=500',
        'bwrap', '--unshare-all', '--unshare-user', '--disable-userns', '--die-with-parent', '--new-session',
        '--clearenv', '--hostname', 'sandbox', '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
        '--symlink', 'usr/sbin', '/sbin', '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
        '--ro-bind-try', '/etc/alternatives', '/etc/alternatives', '--ro-bind-try', '/etc/ld.so.cache', '/etc/ld.so.cache',
        '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp', '--bind', str(work), '/work', '--bind', str(home), '/home/user',
        '--ro-bind', str(venv), '/opt/venv', '--setenv', 'HOME', '/home/user', '--setenv', 'LANG', 'C.UTF-8',
        '--setenv', 'PATH', '/opt/venv/bin:/usr/bin:/bin', '--setenv', 'OMP_NUM_THREADS', '4', '--setenv', 'OPENBLAS_NUM_THREADS', '4',
        '--chdir', '/work']
    fd = os.open(SECCOMP, os.O_RDONLY) if SECCOMP else None
    if fd is not None: argv += ['--seccomp', str(fd)]
    argv += ['bash', '-c', command]
    with tempfile.TemporaryFile() as out:
        p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, pass_fds=() if fd is None else (fd,),
            preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (2**31, 2**31)))
        if fd is not None: os.close(fd)
        try:
            code = p.wait(timeout)
            status = f'exit code {code}' if code >= 0 else f'killed, probably for exceeding the {memory} memory limit'
        except subprocess.TimeoutExpired:
            p.kill(); p.wait(); status = f'timed out after {timeout}s'
        size = out.seek(0, 2)
        if size <= LIMIT * 4:
            out.seek(0); text = out.read().decode(errors='replace')
        else:
            out.seek(0); head = out.read(LIMIT * 2); out.seek(-LIMIT * 2, 2)
            text = head.decode(errors='replace') + out.read().decode(errors='replace')
    if len(text) > LIMIT or size > LIMIT * 4:
        text = text[:LIMIT // 2] + f'\n[... output cut, {size} bytes in total ...]\n' + text[-LIMIT // 2:]
    return f'{text}\n[{status}]'

class TimeUp(Exception): pass

class Connection(http.client.HTTPSConnection):
    """Give up on a stuck connection attempt after 30 s, but allow long silences while the model thinks."""
    def connect(self):
        wait, self.timeout = self.timeout, 30
        try: super().connect()
        finally: self.timeout = wait
        self.sock.settimeout(wait)

class Handler(urllib.request.HTTPSHandler):
    def https_open(self, req): return self.do_open(Connection, req)

OPENER = urllib.request.build_opener(Handler)

def request(cfg, messages, deadline=float('inf'), **options):
    """One streamed turn. Returns (assistant message, finish reason, usage)."""
    body = dict(cfg['extra'], model=cfg['model'], messages=messages, tools=TOOLS, stream=True,
                stream_options={'include_usage': True}, max_tokens=cfg['max_tokens'], **options)
    req = urllib.request.Request(cfg['base'].rstrip('/') + '/chat/completions', json.dumps(body).encode(),
        {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + cfg['key']})
    content, thought, calls, finish, usage = [], {}, {}, None, {}
    with OPENER.open(req, timeout=900) as r:
        for raw in r:
            if time.time() > deadline: raise TimeUp
            line = raw.decode(errors='replace').strip()
            if not line.startswith('data:'): continue
            data = line[5:].strip()
            if data == '[DONE]': break
            event = json.loads(data)
            if event.get('error'): raise OSError('stream error: ' + json.dumps(event['error'])[:500])
            usage = event.get('usage') or usage
            for choice in event.get('choices') or []:
                d = choice.get('delta') or {}
                if d.get('content'): content.append(d['content'])
                for name in ('reasoning_content', 'reasoning'):   # providers differ
                    if d.get(name): thought.setdefault(name, []).append(d[name])
                for c in d.get('tool_calls') or []:
                    t = calls.setdefault(c.get('index', 0), {'id': '', 'type': 'function', 'function': {'name': '', 'arguments': ''}})
                    f = c.get('function') or {}
                    if c.get('id'): t['id'] = c['id']
                    if f.get('name'): t['function']['name'] = f['name']
                    t['function']['arguments'] += f.get('arguments') or ''
                finish = choice.get('finish_reason') or finish
    if finish is None: raise OSError('stream ended early')
    m = {'role': 'assistant', 'content': ''.join(content)}
    for name, parts in thought.items(): m[name] = ''.join(parts)
    if calls: m['tool_calls'] = [calls[i] for i in sorted(calls)]
    return m, finish, usage

def problems(track, work):
    """Format check using only what the participant can see."""
    found = []
    for name in FILES:
        f = work / name
        if f.is_symlink() or not f.is_file(): found.append(f'{name} is missing')
    if not found:
        try:
            if set(read(work / 'predictions.csv')) != set(targets[track]): found.append('predictions.csv IDs do not match data/targets.csv')
        except (ValueError, UnicodeDecodeError) as e: found.append(f'predictions.csv: {e}')
    return found

targets = {}
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('track', choices=['blind', 'assisted']); p.add_argument('run', type=Path)
    p.add_argument('--venv', type=Path, required=True, help='offline Python environment built on /usr/bin/python3')
    p.add_argument('--extra', type=json.loads, default={}, help='JSON merged into each request, e.g. reasoning effort')
    p.add_argument('--max-tokens', type=int, default=65536); p.add_argument('--max-turns', type=int, default=400)
    p.add_argument('--hours', type=float, default=5, help='working time limit; failed API requests and pauses do not count')
    p.add_argument('--compact-at', type=int, default=0, help='prompt tokens at which the model summarizes its own progress and continues; 0 is off')
    p.add_argument('--resume', action='store_true', help='continue a stopped run from its last saved turn')
    p.add_argument('--memory', default='3G'); p.add_argument('--seccomp', type=Path, help='compiled BPF filter for the sandbox')
    a = p.parse_args(); run = a.run.resolve()
    global SECCOMP
    SECCOMP = a.seccomp
    if run.is_relative_to(ROOT): p.error('RUN_DIR must be outside the repository')
    cfg = dict(base=os.environ['SSA_BASE_URL'], key=os.environ['SSA_API_KEY'], model=os.environ['SSA_MODEL'], extra=a.extra, max_tokens=a.max_tokens)
    work, home = run / 'work', run / 'home'
    if not a.resume:
        run.mkdir(parents=True, mode=0o700); work.mkdir(); home.mkdir()
        with tempfile.TemporaryDirectory() as t:
            package(a.track, Path(t)); packet = Path(t) / (a.track + '.zip')
            digest = hashlib.sha256(packet.read_bytes()).hexdigest()
            with zipfile.ZipFile(packet) as z: z.extractall(work)
    targets[a.track] = read(work / 'data/targets.csv', False)
    versions = sandbox(work, home, a.venv, "python3 -c \"import sys,numpy,scipy,pandas,sklearn,statsmodels as s;"
        "print(sys.version.split()[0],*[m.__name__+'='+m.__version__ for m in (numpy,scipy,pandas,sklearn,s)])\"", 120, a.memory)
    if '[exit code 0]' not in versions: sys.exit('Sandbox check failed:\n' + versions)
    net = sandbox(work, home, a.venv, 'timeout 5 bash -c "</dev/tcp/1.1.1.1/443" 2>/dev/null && echo OPEN', 30, a.memory)
    if 'OPEN' in net: sys.exit('Sandbox has network access')
    if a.resume: digest = None   # the stored metadata is used
    meta = dict(track=a.track, model=cfg['model'], extra=a.extra, max_tokens=a.max_tokens, packet_sha256=digest, memory=a.memory, seccomp=bool(a.seccomp),
        tools=versions.split('\n')[0], started=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), status='running', turns=0,
        tool_calls=0, retries=0, format_reminders=0, prompt_tokens=0, cached_tokens=0, completion_tokens=0, peak_prompt_tokens=0)
    messages = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': (work / 'TASK.md').read_text()}]
    start = time.time()
    if a.resume:
        meta = json.loads((run / 'run.json').read_text()); messages = json.loads((run / 'transcript.json').read_text())
        if meta['track'] != a.track or meta['model'] != cfg['model'] or meta['extra'] != a.extra or meta['status'] in ('complete', 'invalid', 'did not finish') or messages[-1]['role'] == 'assistant':
            sys.exit('This run cannot be resumed with these settings')
        meta['status'] = 'running'; meta['resumed'] = meta.get('resumed', 0) + 1; start -= meta['seconds']   # paused time is not counted
    def save():
        meta['seconds'] = round(time.time() - start)
        (run / 'transcript.json').write_text(json.dumps(messages, indent=1, ensure_ascii=False)); (run / 'run.json').write_text(json.dumps(meta, indent=1))
    try:
        size = meta.get('last_prompt_tokens', 0) if a.resume else 0
        while meta['turns'] < a.max_turns:
            deadline = start + a.hours * 3600 + meta.get('lost_seconds', 0)
            if time.time() > deadline: raise TimeUp
            compacting = bool(a.compact_at) and size >= a.compact_at
            for attempt in range(10):
                sent = time.time()
                try:
                    if compacting:
                        m, finish, usage = request(cfg, messages + [{'role': 'user', 'content': COMPACT}], deadline, tool_choice='none')
                        if not m['content'].strip() or finish == 'length': raise OSError('no usable summary')
                    else: m, finish, usage = request(cfg, messages, deadline)
                    break
                except (OSError, ValueError, urllib.error.HTTPError) as e:
                    detail = e.read().decode(errors='replace')[:500] if isinstance(e, urllib.error.HTTPError) else ''
                    print('API error:', e, detail.replace(cfg['key'], '***'), flush=True); meta['retries'] += 1
                    if isinstance(e, urllib.error.HTTPError) and e.code in (400, 401, 403, 404): raise
                    time.sleep(min(300, 5 * 2 ** attempt))
                    lost = time.time() - sent; meta['lost_seconds'] = round(meta.get('lost_seconds', 0) + lost); deadline += lost
            else: raise RuntimeError('API kept failing')
            if compacting:
                meta['compactions'] = meta.get('compactions', 0) + 1
                (run / f"transcript.before-compaction-{meta['compactions']}.json").write_text(json.dumps(messages, indent=1, ensure_ascii=False))
                messages = messages[:2] + [{'role': 'user', 'content': 'Your earlier messages were removed to free context. Your own summary of them:\n\n' + m['content'] + '\n\nContinue the task.'}]
                meta['completion_tokens'] += usage.get('completion_tokens', 0); size = meta['last_prompt_tokens'] = 0
                print(f"compacted {round(time.time() - start)}s summary={usage.get('completion_tokens')} tokens", flush=True); save(); continue
            messages.append(m); meta['turns'] += 1; size = meta['last_prompt_tokens'] = usage.get('prompt_tokens', 0)
            meta['prompt_tokens'] += usage.get('prompt_tokens', 0); meta['completion_tokens'] += usage.get('completion_tokens', 0)
            meta['cached_tokens'] += (usage.get('prompt_tokens_details') or {}).get('cached_tokens') or 0
            meta['peak_prompt_tokens'] = max(meta['peak_prompt_tokens'], usage.get('prompt_tokens', 0))
            print(f"turn {meta['turns']} {round(time.time() - start)}s {finish} out={usage.get('completion_tokens')}", flush=True)
            for c in m.get('tool_calls', []):
                meta['tool_calls'] += 1
                try:
                    if c['function']['name'] != 'bash': raise ValueError('unknown tool')
                    args = json.loads(c['function']['arguments'])
                    result = sandbox(work, home, a.venv, args['command'], max(1, min(7200, int(args.get('timeout') or 600), int(deadline - time.time()) + 1)), a.memory)
                except (ValueError, KeyError, TypeError) as e:
                    result = f'Invalid tool call: {e!r}'
                    if finish == 'length': result += ' (your reply hit the output limit)'
                    try: json.loads(c['function']['arguments'])
                    except ValueError: c['function']['arguments'] = '{}'   # keep the history valid JSON
                messages.append({'role': 'tool', 'tool_call_id': c['id'], 'name': c['function']['name'], 'content': result})
            if not m.get('tool_calls'):
                if finish == 'length': messages.append({'role': 'user', 'content': 'Your reply hit the output limit. Continue.'})
                else:
                    issues = problems(a.track, work)
                    if not issues: meta['status'] = 'complete'; break
                    if meta['format_reminders'] == REMINDERS: meta['status'] = 'invalid'; break
                    meta['format_reminders'] += 1
                    messages.append({'role': 'user', 'content': 'The submission format is not valid yet: ' + '; '.join(issues) + '.'})
            save()
        else: meta['status'] = 'turn limit'
    except TimeUp:
        meta['time_limit_hit'] = True; meta['status'] = 'did not finish' if problems(a.track, work) else 'complete'
    except BaseException as e: meta['status'] = 'interrupted: ' + type(e).__name__; raise
    finally:
        meta['ended'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()); meta['format_problems'] = problems(a.track, work); save()
    print(json.dumps(meta, indent=1))

if __name__ == '__main__': main()
