"""One explicit, bounded current-chat wakeup diagnostic; never a model task."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'workbench/.local-worker'))
import completion_wait
import desktop_notify as desktop

PREFIX = '[Connection Agent wakeup diagnostic] '


def message(probe_id):
    uuid.UUID(probe_id)
    return (PREFIX + 'probe_id=' + probe_id + '。这是明确授权的无推理原聊天唤醒诊断，'
            '未派发模型任务，不表示任务完成。请核对 .scratch/notify-probes/' + probe_id +
            '.json 的原始回执，确认原聊天已被唤醒，然后继续原实施计划。')


def run_probe(context, probe_id, save, read=desktop.read_current, send=None,
              sleeper=time.sleep, monotonic=time.monotonic):
    """Wait for original chat idle, then claim and send exactly once."""
    uuid.UUID(probe_id)
    state = {'probe_id': probe_id, 'project': context['project'], 'thread_id': context['thread_id'],
             'status': 'listening', 'send_attempts': 0, 'model_called': False, 'task_dispatched': False}
    save(state)
    deadline = monotonic() + 180
    while monotonic() < deadline:
        try:
            current = read()
            if (current.get('thread_id') != context['thread_id'] or
                    not completion_wait.same_path(current.get('project'), context['project'])):
                state['status'] = 'route_refused'
                break
            turns = current.get('turns', [])
            if not turns or turns[0].get('status') not in {'completed', 'interrupted', 'failed'}:
                sleeper(2)
                continue
            state.update(status='delivery_attempted', send_attempts=1)
            save(state)
            response = send(context['thread_id'], probe_id)
            state['status'] = 'delivered' if response.get('host_accepted') else 'host_rejected'
            break
        except Exception:
            state['status'] = 'delivery_unknown'
            break
    else:
        state['status'] = 'expired'
    save(state)
    return state


def send_probe(identity, probe_id):
    # Keep native framing in the existing, identity-restricted desktop adapter.
    result = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()),
                             '--send', '--probe-id', probe_id], input=json.dumps({'thread_id': identity}),
                            text=True, encoding='utf-8', capture_output=True, timeout=30,
                            env=desktop.child_environment(), **desktop.hidden_options())
    if result.returncode:
        raise desktop.NotificationError('Diagnostic send outcome unknown; not resending')
    return json.loads(result.stdout)


def claim_send(folder, probe_id, identity):
    """Persistent one-shot wire claim, including direct child invocations."""
    uuid.UUID(probe_id)
    path = folder / (probe_id + '.json')
    data = json.loads(path.read_text(encoding='utf-8'))
    if (data.get('probe_id') != probe_id or data.get('thread_id') != identity or
            data.get('status') != 'delivery_attempted' or data.get('send_attempts') != 1 or
            not completion_wait.same_path(data.get('project'), ROOT)):
        raise ValueError('Diagnostic send has no matching pending record')
    with (folder / (probe_id + '.send.claim')).open('x', encoding='utf-8') as claim:
        claim.write(identity)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--start', action='store_true')
    group.add_argument('--run', action='store_true', help=argparse.SUPPRESS)
    group.add_argument('--send', action='store_true', help=argparse.SUPPRESS)
    group.add_argument('--status', action='store_true')
    parser.add_argument('--probe-id')
    args = parser.parse_args()
    folder = ROOT / '.scratch/notify-probes'
    if args.send:
        body = json.load(sys.stdin)
        identity = body['thread_id']
        if identity != desktop.calling_thread():
            raise ValueError('Diagnostic chat identity mismatch')
        claim_send(folder, args.probe_id, identity)
        response = desktop._exchange('send_message_to_thread',
            {'threadId': identity, 'prompt': message(args.probe_id)},
            identity, 'connection-agent-probe-' + args.probe_id)
        print(json.dumps(response))
        return
    probe_id = str(uuid.uuid4()) if args.start else args.probe_id
    uuid.UUID(probe_id)
    path = folder / (probe_id + '.json')
    if folder.is_symlink() or path.is_symlink():
        raise ValueError('Diagnostic record must be a local ordinary path')
    if args.status:
        print(path.read_text(encoding='utf-8'))
        return
    if args.start:
        context = completion_wait.preflight(str(ROOT))
        folder.mkdir(parents=True, exist_ok=True)
        with path.open('x', encoding='utf-8') as stream:
            json.dump({'probe_id': probe_id, 'context': context, 'status': 'starting'}, stream)
        process = subprocess.Popen([sys.executable, '-B', str(Path(__file__).resolve()),
                                     '--run', '--probe-id', probe_id], cwd=ROOT,
                                    env=desktop.child_environment(), stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    **desktop.hidden_options())
        for _ in range(50):
            data = json.loads(path.read_text(encoding='utf-8'))
            if data.get('status') != 'starting':
                print(json.dumps({**data, 'listener_pid': process.pid}, ensure_ascii=False))
                return
            time.sleep(0.1)
        raise RuntimeError('Diagnostic listener startup unconfirmed; do not retry')
    # An exclusive persistent listener claim prevents two --run processes from
    # both observing the initial state. Unknown outcomes are never resumed.
    with (folder / (probe_id + '.listener.claim')).open('x', encoding='utf-8') as claim:
        claim.write(str(desktop.calling_thread()))
    initial = json.loads(path.read_text(encoding='utf-8'))
    if initial.get('status') != 'starting':
        raise ValueError('Diagnostic already started; never resend')

    def save(state):
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        temporary.replace(path)

    run_probe(initial['context'], probe_id, save, send=send_probe)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
