# Compile the MQL5 sources on Windows (PRD section 5). The counterpart of scripts/compile.sh.
#   powershell -File scripts/compile.ps1
# MetaEditor is taken from $env:MT5_DIR (default: C:\Program Files\MetaTrader 5). The sources and the standard
# library are mirrored into build\MQL5 and compiled there; nothing is written into the MetaTrader installation.
# Any warning fails the build.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$mt5 = if ($env:MT5_DIR) { $env:MT5_DIR } else { "C:\Program Files\MetaTrader 5" }
$editor = Join-Path $mt5 "metaeditor64.exe"
if (-not (Test-Path $editor)) { Write-Error "MetaEditor not found: $editor (set MT5_DIR)" }
# the standard library lives in the data folder: the install folder in portable mode, else under AppData
$include = Join-Path $mt5 "MQL5\Include"
if (-not (Test-Path (Join-Path $include "Trade\Trade.mqh"))) {
  $include = Get-ChildItem "$env:APPDATA\MetaQuotes\Terminal\*\MQL5\Include" -Directory |
    Where-Object { Test-Path (Join-Path $_.FullName "Trade\Trade.mqh") } | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $include) { Write-Error "the MQL5 standard library was not found" }
$mql = Join-Path $root "build\MQL5"
$out = Join-Path $root "build\ex5"
$logs = Join-Path $root "build\logs"
New-Item -ItemType Directory -Force -Path "$mql\Include", "$mql\Experts", "$mql\Scripts", $out, $logs | Out-Null
robocopy $include "$mql\Include" /E /XD Neke /NFL /NDL /NJH /NJS | Out-Null
robocopy (Join-Path $root "mql5\Include\Neke") "$mql\Include\Neke" /MIR /XF *.ex5 /NFL /NDL /NJH /NJS | Out-Null
robocopy (Join-Path $root "mql5\Experts\Neke") "$mql\Experts\Neke" /MIR /XF *.ex5 /NFL /NDL /NJH /NJS | Out-Null
robocopy (Join-Path $root "mql5\Scripts\Neke") "$mql\Scripts\Neke" /MIR /XF *.ex5 /NFL /NDL /NJH /NJS | Out-Null
$failed = $false
$sources = Get-ChildItem "$mql\Experts\Neke\*.mq5", "$mql\Scripts\Neke\*.mq5"
foreach ($src in $sources) {
  $name = $src.BaseName
  $log = Join-Path $logs "$name.log"
  Remove-Item -ErrorAction SilentlyContinue $log, ($src.FullName -replace "\.mq5$", ".ex5")
  Start-Process -FilePath $editor -ArgumentList "/compile:`"$($src.FullName)`"", "/log:`"$log`"" -Wait
  $result = (Get-Content $log -Encoding Unicode | Select-String "^Result:" | Select-Object -Last 1).Line
  $ex5 = $src.FullName -replace "\.mq5$", ".ex5"
  if ($result -match "^Result: 0 errors, 0 warnings" -and (Test-Path $ex5)) {
    Move-Item -Force $ex5 (Join-Path $out "$name.ex5")
    Write-Output "ok    $name"
  } else {
    $failed = $true
    Write-Output "FAIL  $name: $result"
    Get-Content $log -Encoding Unicode | Select-String " : (error|warning) " | Select-Object -First 40
  }
}
if ($failed) { exit 1 }
