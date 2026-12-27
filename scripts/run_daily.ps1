<#
.SYNOPSIS
    一键运行微信公众号「大模型智能指数日报」生成/推送脚本，可配合 Windows 任务计划程序每天定时自动执行。
.EXAMPLE
    .\scripts\run_daily.ps1
    .\scripts\run_daily.ps1 -DryRun
    .\scripts\run_daily.ps1 -PushWeChat
#>
param(
    [switch]$DryRun,
    [switch]$PushWeChat,
    [switch]$Publish
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$cmdArgs = @("-m", "src.main")
if ($DryRun) { $cmdArgs += "--dry-run" }
if ($PushWeChat) { $cmdArgs += "--push-wechat" }
if ($Publish) { $cmdArgs += "--publish" }

Write-Host "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] Running python $($cmdArgs -join ' ')" -ForegroundColor Cyan
python @cmdArgs
exit $LASTEXITCODE
