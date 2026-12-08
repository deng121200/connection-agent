"""UserPromptSubmit 钩子脚本：识别"派 WorkBuddy 任务"意图并附加模板提醒；从不派发。"""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

TEMPLATE = (
    '【Connection Agent 任务模板提醒】本次提示疑似请求 WorkBuddy 执行任务。'
    '派发前先做协作配置核对并保存快照；模型固定 DeepSeek-V4.1-Flash；'
    '产物只放 .scratch\\chats\\<thread_id>\\artifacts\\；'
    '完成后 Codex 独立复跑测试才可登记验收；禁止发布、联网业务操作与项目外写入。'
    '自动化提交失败时给用户"请点击输入框、Ctrl+A、Ctrl+V 粘贴、点击发送"指引，由用户手动提交。'
)


def is_work_request(prompt):
    if not isinstance(prompt, str):
        return False
    lowered = prompt.lower()
    if 'workbuddy' in lowered or '工作台' in prompt:
        return True
    if '派' in prompt and ('任务' in prompt or '执行' in prompt):
        return True
    return False


def run(input_text):
    if not input_text.strip():
        return ''
    try:
        payload = json.loads(input_text)
    except (ValueError, TypeError):
        return ''
    return TEMPLATE if is_work_request(payload.get('prompt', '')) else ''


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stdout.write(run(sys.stdin.read()))


if __name__ == '__main__':
    main()
