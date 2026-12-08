# Connection Agent

> **2026-12-08：项目已停用，保留源码与历史验证。** 用户终止本机 Agent 间通信试验；
> 不再安装钩子、派发任务或继续跨目录通知验证。以下安装与启动命令仅作历史参考，
> 不应在本机执行。停用范围、历史成果与未完成项见 [关闭记录](docs/PROJECT_CLOSED.md)。

在 Windows 上连接 **Codex 主脑 → WorkBuddy 原生执行端**，提供任务派发、文件交付、独立验收和原聊天完成通知。

基于 [Gambler134201/multi-agent-collaboration](https://github.com/Gambler134201/multi-agent-collaboration)，
保留上游提交历史及 [MIT 许可证](workbench/LICENSE)。源码基线为 `54b74703e86564e388b900e0d5c0f8dab3f27264`。

## 当前验收状态

历史第一阶段通过用户手动提交到 WorkBuddy 桌面完成了一次文件任务与独立复跑；
这不代表原生程序通道已接通。新版默认 Agent Harness 仍未提供现适配器所需的
sidecar 任务通道，详见 [兼容停点与后续边界](docs/WORKBUDDY_5123.md)。
第二阶段代码保留于 `feat/cross-chat-workflow`，离线回归已验证；用户级钩子未安装，
跨目录通知未跑通、真实跨聊天闭环未验收，现已终止继续尝试。

新版 Harness 的接入方案见 [正式接入设计](docs/HARNESS_BRIDGE_DESIGN.md)。生产宿主的
扩展签名、独立会话权限及工具保护尚未通过准入，不能通过添加版本号或普通聊天预热解决。
以下命令只读核对指定安装内的公开产品文件，不创建会话、不读取登录凭据；当前会以
非零退出码报告未通过准入，这不是离线测试失败：

```powershell
.\workbench\.local-worker\venv\Scripts\python.exe -B .\workbench\.local-worker\workbuddy_harness_admission.py
```

`runtime_capabilities` 中的 `unverified` 需要正式宿主实测证据，公开方法名和界面模型名称
不能替代。当前不安装自建扩展、不启用跨项目 hook；先完成真实项目闭环后再扩展。

## 目录

- `workbench/`：上游工作台、适配器、界面及离线测试。
- `scripts/`：本项目检查、启动和项目级规则绑定入口。
- `tests/`：本项目通知诊断测试。
- `docs/`：实施设计与本项目使用说明。
- `.scratch/`：本机备份、测试日志和验收材料，不提交。

## 前提与安装

需要 Windows、Python 3.11+、PowerShell 7、Node 和 pnpm 10.26+。
WorkBuddy 使用当前用户自行登录的桌面账户；项目不分发外部应用，不保存认证资料。
先读 [安装指南](workbench/docs/AGENT_INSTALL.md)，核实实际安装目录再配置。

在项目根目录执行：

```powershell
pwsh -NoProfile -File .\workbench\setup.ps1 -Check
pwsh -NoProfile -File .\workbench\setup.ps1
pwsh -NoProfile -File .\scripts\check.ps1
pwsh -NoProfile -File .\scripts\start.ps1
```

`check.ps1` 默认运行安装、WorkBuddy 和通知离线回归，不调用真实模型。
可用 `-Suite install`、`-Suite workbuddy`、`-Suite notification` 选择子集。
`start.ps1` 启动回环工作台并绑定当前项目；`-NoBrowser` 仅启动服务并输出项目页面地址。
无需编译；Python 和前端资源由工作台直接加载。

## 项目级协作

```powershell
.\workbench\.local-worker\venv\Scripts\python.exe -B .\scripts\bind-project-rules.py
```

规则副本只写入本项目 `.codex/model-desk-workflow-guides/`，不修改全局规则。
按 `AGENTS.md` 使用实际项目路径做只读预检；配置或规则切换后用新聊天核实加载。
MCP 注册是另一个操作，不因绑定项目规则自动修改。

## 验收边界

离线测试通过不代表登录、积分、真实模型和桌面通知已通过。实际使用前分别验证。
WorkBuddy 原生积分与底层请求次数无法可靠计量；开启金额或请求硬上限会拒绝调用。
不能为修复连接而暗中关闭上限或切换模型。运行记录、自测结果和主脑独立验收分别保留。
当前兼容工作的具体状态见 [实施方案](docs/IMPLEMENTATION_PLAN.md)。

明确请求原聊天通知诊断时，可运行 `scripts/notify-probe.py --start`。它只发送一次
固定诊断事件，等待当前聊天空闲，最多等待三分钟；不派发模型、不创建虚假任务。
只有回执确认及原聊天实际收到事件，才能视为当前桌面的唤醒路径已通过。
