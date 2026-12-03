@echo off
setlocal
set "FARMCHAIN_FIGMA_ROOT=%~dp0."
set "FARMCHAIN_FIGMA_MODE=%~1"

powershell.exe -NoProfile -NonInteractive -Command ^
  "$ErrorActionPreference = 'Stop';" ^
  "$project = (Get-Item -LiteralPath $env:FARMCHAIN_FIGMA_ROOT).FullName;" ^
  "$promptPath = Join-Path $project 'Update-FarmChain-Figma.txt';" ^
  "$prompt = (Get-Content -LiteralPath $promptPath -Encoding UTF8 -Raw).Trim();" ^
  "$uri = 'codex://threads/new?path=' + [Uri]::EscapeDataString($project) + '&prompt=' + [Uri]::EscapeDataString($prompt);" ^
  "if ($env:FARMCHAIN_FIGMA_MODE -eq '-Preview') { Write-Output $uri } else { Start-Process -FilePath $uri }"
set "FARMCHAIN_FIGMA_EXIT=%ERRORLEVEL%"
if not "%FARMCHAIN_FIGMA_EXIT%"=="0" pause
exit /b %FARMCHAIN_FIGMA_EXIT%
