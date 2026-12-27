param()
$ErrorActionPreference = 'Stop'

# Local development tools only, outside the Git repository. No global installers,
# no permanent PATH changes, no project edits and no law/OpenAI API requests.
$toolRoot = Join-Path $env:LOCALAPPDATA 'ttalggak-contract-tools'
$module = Split-Path -Parent $PSScriptRoot
$requirements = Join-Path $module 'requirements-contract-api.txt'
if (-not (Test-Path -LiteralPath $requirements -PathType Leaf)) { throw 'Missing contract-sidecar requirements.' }
if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'This setup is for Windows x64. Stop and choose the matching JDK distribution.' }
New-Item -ItemType Directory -Path $toolRoot -Force | Out-Null

function Invoke-Checked {
    param([string]$Exe, [string[]]$Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed: $(Split-Path -Leaf $Exe) (exit $LASTEXITCODE)" }
}

# Exact team JDK, portable ZIP from the official Adoptium repository.
$jdkZip = 'OpenJDK21U-jdk_x64_windows_hotspot_21.0.13.1_2.zip'
$jdkUrl = 'https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/' + $jdkZip
$jdkArchive = Join-Path $toolRoot $jdkZip
$jdkChecksum = "$jdkArchive.sha256.txt"
$jdkExtract = Join-Path $toolRoot 'temurin21'
$jdk = Join-Path $jdkExtract 'jdk-21.0.13.1+2'

Write-Host '[1/4] Verify isolated Eclipse Temurin JDK 21.0.13.1+2'
if (-not (Test-Path -LiteralPath (Join-Path $jdk 'bin\javac.exe') -PathType Leaf)) {
    if (Test-Path -LiteralPath $jdk) { throw 'Incomplete JDK directory exists. Inspect it before retrying.' }
    if (-not (Test-Path -LiteralPath $jdkChecksum -PathType Leaf)) {
        Invoke-Checked 'curl.exe' @('--fail','--location','--show-error','--silent','--output',$jdkChecksum,($jdkUrl + '.sha256.txt'))
    }
    if (-not (Test-Path -LiteralPath $jdkArchive -PathType Leaf)) {
        Invoke-Checked 'curl.exe' @('--fail','--location','--show-error','--output',$jdkArchive,$jdkUrl)
    }
    $checksumText = (Get-Content -LiteralPath $jdkChecksum -Raw).Trim()
    $match = [regex]::Match($checksumText, '^([a-fA-F0-9]{64})(?:\s|$)')
    if (-not $match.Success) { throw 'Invalid official JDK checksum file.' }
    $actualHash = (Get-FileHash -LiteralPath $jdkArchive -Algorithm SHA256).Hash
    if ($actualHash -ne $match.Groups[1].Value) { throw 'JDK checksum mismatch. Do not extract; inspect the partial or invalid download.' }
    New-Item -ItemType Directory -Path $jdkExtract -Force | Out-Null
    Expand-Archive -LiteralPath $jdkArchive -DestinationPath $jdkExtract
}
$releasePath = Join-Path $jdk 'release'
if (-not (Test-Path -LiteralPath $releasePath -PathType Leaf)) { throw 'JDK release metadata missing.' }
$release = Get-Content -LiteralPath $releasePath -Raw
if ($release -notmatch '(?m)^JAVA_VERSION="21\.0\.13\.1"\r?$' -or $release -notmatch '(?m)^JAVA_RUNTIME_VERSION="21\.0\.13\.1\+2[^"\r\n]*"\r?$') { throw 'Unexpected JDK version.' }
$env:JAVA_HOME = $jdk
$env:Path = (Join-Path $jdk 'bin') + ';' + $env:Path
Invoke-Checked (Join-Path $jdk 'bin\java.exe') @('-version')
Invoke-Checked (Join-Path $jdk 'bin\javac.exe') @('-version')

Write-Host '[2/4] Install pinned uv 0.13.12 in its own Python environment'
$uvRoot = Join-Path $toolRoot 'uv-bootstrap'
$uvPython = Join-Path $uvRoot 'Scripts\python.exe'
$uvExe = Join-Path $uvRoot 'Scripts\uv.exe'
if (-not (Test-Path -LiteralPath $uvPython -PathType Leaf)) {
    Invoke-Checked 'python.exe' @('-m','venv',$uvRoot)
}
if (-not (Test-Path -LiteralPath $uvExe -PathType Leaf)) {
    Invoke-Checked $uvPython @('-m','pip','install','--disable-pip-version-check','--index-url','https://pypi.org/simple','uv==0.13.12')
}
$uvVersion = & $uvExe --version
if ($LASTEXITCODE -ne 0 -or $uvVersion -notmatch '^uv 0\.13\.12(?:\s|$)') { throw 'Pinned uv version mismatch.' }
Write-Host $uvVersion

Write-Host '[3/4] Install managed Python 3.13.18 without replacing Python 3.12'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $toolRoot 'python'
$env:UV_PYTHON_BIN_DIR = Join-Path $toolRoot 'python-bin'
$env:UV_CACHE_DIR = Join-Path $toolRoot 'uv-cache'
Invoke-Checked $uvExe @('python','install','3.13.18')
$managedPython = (& $uvExe python find --managed-python 3.13.18 | Select-Object -Last 1).Trim()
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $managedPython -PathType Leaf)) { throw 'Managed Python 3.13.18 not found.' }
$contractEnv = Join-Path $toolRoot 'contract-venv'
$contractPython = Join-Path $contractEnv 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $contractPython -PathType Leaf)) {
    Invoke-Checked $uvExe @('venv','--python',$managedPython,$contractEnv)
}
$pyVersion = & $contractPython --version
if ($LASTEXITCODE -ne 0 -or $pyVersion.Trim() -ne 'Python 3.13.18') { throw 'Contract Python version mismatch.' }
Write-Host $pyVersion

Write-Host '[4/4] Install only the independent contract FastAPI dependencies'
Invoke-Checked $uvExe @('--system-certs','pip','install','--python',$contractPython,'--index-url','https://pypi.org/simple','-r',$requirements)
Invoke-Checked $contractPython @('-c',"import importlib.metadata as m; expected={'fastapi':'0.165.0','pydantic':'2.14.4','uvicorn':'0.55.0'}; actual={k:m.version(k) for k in expected}; print(actual); assert actual==expected, actual")

Write-Host 'TOOLCHAIN_READY: isolated JDK, Python and contract FastAPI dependencies'
Write-Host "JAVA_HOME=$jdk"
Write-Host "CONTRACT_PYTHON=$contractPython"
Write-Host 'Maven is supplied by the repository Maven Wrapper on the development branch.'
Write-Host 'No repository changes, no AI inference calls, no system-wide PATH changes.'
$env:CONTRACT_PYTHON = $contractPython
