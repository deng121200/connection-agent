# Repository Guidelines

## 项目状态

2026-12-08 用户已关闭本项目并终止本机 Agent 间通信试验。源码仅作留档；不启动工作台、不注册 MCP、不安装钩子、不派发任务、不发唤醒诊断或完成通知。取消原有自动协作预检和规则绑定要求。仅用户明确另行要求重新启用时才重新评估。关闭记录见 `docs/PROJECT_CLOSED.md`。

## 项目结构

`workbench/` 保留上游工作台与 MIT 许可证，测试位于 `workbench/.local-worker/tests/`；`scripts/` 是项目入口，`tests/` 是通知诊断离线测试，`docs/` 保存历史方案。`.scratch/`、`.bridge/`、`.codex/`、本机模型配置和依赖不提交。历史方案中的下一步不代表当前授权。

## 离线验证

仅在维护或核验源码时运行（PowerShell 7）：

```powershell
pwsh -NoProfile -File .\scripts\check.ps1
pwsh -NoProfile -File .\scripts\check.ps1 -Suite cross_chat
```

可选子集为 install、workbuddy、notification、cross_chat；这些是离线回归，不调用真实模型。应用无独立编译步骤。历史启动入口 `scripts/start.ps1` 和规则绑定入口 `scripts/bind-project-rules.py` 保留，但本机停用期间不执行，不通过启动服务验证停用结果。

## 代码与提交

UTF-8 无 BOM，Python/PowerShell 四空格；沿用现有协议，测试用 unittest、文件名 `test_*.py`。修改后运行受影响检查，区分历史证据、离线测试和真实运行；未完成的第二阶段不宣称验收通过。

提交格式 `<type>: <中文说明>`，按主题提交并审阅暂存区；仅推送既有 origin 的明确分支，不自动合并 main 或向第三方 upstream 推送。密钥、运行日志、个人配置和依赖不提交。AGENTS.md 用 VS Code 编辑，独立 docs 提交，报告增删行数、总行数与字节数。

## 本机边界

不修改全局 AGENTS 符号链接、原有 notify、其他 MCP、WorkBuddy 安装或登录数据。不恢复本项目 MCP、协作开关或后台监听。保留源码与 .scratch 备份，不将关闭项目解释为删除文件授权。
