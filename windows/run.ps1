param(
    [Parameter(Mandatory=$true)][string]$Ip,
    [int]$Port = 8443,
    [ValidateSet(1280,1600,1920,2560)][int]$Width = 1920,
    [ValidateSet(10,15,20,24,30)][int]$Fps = 20,
    [switch]$EnableControl
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "Run .\install.ps1 first." }
$Args = @((Join-Path $Root "host.py"), "--ip", $Ip, "--port", "$Port", "--width", "$Width", "--fps", "$Fps")
if ($EnableControl) { $Args += "--enable-control" }
& $Python @Args
