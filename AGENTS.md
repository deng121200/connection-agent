# Repository Guidelines

## 项目结构

Connection Agent 连接 Codex 主脑与 WorkBuddy 执行端。`workbench/` 保留上游工作台源码、界面、安装指南及 `.local-worker/tests/`；`scripts/` 提供项目入口，`docs/` 保存设计。跨聊天协作脚本位于 `workbench/.local-worker/cross_chat/`（简报、派发准备、验收、通知）。`.scratch/`、`.bridge/`、`.model-desk/`、依赖及本机配置不提交。保留上游 MIT 许可证。

## 测试、启动与构建

在项目根目录执行（PowerShell 7）：

```powershell
pwsh -NoProfile -File .\scripts\check.ps1
pwsh -NoProfile -File .\scripts\check.ps1 -Suite workbuddy
pwsh -NoProfile -File .\scripts\check.ps1 -Suite cross_chat
pwsh -NoProfile -File .\scripts\start.ps1 -NoBrowser
.\workbench\.local-worker\venv\Scripts\python.exe -B .\scripts\bind-project-rules.py
```

检查入口运行安装、WorkBuddy、完成通知、跨聊天脚本离线回归，不调用真实模型。可用 `-Suite install`、`-Suite workbuddy`、`-Suite notification` 或 `-Suite cross_chat` 选择子集。测试临时材料放 `.scratch/test-temp/`。应用直接加载 Python 与前端资源，无独立编译步骤；启动入口核实服务并输出绑定当前项目的 URL。

## 代码与测试规范

UTF-8 无 BOM；Python/PowerShell 四空格缩进。沿用现有模块、JSON 键和协议；测试命名 `test_*.py`，采用 unittest，不改旧断言迁就实现。改代码后运行受影响回归。保留命令原始输出、退出码和未验证项；执行端 completed 不等于独立验收通过。最终通过需用户确认。AGENTS.md 必须用 VS Code 编辑，单独提交并报告新增行数、总行数及字节数。

## 提交与 PR

提交格式 `<type>: <中文说明>`，例如 `fix: 适配原生执行端版本布局`。按功能提交，先检查 status、diff 和暂存路径；无关改动先问用户。PR 写目的、影响范围、原始验证证据，界面变更附截图。保留 upstream 来源，origin 为本项目；不提交密钥、认证、运行记录或依赖，不强推。

## 项目级协作

仅本项目试行，不安装全局规则或改全局 AGENTS.md 符号链接。每轮实质工作前用工作台 venv Python 运行 `.local-worker/workflow_settings.py --status`；首次回复前再运行 `collaboration_status.py --project "<当前受信项目绝对路径>"`，展示真实 user_signal.text。设置关闭或不可读时不自动派发；显式任务授权仍适用。

按需读取本项目 `.codex/model-desk-workflow-guides/` 的对应文件：派发前 `dispatch.md`/`limits.md`，通知前 `waiting.md`，验收前 `review.md`，打开面板前 `opening.md`。缺文件时先运行上述绑定入口；解析路径必须指向当前 workbench，禁止复制 @ROOT@ 模板直接执行。

真实调用须明确授权模型与费用；首次仅一个 DeepSeek V4.1 Flash 任务、并发 1、项目访问权限，不建 worktree、不自动重派或整改。调用前保存设置，结束后恢复开关与预算选项。通知仅投递原聊天，先诊断再使用；未知响应不重发、不伪造完成记录。Codex 读实际产物并独立跑测试后才能登记验收。
