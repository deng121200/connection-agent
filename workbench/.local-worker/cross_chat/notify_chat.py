"""当前聊天两步通知：先启动诊断，回合结束并收到回执后显式 --notify；不重发。"""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import completion_wait
import desktop_notify as desktop
from cross_chat.chat_state import ROOT, chat_dir, read_record, write_record


def start_probe(root=ROOT, runner=subprocess.run):
    script = Path(root) / 'scripts' / 'notify-probe.py'
    result = runner(
        [sys.executable, '-B', str(script), '--start'],
        capture_output=True, text=True, encoding='utf-8', timeout=30, cwd=str(root),
    )
    if result.returncode != 0:
        raise RuntimeError('notify probe start failed: {}'.format(result.stderr))
    data = json.loads(result.stdout)
    if data.get('status') != 'listening':
        raise RuntimeError('notify probe not listening: {}'.format(result.stdout))
    return data


def read_probe_receipt(probe_id, root=ROOT):
    uuid.UUID(probe_id)
    path = Path(root) / '.scratch' / 'notify-probes' / (probe_id + '.json')
    if any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)):
        raise ValueError('诊断回执路径不允许链接')
    return json.loads(path.read_text(encoding='utf-8'))


def save_state(thread_id, state):
    write_record(thread_id, 'notify-{}.json'.format(state['task_id']), state)
    write_record(thread_id, 'notify.json', state)


def start(thread_id, probe_start=None):
    if thread_id != desktop.calling_thread():
        raise ValueError('只允许通知当前聊天')
    task = read_record(thread_id, 'task.json') or {}
    task_id = task.get('task_id', '')
    uuid.UUID(task_id)
    with (chat_dir(thread_id) / ('notify-start-' + task_id + '.claim')).open('x', encoding='utf-8') as claim:
        claim.write(thread_id)
    state = {'thread_id': thread_id, 'task_id': task_id, 'status': 'starting', 'send_attempts': 0}
    save_state(thread_id, state)
    try:
        probe = (probe_start or start_probe)()
        if probe.get('thread_id') != thread_id or probe.get('status') != 'listening':
            raise ValueError('诊断身份或监听状态不匹配')
        uuid.UUID(probe['probe_id'])
        state.update(status='waiting_probe', probe_id=probe['probe_id'])
    except Exception:
        state['status'] = 'probe_start_unknown'
        save_state(thread_id, state)
        raise
    save_state(thread_id, state)
    return state


def notify(thread_id, task_ids, probe_id, receipt_reader=None, sender=None):
    if thread_id != desktop.calling_thread():
        raise ValueError('只允许通知当前聊天')
    state = read_record(thread_id, 'notify.json')
    if (not state or state.get('thread_id') != thread_id or
            state.get('probe_id') != probe_id or state.get('status') != 'waiting_probe'):
        raise ValueError('没有匹配的待确认诊断，禁止重发')
    try:
        receipt = (receipt_reader or read_probe_receipt)(probe_id)
        if (receipt.get('probe_id') != probe_id or receipt.get('thread_id') != thread_id or
                not completion_wait.same_path(receipt.get('project'), ROOT)):
            state['status'] = 'blocked_identity'
        elif receipt.get('status') in {'starting', 'listening', 'delivery_attempted'}:
            return state  # End the turn rather than polling this chat for its own idle event.
        elif (receipt.get('status') != 'delivered' or receipt.get('send_attempts') != 1 or
                receipt.get('model_called') is not False or receipt.get('task_dispatched') is not False):
            state['status'] = 'blocked_receipt'
        else:
            task = read_record(thread_id, 'task.json') or {}
            accepted = read_record(thread_id, 'accept.json') or {}
            if (not task.get('task_id') or task_ids != [task['task_id']] or
                    state.get('task_id') != task['task_id'] or
                    accepted.get('thread_id') != thread_id or
                    accepted.get('task_id') != task['task_id'] or
                    accepted.get('notification_ready') is not True or
                    Path(accepted.get('artifact_dir', '')).resolve() != Path(task['artifacts_dir']).resolve()):
                raise ValueError('缺少匹配任务的独立验收记录')
            state.update(status='delivery_attempted', task_ids=task_ids, send_attempts=1)
            with (chat_dir(thread_id) / ('notify-send-' + task['task_id'] + '.claim')).open('x', encoding='utf-8') as claim:
                claim.write(probe_id)
            save_state(thread_id, state)
            reference = json.dumps({'thread_id': thread_id, 'task_ids': task_ids,
                                    'record': str(chat_dir(thread_id) / 'notify.json')}, ensure_ascii=False)
            message = ('[Model Desk completion event] ' + reference + '. '
                       'Cross-chat UI task review evidence is available in task.json and accept.json. '
                       'Read those actual files and report limitations. This is not a completion_wait '
                       'subscription; do not acknowledge with completion_wait.py or redispatch. '
                       'Do not send another notification. Final acceptance requires the user.')
            response = (sender or desktop.send_current)(thread_id, message, 'cross-chat-' + probe_id)
            state['status'] = 'delivered' if response.get('host_accepted') is True else 'host_rejected'
    except Exception:
        state['status'] = 'delivery_unknown' if state['send_attempts'] else 'blocked_error'
        save_state(thread_id, state)
        raise
    save_state(thread_id, state)
    return state


def main(argv=None):
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--start', action='store_true')
    action.add_argument('--notify', action='store_true')
    parser.add_argument('--thread', required=True)
    parser.add_argument('--probe-id')
    parser.add_argument('--task-ids', nargs='+')
    args = parser.parse_args(argv)
    if args.notify and (not args.probe_id or not args.task_ids):
        parser.error('--notify 需要 --probe-id 和 --task-ids')
    state = start(args.thread) if args.start else notify(args.thread, args.task_ids, args.probe_id)
    print(json.dumps(state, ensure_ascii=False))


if __name__ == '__main__':
    main()
