"""注入每个新聊天的协作方法简报（纯文本，不写文件）。"""

MAX_BRIEFING_CHARS = 3000

BRIEFING = (
    '【Connection Agent 协作方法（本聊天可用）】\n'
    '用户明确要求"派 WorkBuddy 执行任务"时按下述流程执行；未要求时忽略本提示。\n'
    '1. 派发前：运行 workbench\\.local-worker\\workflow_settings.py --status 与 '
    'collaboration_status.py --project "<项目绝对路径>"，展示真实 user_signal.text；'
    '未经该聊天用户明确授权不派发、不产生费用。\n'
    '2. 任务目录：产物一律放本项目 .scratch\\chats\\<本聊天thread_id>\\artifacts\\ 内，'
    '记录用 cross_chat 脚本管理。\n'
    '3. 派发：由 WorkBuddy 桌面执行，模型固定 DeepSeek-V4.1-Flash（菜单缺失即停止），'
    '并发 1，项目访问权限，不建 worktree，不自动重派或整改；自动化提交失败时生成'
    '"请点击输入框、Ctrl+A、Ctrl+V 粘贴、点击发送"指引，由用户手动提交。\n'
    '4. 验收：Codex 亲自读产物、独立复跑测试；执行端 completed 不等于验收通过；'
    '积分消耗与底层请求次数未知就保留未知。\n'
    '5. 通知：用 scripts\\notify-probe.py 先做无推理诊断，回执 delivered 后再发完成通知；'
    '未知响应不重发、不伪造。\n'
    '护栏：不修改全局 AGENTS 与 WorkBuddy 安装，不读凭据，不写项目外路径；'
    '同一操作连续失败两次即停止并报告。\n'
)


def briefing():
    return BRIEFING[:MAX_BRIEFING_CHARS]
