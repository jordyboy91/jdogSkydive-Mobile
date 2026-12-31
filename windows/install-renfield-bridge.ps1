param(
    [switch]$EnableControl,
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python Launcher (py.exe) was not found. Install Python 3.11+ and rerun."
}

Push-Location $RepoRoot
try {
    & py -3.11 --version
    if ($LASTEXITCODE -ne 0) { throw "Python 3.11 was not found. Install Python 3.11 and rerun." }

    $VenvPython = Join-Path $RepoRoot ".venv-agent\Scripts\python.exe"
    if (-not (Test-Path $VenvPython)) {
        & py -3.11 -m venv (Join-Path $RepoRoot ".venv-agent")
        if ($LASTEXITCODE -ne 0) { throw "Could not create the virtual environment." }
    }

    & $VenvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
    & $VenvPython -m pip install -r (Join-Path $RepoRoot "windows\mcp-requirements.txt")
    if ($LASTEXITCODE -ne 0) { throw "Installing Renfield bridge dependencies failed." }

    if (-not $SkipTests) {
        & $VenvPython -m compileall -q (Join-Path $RepoRoot "windows")
        if ($LASTEXITCODE -ne 0) { throw "Python compile check failed." }
        & $VenvPython -m unittest discover -s (Join-Path $RepoRoot "windows\tests") -p "test_agent_bridge.py" -v
        if ($LASTEXITCODE -ne 0) { throw "Renfield bridge unit tests failed." }
    }

    Write-Host ""
    Write-Host "Renfield MCP bridge dependencies are installed." -ForegroundColor Green
    Write-Host "Read-only start command:"
    Write-Output ("& " + $VenvPython + " " + (Join-Path $RepoRoot "windows\agent_bridge.py"))
    if ($EnableControl) {
        Write-Warning "Interactive control was requested. Only allowlisted mouse, keyboard and app actions are enabled."
        Write-Host "Control-enabled start command:"
        Write-Output ("& " + $VenvPython + " " + (Join-Path $RepoRoot "windows\agent_bridge.py") + " --enable-control")
    } else {
        Write-Host "Control remains disabled. Add --enable-control to the start command only when you intend to allow input actions."
    }
    Write-Host "Stop the bridge with Ctrl+C. Do not expose this stdio bridge through a public tunnel."
}
finally {
    Pop-Location
}
