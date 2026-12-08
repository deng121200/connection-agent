[CmdletBinding()]
param([ValidateSet('all', 'install', 'workbuddy', 'notification', 'cross_chat')][string]$Suite = 'all')
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$taskPython = Join-Path $taskRoot 'workbench\.local-worker\venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) { throw '请先按 README 安装项目 Python 依赖。' }
$taskRunner = Join-Path $taskRoot 'scripts\run-tests.py'
$taskPatterns = @{
    install = @('test_opensource_bootstrap.py', 'test_workflow_guides.py')
    workbuddy = @('test_workbuddy*.py')
    notification = @('test_completion*.py')
    cross_chat = @('test_cross_chat.py')
}
$taskSuites = if ($Suite -eq 'all') { @('install', 'workbuddy', 'notification', 'cross_chat') } else { @($Suite) }
foreach ($taskSuite in $taskSuites) {
    foreach ($taskPattern in $taskPatterns[$taskSuite]) {
        Write-Output "SUITE=$taskSuite PATTERN=$taskPattern"
        & $taskPython -B $taskRunner $taskPattern
        if ($LASTEXITCODE -ne 0) { throw "测试失败：$taskPattern，退出码 $LASTEXITCODE" }
    }
}
if ($Suite -in @('all', 'notification')) {
    Write-Output 'SUITE=notification PATTERN=test_notify_probe.py'
    & $taskPython -B -m unittest discover -s (Join-Path $taskRoot 'tests') -p test_notify_probe.py
    if ($LASTEXITCODE -ne 0) { throw '项目通知诊断测试失败。' }
}
