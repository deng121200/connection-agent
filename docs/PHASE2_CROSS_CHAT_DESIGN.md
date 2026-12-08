# 第二阶段设计：任意新聊天复用协作方法（跨聊天工作流）

## 目标

在任何新 Codex 聊天（任意目录）中，用户提出任务时，该聊天可以用同一套方法：
Codex 决策 → WorkBuddy 执行 → Codex 独立验收 → 该聊天自动通知。
不修改全局 AGENTS.md 及其符号链接，不改 WorkBuddy 安装，不读凭据；
费用与范围控制与第一阶段一致（固定 deepseek-v4.1-flash、并发 1、项目权限、无 worktree、
不自动重派或整改、设置快照与恢复）。

## 现状基线（已核实）

- Codex 官方支持用户级钩子 `%USERPROFILE%\.codex\hooks.json`（本机尚不存在），
  事件含 SessionStart（matcher `startup|resume`）与 UserPromptSubmit；command 钩子的
  stdout 作为 additionalContext 注入上下文；非托管钩子需用户经 `/hooks` 审查并信任一次
  （一次性人工步骤）；Windows 可用 commandWindows 覆盖命令。
- 桥接程序通道仍无执行模型（Harness 准入 `ready=false`），故派发走 WorkBuddy 桌面 UI；
  UI 自动化键盘注入失败，第一阶段由用户手动粘贴发送完成提交（已验证可行）。
- 通知机制已验证：listener 按调用线程投递，能无需用户新消息唤醒当前聊天。
- 全量离线回归当前全绿（19 安装 / 4 指南 / 167 WorkBuddy / 40 completion / 7 probe）。

## 方案

1. 新增用户级 `%USERPROFILE%\.codex\hooks.json`（不是全局 AGENTS）：
   - SessionStart（`startup|resume`）：运行
     `<本项目>\workbench\.local-worker\cross_chat\session_start.py`，stdout 输出协作方法
     简报（触发条件、固定模型、并发、权限、产物目录、验收与通知流程），上限 3000 字符，
     作为 additionalContext 注入每个新聊天。
   - UserPromptSubmit：运行 `cross_chat\prompt_submit.py`，只读判断提示词是否请求
     "派 WorkBuddy 任务"；是则在输出中附加任务模板与护栏提醒。
     **钩子不派发任务、不产生费用**，派发由聊天内代理按模板执行。
2. 新增 `workbench\.local-worker\cross_chat\`（新代码，配套 unittest）：
   - `chat_state.py`：每聊天状态目录 `<本项目>\.scratch\chats\<thread_id>\`，
     含 `task.json`、`artifacts\`、`accept.json`、`notify.json`。
   - `dispatch_ui.py`：生成派发操作指引（启动 WorkBuddy、绑定本地文件夹、核对模型菜单
     为 DeepSeek-V4.1-Flash（缺失即停止）、写入任务文本），UI 驱动由聊天内 computer-use
     按指引执行；提交优先级：
     ① 实现期若验证出可用输入注入（cua_repl 粘贴等）则自动发送；
     ② 否则生成"请粘贴并发送"指引，由用户手动提交（第一阶段已验证可行）。
   - `accept.py`：读取产物、独立复跑测试、核对原生记录与会话收尾，写 `accept.json`。
   - `notify_chat.py`：复用 completion_wait/desktop_notify，先无推理诊断，
     使用两步命令：`--start --thread <id>` 写 `notify.json` 并启动诊断，结束当前回合；
     被唤醒后运行 `--notify --thread <id> --probe-id <id> --task-ids <task_id>`。
     回执 delivered、单次投递、身份一致且对应 task.json/accept.json 匹配后才发完成通知。
     `accepted` 保留为测试退出码通过；通知另需 `notification_ready=true`：产物目录匹配、
     非零测试、单一固定模型/会话、原生请求与工具记录、正常终态。人工读产物仍不可省略。
     按 task_id 保存通知快照与独占 claim，防止重复启动和投递；未知响应不重发。UI 任务没有 completion_wait
     订阅记录，因此仅复用 desktop_notify 传输和固定事件前缀，不伪造订阅回执。
     此诊断目前绑定 Connection Agent 项目；其他目录聊天会拒绝，跨目录端到端尚未验证。
3. 护栏：显式用户请求才派发；一次一个任务；固定模型；不建 worktree；
   产物只落在 `.scratch\chats\<thread_id>\`；不读凭据、不写项目外。
4. 验证与验收：
   - 新增 `cross_chat` 测试并入 `check.ps1`（新 suite），全量回归保持通过。
   - 用户运行 `/hooks` 信任钩子（一次性人工步骤）。
   - 端到端验收：在一个全新目录开新聊天，用本方法完成一个标准库小任务，
     产物、独立验收与自动通知证据入 `.scratch`；独立审查后合入 main。

## 假设与默认

- "这一套方法"＝第一阶段 UI 最小闭环的完整流程（含人工粘贴提交的降级路径）。
- 钩子只注入规则与模板，不自动消费任何费用；每次真实派发仍需该聊天内用户明确指示。
- 若实现期发现可自动化的提交路径（cua_repl 粘贴、share-target 预填等），优先接入并更新本设计。

## 风险与停点

- 钩子信任是人工步骤；钩子内容变更后需重新信任。
- UI 提交自动化不可用时按降级路径走人工粘贴，不宣称全自动。
- 同一操作连续失败两次即停止并报告。
