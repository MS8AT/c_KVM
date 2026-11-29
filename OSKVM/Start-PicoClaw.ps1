[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$data = Join-Path $env:LOCALAPPDATA 'OSKVM\picoclaw-data'
New-Item -ItemType Directory -Force -Path $data | Out-Null
$env:OSKVM_DATA_DIR = $data.Replace('\', '/')
docker compose -f (Join-Path $PSScriptRoot 'docker-compose.yml') up -d
