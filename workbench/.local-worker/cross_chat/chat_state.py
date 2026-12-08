"""每聊天状态目录与记录读写，全部落在 .scratch/chats/<thread_id>/ 内。"""
from pathlib import Path
import json
import os
import uuid

ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_ROOT = ROOT / '.scratch' / 'chats'


def state_root():
    return Path(os.environ.get('CONNECTION_AGENT_STATE_ROOT', str(_DEFAULT_ROOT)))


def validate_thread_id(thread_id):
    if not isinstance(thread_id, str) or not thread_id:
        raise ValueError('thread_id 必须是非空字符串')
    uuid.UUID(thread_id)
    return thread_id


def chat_dir(thread_id):
    validate_thread_id(thread_id)
    root = state_root()
    if root.is_symlink():
        raise ValueError('状态根目录不允许是符号链接')
    target = root / thread_id
    target.mkdir(parents=True, exist_ok=True)
    if target.is_symlink():
        raise ValueError('聊天状态目录不允许是符号链接')
    return target


def _atomic_write(path, data):
    if path.is_symlink():
        raise ValueError('记录路径不允许是符号链接')
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def write_record(thread_id, name, data):
    path = chat_dir(thread_id) / name
    _atomic_write(path, data)
    return path


def read_record(thread_id, name):
    path = chat_dir(thread_id) / name
    if not path.exists():
        return None
    if path.is_symlink():
        raise ValueError('记录路径不允许是符号链接')
    return json.loads(path.read_text(encoding='utf-8'))
