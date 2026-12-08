[CmdletBinding()]
param([switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$taskLauncher = Join-Path $taskRoot 'workbench\打开模型工作台.ps1'
& $taskLauncher -NoBrowser
if (-not $?) { throw '工作台启动失败。' }
$taskUrl = 'http://127.0.0.1:8765/?project=' + [uri]::EscapeDataString($taskRoot) + '&host=codex'
Write-Output "PROJECT_URL=$taskUrl"
if (-not $NoBrowser) { Start-Process $taskUrl }
