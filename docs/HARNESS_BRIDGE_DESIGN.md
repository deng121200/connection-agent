# WorkBuddy 5.12.3 Harness 正式接入设计

## 目标与验收

Codex 在实际业务项目生成决策，将已授权的执行任务交给 WorkBuddy，读取回传产物并独立验收。先验证本项目的一次真实闭环，再扩展到新建项目；不以离线测试或执行器自报 completed 替代验收。

用户已授权全自动推进及 computer-use 操作。固定首次模型 `deepseek-v4.1-flash`、并发 1、项目权限、不建 worktree、不自动重派或整改。此前一次真实调用授权尚未消耗。全局 AGENTS.md 及其符号链接不修改。

## 已知事实与准入门槛

本机 5.12.3 默认由桌面进程内 Harness 执行会话，没有旧适配器所需的 profile-bound sidecar 通道。普通聊天预热不能解决此差异。生产宿主的 installed 扩展激活要求签名验证；公开会话方法名不能证明第三方调用权限。

1. 核实正式签名、分发、安装及服务加载渠道；不修改安装包、受信签名列表、内部开关或认证资料。
2. 通过实际宿主授权验证无提示词模型目录、创建专属空会话、绑定项目及模型、读取状态和原生工具事件、取消与精确关闭。
3. 确认正式扩展可常驻，桌面重启后旧配对失效并等待重新配对。
4. 任一门槛失败即停止该路线并保留证据。其他正式入口或 UI 路线必须达到相同任务归属、项目权限、模型确认、工具证据与收尾要求，不能暗中降级。

## 桥接与数据流

工作台队列 → WorkBuddy 适配器 → 正式桥接扩展 → 宿主 Harness。仅提供 hello、models、create、submit、status、cancel、close，不开放任意宿主 RPC。具体宿主载荷在准入通过后依据实际契约冻结，未确认的接口不实施。

本地通信采用 Windows 命名管道，限制当前 Windows 用户并核对进程身份。桥接专用配对凭据绑定项目、profile、宿主进程及协议版本，不含登录数据。账户切换、宿主重启使旧配对失效。

每个任务固定唯一任务 ID、规范化项目、模型和自有会话。submit 最多一次；未知响应只查询原任务，绝不换 ID 重发。重启只恢复查询，不补发。仅关闭自有会话；不能证实释放时记录 cleanup_unknown 并阻止新任务，不结束整个桌面。协作关闭或撤销配对后禁止新提交，允许查询和取消已存在任务。

复用原有任务记录、独立 review 和原聊天通知；保留旧版 sidecar 兼容。新版 ready 必须来自实时能力检查，不能由安装识别或 mock 推断。

## 测试与真实闭环

- 新增独立 Harness 用例，覆盖签名/权限不足、错误产品或版本、配对失效、模型缺失、会话串用、重复提交、断线与关闭未知；不改旧断言。
- 运行 `pwsh -NoProfile -File .\scripts\check.ps1`。扩展工具链经确认后才加入依赖、测试与构建入口。
- 从新位置启动服务，核实进程、HTTP 与实际项目绑定。
- 对实际派发聊天先运行无推理唤醒诊断；不得沿用旧聊天的诊断 ID 当作当前证据。
- 门槛通过后，在 `.scratch/` 无 Git 验收目录派发两文件 Python 标准库任务：文本规范化函数和 unittest，覆盖空文本、连续空白、中文。禁止发布、联网业务和项目外文件修改。
- Codex 阅读实际文件，独立复跑测试，核对实际模型、工具执行、唯一任务、资源收尾与真实完成通知。积分和底层请求次数未知时保留未知。结束恢复调用设置。
- 新上下文审查目标、diff 与原始证据，逐项处理发现；按功能测试、提交和推送。全局新项目接入在真实项目闭环通过后实施，不改全局 AGENTS.md。

## 交付边界

原始输出、配置前后对照、诊断及验收记录保存在忽略的 `.scratch/`；正式文档与源码入库。用户最终确认前仅报告实际已证实层级，不宣称整体验收通过，也不清理草稿。正式渠道、权限或收尾证据不可得时记录具体阻塞原因，不能伪造已接通。

