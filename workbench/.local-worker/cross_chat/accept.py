"""独立验收：复跑产物测试并核对 WorkBuddy 原生记录，写 accept.json。"""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cross_chat.chat_state import write_record


def rerun_tests(artifact_dir, runner=subprocess.run):
    path = Path(artifact_dir)
    if not path.is_dir():
        raise ValueError('产物目录不存在: {}'.format(path))
    result = runner(
        [sys.executable, '-B', '-m', 'unittest', 'discover', '-s', str(path), '-p', 'test_*.py', '-v'],
        capture_output=True, text=True, timeout=180, cwd=str(path),
    )
    output = (result.stdout or '') + (result.stderr or '')
    return {'exit_code': result.returncode, 'output_tail': '\n'.join(output.splitlines()[-8:])}


def inspect_native(jsonl_path):
    path = Path(jsonl_path)
    if not path.is_file():
        raise ValueError('原生记录不存在: {}'.format(path))
    models = []
    terminal = None
    session_ids = set()
    request_ids = set()
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        provider = event.get('providerData') or {}
        model = event.get('model') or provider.get('model')
        if model:
            models.append(model)
        if event.get('type') == 'acp-terminal-state':
            terminal = {'stopReason': provider.get('stopReason'), 'finishReason': provider.get('finishReason')}
        session_id = event.get('sessionId') or provider.get('session_id')
        if session_id:
            session_ids.add(session_id)
        request_id = provider.get('conversationRequestId') or event.get('requestId')
        if request_id:
            request_ids.add(request_id)
    return {
        'models_seen': sorted(set(models)),
        'session_ids': sorted(session_ids),
        'request_ids': sorted(request_ids),
        'terminal_state': terminal,
    }


def accept(thread_id, artifact_dir, native_jsonl=None):
    rerun = rerun_tests(artifact_dir)
    record = {
        'thread_id': thread_id,
        'artifact_dir': str(Path(artifact_dir).resolve()),
        'timestamp_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'rerun': rerun,
        'accepted': rerun['exit_code'] == 0,
        'native': None,
        'unknown': ['积分消耗', '底层请求次数'],
    }
    if native_jsonl:
        record['native'] = inspect_native(native_jsonl)
    return write_record(thread_id, 'accept.json', record)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--thread', required=True)
    parser.add_argument('--dir', required=True, help='产物目录')
    parser.add_argument('--native', help='WorkBuddy jsonl 记录（可选）')
    args = parser.parse_args()
    path = accept(args.thread, args.dir, args.native)
    print(json.dumps({'accept_path': str(path)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
