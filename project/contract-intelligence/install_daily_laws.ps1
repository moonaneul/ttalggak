# Windows user only. No passwords or API credentials in task arguments.
$ErrorActionPreference = 'Stop'
$taskName = 'Ttalggak-Contract-Laws-KST'
$python = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\ai-service\.venv\Scripts\pythonw.exe')).Path
$job = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'daily_laws.py')).Path
$identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$existing = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($existing -and ($existing.Actions.Execute -ne $python -or $existing.Actions.Arguments -ne "-B -X utf8 ""$job""")) {
    throw 'Existing task belongs to another checkout'
}
$action = New-ScheduledTaskAction -Execute $python -Argument "-B -X utf8 ""$job""" -WorkingDirectory $PSScriptRoot
$daily = New-ScheduledTaskTrigger -Daily -At '00:00'
$daily.StartBoundary = [DateTimeOffset]::Now.ToOffset([TimeSpan]::FromHours(9)).ToString('yyyy-MM-dd') + 'T00:00:00+09:00'
$login = New-ScheduledTaskTrigger -AtLogOn -User $identity
$principal = New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 25)
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger @($daily,$login) -Settings $settings -Principal $principal -Description 'Check the daily MOLEG sources and isolated MySQL export for the local contract demo.' -Force | Select-Object TaskName,State
Get-ScheduledTaskInfo -TaskName $taskName | Select-Object NextRunTime,LastTaskResult
