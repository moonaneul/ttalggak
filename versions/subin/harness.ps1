param([Parameter(ValueFromRemainingArguments=$true)][string[]]$Arguments)
$ErrorActionPreference = 'Stop'
$repository = $PSScriptRoot
$configPath = Join-Path $repository '.harness/local.json'
$interpreter = $env:DDALKKAK_PYTHON
if (!$interpreter -and (Test-Path -LiteralPath $configPath)) {
    $interpreter = (Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json).python
}
if (!$interpreter) { $interpreter = 'python' }
& $interpreter -B (Join-Path $repository 'harness/main.py') @Arguments
exit $LASTEXITCODE
