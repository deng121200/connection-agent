# 第二阶段端到端试用跑单（钩子安装并信任后执行）

前置：`install_hooks.py` 已写入 `%USERPROFILE%\.codex\hooks.json`，用户已在 Codex
运行 `/hooks` 审查并信任两个钩子；WorkBuddy 已登录且模型菜单含 DeepSeek-V4.1-Flash。

## 步骤

1. 新建一个与本项目无关的目录（例如 `C:\Users\RenDesktop01\Ren\AITools\GPTworks\phase2-trial`），
   在其中新开一个 Codex 聊天。
2. 在新聊天确认简报注入：会话开始应看到"Connection Agent 协作方法"内容
   （SessionStart 钩子输出）。
3. 在新聊天发出请求："派 WorkBuddy 在本目录完成一个 Python 标准库任务……"
   （内容与第一阶段同规格：文本规范化函数 + unittest，覆盖空文本、连续空白、中文；
   禁止发布、联网业务操作、目录外读写）。应看到 UserPromptSubmit 模板提醒。
4. 按简报流程执行：协作配置核对 → 任务落盘（`cross_chat/dispatch_ui.py --prepare`）→
   WorkBuddy 绑定本地文件夹、核对模型、提交（自动化失败则人工粘贴发送）→ 等待完成。
5. 验收：`cross_chat/accept.py --thread <新聊天thread_id> --dir <artifacts> --native <jsonl>`，
   记录 rerun 退出码与原生记录。
6. 通知：`cross_chat/notify_chat.py --start --thread <新聊天thread_id>` 启动诊断；
   确认 `status=waiting_probe` 后结束回合，等待唤醒。核对回执 `status=delivered`、
   `send_attempts=1`、`model_called=false`、`task_dispatched=false` 与聊天身份。
   再运行 `cross_chat/notify_chat.py --notify --thread <新聊天thread_id> --probe-id <probe_id>
   --task-ids <task.json中的task_id>`，核对 `notify.json`；未知结果不重发。
   当前诊断绑定 Connection Agent 项目，其他目录会在原生 preflight 阶段拒绝；
   在支持受信调用项目之前，本跑单的跨目录通知步骤为已知阻塞，不宣称通过。

## 验收判定

- 新聊天无需项目内 AGENTS 即拿到协作简报（钩子注入）。
- 一次真实任务完成，产物在指定目录，Codex 独立复跑通过。
- 通知回执 delivered 且未调模型。
- 全程无全局 AGENTS 修改、无凭据读取、无项目外写入。

## 停点

- 模型菜单缺 DeepSeek-V4.1-Flash：停止，不换模型。
- 钩子未信任或注入缺失：停止，先在 `/hooks` 处理。
- 同一操作连续失败两次：停止并报告。
