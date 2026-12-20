param([ValidateSet('enable', 'disable', 'status')][string]$Action = 'enable')
$ErrorActionPreference = 'Stop'
$farmChainRoot = Split-Path -Parent $PSScriptRoot
$farmChainTaskName = 'FarmChain Vercel Connection'

if ($Action -eq 'disable') {
    Unregister-ScheduledTask -TaskName $farmChainTaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Output 'FarmChain automatic startup disabled.'
    return
}
if ($Action -eq 'status') {
    Get-ScheduledTask -TaskName $farmChainTaskName -ErrorAction SilentlyContinue | Select-Object TaskName, State
    Get-ScheduledTaskInfo -TaskName $farmChainTaskName -ErrorAction SilentlyContinue | Select-Object LastRunTime, LastTaskResult, NextRunTime
    return
}

$farmChainPython = Join-Path $farmChainRoot 'backend\.venv\Scripts\pythonw.exe'
$farmChainScript = Join-Path $PSScriptRoot 'vercel-local.py'
if (!(Test-Path -LiteralPath $farmChainPython) -or !(Test-Path -LiteralPath $farmChainScript)) {
    throw 'FarmChain Python environment or connection script is missing.'
}
$farmChainUser = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$farmChainAction = New-ScheduledTaskAction -Execute $farmChainPython -Argument ('-u "{0}" watch' -f $farmChainScript) -WorkingDirectory $farmChainRoot
$farmChainLogon = New-ScheduledTaskTrigger -AtLogOn -User $farmChainUser
# A second trigger brings back the supervisor if it is killed, including after
# resume. MultipleInstances=IgnoreNew and the Python lock prevent duplicates.
$farmChainRetry = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Minutes 5)
$farmChainSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
$farmChainPrincipal = New-ScheduledTaskPrincipal -UserId $farmChainUser -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $farmChainTaskName -Action $farmChainAction -Trigger @($farmChainLogon, $farmChainRetry) -Settings $farmChainSettings -Principal $farmChainPrincipal -Description 'Restore FarmChain API/tunnel at Windows logon and supervise the existing Vercel release. No database migration or source deployment.' -Force | Out-Null
Start-ScheduledTask -TaskName $farmChainTaskName
Get-ScheduledTask -TaskName $farmChainTaskName | Select-Object TaskName, State
