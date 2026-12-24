# 编译手柄宿主插件并复制到 ViceHook 的 mods 目录
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$mods = "D:\game\gta\GAME\LMB\mods"
Push-Location $here
try {
  cargo build --release
  if ($LASTEXITCODE) { throw "cargo build failed" }
  Copy-Item "target\release\gta6_map_pad_hold.dll" (Join-Path $mods "gta6-map-pad-hold.asi") -Force
  Write-Host "deployed: $mods\gta6-map-pad-hold.asi"
} finally {
  Pop-Location
}
