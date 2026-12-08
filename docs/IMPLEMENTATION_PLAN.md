# Codex → WorkBuddy 项目实施方案（修订版 v2，2026-12-08）

## 目标与边界

Codex 作主脑决策，WorkBuddy 作执行端，产物回传后由 Codex 独立验收，原聊天自动通知。
工作台已迁入 `workbench/`，保留上游 MIT 许可证与 Git 历史，公开仓库为
`deng121200/connection-agent`。仅当前项目试行；不修改全局 AGENTS.md 及其符号链接、
其他 MCP/notify 配置。不修改 WorkBuddy 安装包、不提取凭据、不伪造 builtin 或完成记录。

## 当前基线

- 迁移、5.12.3 布局适配、离线回归全部通过；工作台 `127.0.0.1:8765` 绑定当前项目。
- Harness 准入诊断 `ready=false`（`official_harness_admission_required`）：正式程序通道
  需要官方扩展准入或 Open API 审核授权，尚未取得。
- 因此首次真实任务改用 WorkBuddy 桌面正常 UI 完成；原生通道与跨项目 hook 延后单独设计。

## 首次真实任务（UI 最小闭环）

1. 协作配置核对：工作台 venv Python 运行 `workflow_settings.py --status` 与
   `collaboration_status.py --project "<项目绝对路径>"`，展示真实 `user_signal.text`。
   UI 路径不经桥派发，不修改任何协作开关。
2. 验收目录：`.scratch/ui-acceptance/`（无 Git），仅允许生成 `normalize_text.py` 与
   `test_normalize_text.py`。
3. 桌面 UI 执行：WorkBuddy 新建普通聊天 → 选择分组 → 选择本地文件夹
   `.scratch/ui-acceptance` → 确认模型菜单选中 DeepSeek-V4.1-Flash → 提交任务 → 等待完成。
   观察记录写 `.scratch/ui-acceptance/observations.json`（任务 ID、模型显示、权限档位、
   完成状态）。不自动删除任务；同一操作连续失败两次即停止并报告。
4. 任务规范：仅用 Python 标准库实现 `normalize_text(text)`，连续空白压缩为单个空格并
   去掉首尾空白，空串或纯空白返回 `""`，其余字符（含中文与中文标点）原样保留；
   unittest 覆盖空文本、纯空白、连续空白、中文、混合场景。禁止发布、联网业务、
   读写项目目录外文件。

## 独立验收

Codex 亲自读取产物、用系统 Python 独立复跑 `python -m unittest`，核对唯一任务 ID、
UI 观察到的实际模型、工具执行证据与会话结束状态；积分消耗与底层请求次数未知则保留未知。
验收记录写 `.scratch/ui-acceptance-review.json`。执行端 completed 不等于验收通过。

## 通知验证

独立于验收：新 probe ID、固定诊断事件、无推理、不派发任务；先确认 listener 存活，
再给原聊天真实 idle 窗口；以回执 `send_attempts` 为原始证据。失败即停止真实派发并报告，
不重放旧 probe、不伪造收到事件。

## 测试与停点

- 离线回归：`pwsh -NoProfile -File .\scripts\check.ps1` 全量保持通过。
- 真实任务：unittest 全过且 Codex 独立复跑通过。
- 停点：模型菜单不含 DeepSeek-V4.1-Flash、无法新建任务或选择文件夹即停止；
  通知 probe 失败即停止真实派发。

## 提交与发布

任务书单独提交 `docs: 修订任务书，改用桌面UI最小闭环`；按功能提交，格式
`<type>: <中文说明>`。推送 origin `codex/harness-admission`；失败重试一次，仍失败用
已验证代理。不向 upstream 推送；main 验收通过前不合入。用户确认验收前不宣称通过，
不清理 `.scratch/`。