## 2026-12-08 准入调查

只读安装核查确认 `main/daemon-bootstrap.js` 的 installed 扩展激活使用 `verifyBeforeActivate` 与 `EXTENSION_SIGNATURE_REQUIRED`，服务加载要求已验证签名。内建签名信任不是开发者可自行授予的权限。会话通道名称存在，但第三方的实际 grants、载荷与精确关闭契约尚未验证。

[WorkBuddy 开放平台概述](https://open.workbuddy.cn/docs/what-is-open-platform) 列出技能、专家、专家团、连接器和外部应用，未提供本桥接所需的桌面服务扩展签名或独立 Harness 会话准入流程。[入驻指南](https://open.workbuddy.cn/docs/onboarding) 要求本人实名及平台审核；该流程也不证明获得桌面会话控制权限，不自动代为注册或提交审核。

[插件说明](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Plug-In) 的 Skills/MCP/Hook/Agent 组件与受签名约束的桌面 Extension 不同。[助理接入指南](https://www.workbuddy.cn/docs/workbuddy/Assistant-Guide) 的 IM 集成需要另行绑定，不是已验证的本地任意项目执行入口。包内 package.json 声明的 `bin/wb` 文件本机并不存在，不能据此提供可运行命令。

### 官方 Open API 替代路线

[Open API](https://open.workbuddy.cn/docs/openapi) 明确公开本地助理的 `GET /openapi/v2/localassistant`、`POST /openapi/v2/localassistant/message` 与同路径 GET 消息历史。所需 scope 为 `user.localassistant.invokable` 和 `user.localassistant.readable`，发送体仅公开 `content` 和 `msg_type`，回执为 `message_id`。这是实际存在的官方入口，不能表述为“WorkBuddy 没有公开 API”。

[第三方应用指南](https://open.workbuddy.cn/docs/third-party-app) 要求注册应用、配置 scope 与回调、提交审核，审核启用后使用 client_id/client_secret 并由用户完成 OAuth 授权。client_secret 不得暴露于前端或客户端代码；当前项目没有配置此路线，不从桌面登录数据提取凭据，也不自动注册开发者、申请权限或提交个人资料。

该接口尚未提供可核实的 per-task 工作目录、固定模型读回、自有独立会话创建/关闭和工具参数保护契约；助理文档还说明其使用专属工作区及持续会话。故不将其暗中替换为严格隔离执行器，也不发送“测试消息”消耗第一次授权。继续此路线需要正式应用准入及官方对上述能力的明确契约；否则仍达不到本设计验收条件。

官方分享入口另需平台登记的应用及签名，只预填任务输入区，文档明确“预填成功，不等于用户已提交任务”。它没有回传、状态及关闭接口，不能当作全自动执行通道。

实际设置界面只读核对了设备连接和对话流选项，未发现本需求的正式开发者服务加载入口。界面选择的 DeepSeek-V4.1-Flash 只证明当前 UI 选择，模型目录、真实执行、工具保护和会话收尾仍未验证。

后续 Codex 跨项目入口可使用[官方生命周期 hooks](https://developers.openai.com/codex/hooks)的用户级 `SessionStart`/`UserPromptSubmit` 加载工作流上下文，保留原有 hook 并且不改全局 AGENTS。该入口尚未安装，也不能解决 WorkBuddy 的准入缺口；需先通过真实项目闭环，并验证当前桌面确实加载后才能标为可用。

可重复的本机诊断为 `.local-worker/workbuddy_harness_admission.py`（路径相对 workbench）。仅允许读取三个固定公开安装文件，输出文件哈希、静态标记和未验证能力。诊断从不提升 ready，当前返回 `official_harness_admission_required`；相关标记缺失后返回契约未验证。标记仍在或文件哈希改变均不证明获得兼容性与权限。

已在浏览器只读核对正式开放平台，当前为未登录状态。登录页明确“登录即表示已阅读并同意”开发者服务协议、隐私保护指引和数据处理协议；未点击登录、未注册主体、未请求 OAuth 或提交审核。即使完成登录，仍需实际核实应用权限和独立任务契约，不能直接跳到调用。
