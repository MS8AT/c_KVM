[CmdletBinding()]
param(
    [int]$BridgePort = 8788
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$runtime = Join-Path $env:LOCALAPPDATA 'OSKVM'
$data = Join-Path $runtime 'picoclaw-data'
$configPath = Join-Path $data 'config.json'
$tokenPath = Join-Path $runtime 'bridge-token.txt'

if (-not (Test-Path -LiteralPath $tokenPath)) {
    throw 'Bridge token not found. Start the desktop bridge once before configuring PicoClaw.'
}
New-Item -ItemType Directory -Force -Path $data | Out-Null

if (-not (Test-Path -LiteralPath $configPath)) {
    Write-Host 'Creating the official PicoClaw configuration...'
    docker run --rm -v "${data}:/root/.picoclaw" docker.io/sipeed/picoclaw:latest
    if (-not (Test-Path -LiteralPath $configPath)) {
        throw 'PicoClaw did not create config.json.'
    }
}

& python (Join-Path $root 'configure_picoclaw.py') `
    --config $configPath `
    --token-file $tokenPath `
    --agent (Join-Path $root 'AGENT.md') `
    --port $BridgePort `
    --model-registry 'C:\Users\MMS\Documents\AI_NEW\config\model-registry.json'

Write-Host 'Provider/API credentials are intentionally not written. Configure them in PicoClaw Launcher.'
