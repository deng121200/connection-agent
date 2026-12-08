"""跨聊天通知：启动单次无推理唤醒诊断（复用 scripts/notify-probe.py）。"""
from pathlib import Path
import argparse
import json
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cross_chat.chat_state import ROOT


def start_probe(root=ROOT, runner=subprocess.run):
    script = Path(root) / 'scripts' / 'notify-probe.py'
    result = runner(
        [sys.executable, '-B', str(script), '--start'],
        capture_output=True, text=True, timeout=30, cwd=str(root),
    )
    if result.returncode != 0:
        raise RuntimeError('notify probe start failed: {}'.format(result.stderr))
    data = json.loads(result.stdout)
    if data.get('status') != 'listening':
        raise RuntimeError('notify probe not listening: {}'.format(result.stdout))
    return data


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', action='store_true')
    args = parser.parse_args()
    if not args.start:
        parser.error('需要 --start')
    print(json.dumps(start_probe(), ensure_ascii=False))


if __name__ == '__main__':
    main()
