"""生成并安装用户级 Codex hooks.json；默认 dry-run，只有显式 --apply 才写入用户目录。"""
from pathlib import Path
import argparse
import json
import os
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cross_chat.chat_state import ROOT

TARGET_FILENAME = 'hooks.json'


def hooks_json(python_exe):
    workbench = ROOT / 'workbench'
    py = str(Path(python_exe))
    session = str(workbench / '.local-worker' / 'cross_chat' / 'session_start.py')
    submit = str(workbench / '.local-worker' / 'cross_chat' / 'prompt_submit.py')
    return {
        'description': 'Connection Agent 跨聊天协作钩子（用户级；由本项目 cross_chat/install_hooks.py 生成）',
        'hooks': {
            'SessionStart': [{
                'matcher': 'startup|resume',
                'hooks': [{
                    'type': 'command',
                    'command': '"{}" -B "{}"'.format(py, session),
                    'commandWindows': '"{}" -B "{}"'.format(py, session),
                    'statusMessage': '加载 Connection Agent 协作简报',
                    'additionalContextLimit': 3000,
                    'timeout': 20,
                }],
            }],
            'UserPromptSubmit': [{
                'hooks': [{
                    'type': 'command',
                    'command': '"{}" -B "{}"'.format(py, submit),
                    'commandWindows': '"{}" -B "{}"'.format(py, submit),
                    'timeout': 10,
                }],
            }],
        },
    }


def _is_reparse(path):
    try:
        return bool(getattr(path.lstat(), 'st_reparse_tag', 0))
    except FileNotFoundError:
        return False


def install(target_dir, python_exe, apply=False):
    target = Path(target_dir)
    payload = json.dumps(hooks_json(python_exe), ensure_ascii=False, indent=2) + '\n'
    path = target / TARGET_FILENAME
    for component in (path, *path.absolute().parents):
        if component.is_symlink() or _is_reparse(component):
            raise ValueError('目标路径及其父目录不允许是符号链接或重解析点')
    if path.exists() and path.read_text(encoding='utf-8') == payload:
        return {'installed': False, 'reason': 'unchanged', 'path': str(path)}
    if not apply:
        return {'installed': False, 'reason': 'dry_run', 'path': str(path), 'preview': payload}
    target.mkdir(parents=True, exist_ok=True)
    backup = None
    if path.exists():
        backup = path.with_name(path.name + '.bak-' + time.strftime('%Y%m%d-%H%M%S'))
        path.replace(backup)
        backup = str(backup)
    path.write_text(payload, encoding='utf-8')
    return {'installed': True, 'path': str(path), 'backup': backup}


def default_target():
    return str(Path(os.environ.get('USERPROFILE', Path.home())) / '.codex')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', default=default_target(), help='目标 .codex 目录')
    parser.add_argument('--python', default=str(ROOT / 'workbench' / '.local-worker' / 'venv' / 'Scripts' / 'python.exe'))
    parser.add_argument('--apply', action='store_true', help='确认后真实写入（默认仅预览）')
    args = parser.parse_args()
    print(json.dumps(install(args.target, args.python, apply=args.apply), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
