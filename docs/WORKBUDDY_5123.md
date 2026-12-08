# WorkBuddy 5.12.3 兼容与验收

## 实现范围

本项目在上游 `54b7470` 基础上增加精确的 5.12.3 候选适配，不将未知版本视为兼容。
**当前仅安装布局与候选协议通过离线验证，5.12.3 默认桌面的真实派发尚未跑通。**
旧 5.8.2、5.8.3、5.9.2、5.9.3 布局继续使用 `WorkBuddy.exe`；5.12.3 使用安装版本
目录的 `WorkBuddy-app.exe`，不使用外层更新启动器。执行器与 worker 共用公开安装
身份及文件解析，版本、运行程序和 CLI 指纹绑定模型目录缓存。

## 公开契约核查

只读核查安装包的 `main/protocol.js`、`main/sidecar-entry.js`、`main/sidecar-manager.js`
及自带 CLI，未读取认证存储。5.12.3 保留 profile 哈希绑定的 control/data 管道，
`session.create` 返回 session、runtime、PID 和数据路径；宿主负责原生凭据交接。
适配器核对管道与子进程真实映像，仅管理自己创建的租约。

5.12.3 的关闭路径使用 `session.kill(confirmExit=true)` 并要求 `exitConfirmed=true`，
在关闭 CLI 输入前请求本租约的进程树收尾。缺失、失败或未知回执不记为已关闭，不重发。
宿主对已消失的租约也可能确认；因此清理前必须核对已验证的 CLI 进程仍存活，
已观察到提前退出、无法核实的恢复租约保持清理未知。该检查与原生回执不是 OS 沙箱，
不能证明任意时序下全机均无残留进程。
新版 PostToolUse 将 `updatedToolOutput` 直接写入原生结果的 `content`，因此新版本
工具任务固定数组输入与输出的 `content-v1` 格式；旧任务保留原格式，保护代码变化阻止旧排队任务换版。

## 运行与验收

启动方式、离线回归和项目规则绑定见根 README。无独立构建步骤。

1. 使用者打开并登录自己的 WorkBuddy；旧版可按安装指南完成一次普通聊天预热。
   **5.12.3 缺少 sidecar 通道时在此停止，不继续下列步骤，不再反复预热。**
2. 核对安装路径与 `.workbuddy` profile，刷新无提示词模型目录，确认明确模型存在。
3. 在原 Codex 聊天运行无推理通知诊断，确认 listener 启动后结束回合，核对实际返回事件。
4. 按明确授权临时开启协作及积分调用、关闭无法落实的可选金额/请求硬上限；单任务、并发 1。
5. 真实任务后独立检查文件、测试、原生工具证据、租约关闭与完成通知，随后恢复调用设置。

兼容单元测试和协议 mock 不替代真实推理、工具执行、进程树收尾与桌面通知验收。
实际模型用量、积分扣减或底层调用数未知时保留未知；用户最终验收前不宣称整体验收通过。
本阶段不安装全局协作规则、不改 WorkBuddy 安装包、不复用原有聊天、不启用 worktree。

## 已核实的真实运行停点

使用者已完成一轮普通聊天预热，但本机没有 profile 绑定的 sidecar control 管道。
公开安装包 `main/server.js` 默认开启 `WORKBUDDY_ENABLE_LOCAL_HARNESS_SESSION_TRANSPORT`，
并明确写明 `local sessions use the daemon Harness; CLI prewarm pool is not started`。
普通会话通过 `ConversationHarnessClient` 使用宿主的 `WorkbuddyHarnessHost`；
`connectLocalHarness` 创建进程内 Harness，账户和产品采用 external 模式，由桌面
`HarnessExternalAuthority` 同步。包中仍有 sidecar 代码，不表示默认聊天会启动其通道。

现适配器只能管理独立 sidecar 租约，不能连接上述宿主内对象。继续需要新的宿主接入设计，
核实可支持外部任务且保留账户授权、任务归属、模型确认、工具保护和精确收尾的入口。
此次没有读取认证数据、注入桌面对象、切换内部传输开关、修改安装包或更换模型。
无通道时保持 `ready=false`，输出 `native_transport_unavailable`；不再指导反复预热。
真正派发前仍需原生模型目录预检，已有一次真实任务授权尚未使用。

## 已完成与未完成的验证

安装检查、工作台 HTTP、WorkBuddy 离线回归和通知离线回归已执行；原始日志留本机
`.scratch/`。原 Codex 聊天的无推理诊断实际收到一次事件，本地回执为 `delivered`、
`send_attempts=1`、`model_called=false`、`task_dispatched=false`。
这证明此时此聊天的唤醒，不证明真实任务通知、客户端重启或其他聊天的行为。

未执行真实模型任务，未建立任务验收记录，未开启积分调用及自动协作。全局规则未安装，
用户最终验收仍未完成。旧依赖备份保留于忽略的草稿目录，尚未清理。
