"""派发准备：任务落盘与提交指引（含人工粘贴降级路径）。"""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cross_chat.chat_state import ROOT, write_record

REQUIRED_MODEL_LABEL = 'DeepSeek-V4.1-Flash'

GUIDE = (
    '【派发指引】\n'
    '1. 桌面自动化：WorkBuddy 未运行则用 WorkBuddy-app.exe 启动，新建普通聊天，'
    '选择分组→选择本地文件夹 {artifacts_dir}，确认模型菜单为 {model}（缺失即停止）。\n'
    '2. 写入任务文本后尝试自动提交；提交按钮不可用或键盘注入失败时不重试，'
    '改为给用户"请点击输入框、Ctrl+A、Ctrl+V 粘贴、点击发送"的指引，由用户手动提交。\n'
    '3. 提交后等待完成，记录任务 ID 与完成状态。\n'
)


def artifacts_dir_for(thread_id):
    return str(ROOT / '.scratch' / 'chats' / thread_id / 'artifacts')


def workbuddy_running(runner=subprocess.run):
    result = runner(
        ['tasklist', '/FI', 'IMAGENAME eq WorkBuddy-app.exe', '/FO', 'CSV', '/NH'],
        capture_output=True, text=True, timeout=15,
    )
    return 'WorkBuddy-app.exe' in result.stdout


def prepare(thread_id, task_text):
    if not isinstance(task_text, str) or not task_text.strip():
        raise ValueError('任务文本不能为空')
    path = write_record(thread_id, 'task.json', {
        'thread_id': thread_id,
        'task_id': str(uuid.uuid4()),
        'task_text': task_text,
        'required_model_label': REQUIRED_MODEL_LABEL,
        'artifacts_dir': artifacts_dir_for(thread_id),
    })
    return path


def guide(thread_id):
    return GUIDE.format(artifacts_dir=artifacts_dir_for(thread_id), model=REQUIRED_MODEL_LABEL)


def main(argv=None):
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--guide', action='store_true')
    parser.add_argument('--thread', required=True)
    parser.add_argument('--task-file')
    args = parser.parse_args(argv)
    if args.guide:
        print(guide(args.thread))
        return
    if args.prepare:
        text = Path(args.task_file).read_text(encoding='utf-8') if args.task_file else sys.stdin.read()
        path = prepare(args.thread, text)
        print(json.dumps({'task_path': str(path), 'guide': guide(args.thread)}, ensure_ascii=False))
        return
    parser.error('需要 --prepare 或 --guide')


if __name__ == '__main__':
    main()
