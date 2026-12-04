$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
. 'D:/CangjieN/cangjie/envsetup.ps1'
$compiler = 'D:/CangjieN/cangjie/bin/cjc.exe'
if (-not (Test-Path $compiler)) { throw "找不到仓颉 SDK: $compiler" }
New-Item -ItemType Directory -Force (Join-Path $root 'build') | Out-Null
& $compiler (Join-Path $root 'main.cj') (Join-Path $root 'semantic.cj') -o (Join-Path $root 'build/frontend.exe')
if ($LASTEXITCODE -ne 0) { throw '仓颉编译失败' }
Write-Output "仓颉编译完成: $root/build/frontend.exe"
