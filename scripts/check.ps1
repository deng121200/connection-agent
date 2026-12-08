[CmdletBinding()]
param([ValidateSet('all', 'install', 'workbuddy', 'notification')][string]$Suite = 'all')
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$taskPython = Join-Path $taskRoot 'workbench\.local-worker\venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) { throw '请先按 README 安装项目 Python 依赖。' }
$taskTests = Join-Path $taskRoot 'workbench\.local-worker\tests'
$taskPatterns = @{
    install = @('test_opensource_bootstrap.py', 'test_workflow_guides.py')
    workbuddy = @('test_workbuddy*.py')
    notification = @('test_completion*.py')
}
$taskSuites = if ($Suite -eq 'all') { @('install', 'workbuddy', 'notification') } else { @($Suite) }
foreach ($taskSuite in $taskSuites) {
    foreach ($taskPattern in $taskPatterns[$taskSuite]) {
        Write-Output "SUITE=$taskSuite PATTERN=$taskPattern"
        & $taskPython -B -m unittest discover -s $taskTests -p $taskPattern
        if ($LASTEXITCODE -ne 0) { throw "测试失败：$taskPattern，退出码 $LASTEXITCODE" }
    }
}
