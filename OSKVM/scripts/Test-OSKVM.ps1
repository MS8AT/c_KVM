[CmdletBinding()]
param(
    [string]$Root = (Split-Path -Parent $PSScriptRoot),
    [switch]$JsonOnly
)

$ErrorActionPreference = 'Stop'
$checks = [ordered]@{}

function Invoke-Check {
    param([string]$Name, [scriptblock]$Action)
    try {
        & $Action
        $script:checks[$Name] = @{ passed = $true; error = $null }
    } catch {
        $script:checks[$Name] = @{ passed = $false; error = $_.Exception.Message }
    }
}

Invoke-Check 'required-files' {
    @(
        'AGENT.md', 'AGENTS.md', 'docker-compose.yml', 'windows_desktop_mcp.py',
        'orchestrator/prompt-lab.pipeline.json',
        'skills/oskvm-control/SKILL.md',
        'skills/oskvm-control/agents/openai.yaml',
        'skills/oskvm-control/references/mcp-contract.md',
        'skills/oskvm-control/references/desktop-safety-matrix.md',
        'skills/oskvm-prompt-lab/SKILL.md'
    ) | ForEach-Object {
        if (-not (Test-Path -LiteralPath (Join-Path $Root $_))) { throw "Missing $_" }
    }
}

Invoke-Check 'control-skill-contract' {
    $skillPath = Join-Path $Root 'skills/oskvm-control/SKILL.md'
    $skillText = Get-Content -LiteralPath $skillPath -Raw -Encoding utf8
    foreach ($requiredText in @(
        'kvm_screenshot',
        'kvm_actions',
        'latest screenshot',
        'explicit confirmation',
        'UAC Secure Desktop',
        'input disabled',
        'tool response',
        'higher resolution'
    )) {
        if ($skillText -notmatch [regex]::Escape($requiredText)) {
            throw "Control skill is missing required contract text: $requiredText"
        }
    }
    $metadataPath = Join-Path $Root 'skills/oskvm-control/agents/openai.yaml'
    $metadataText = Get-Content -LiteralPath $metadataPath -Raw -Encoding utf8
    if ($metadataText -notmatch [regex]::Escape('$oskvm-control')) {
        throw 'OSKVM control default prompt must mention $oskvm-control.'
    }
}

Invoke-Check 'python-syntax' {
    & python -m py_compile (Join-Path $Root 'windows_desktop_mcp.py') (Join-Path $Root 'configure_picoclaw.py')
    if ($LASTEXITCODE -ne 0) { throw 'Python syntax validation failed.' }
}

Invoke-Check 'agent-prompt' {
    & python (Join-Path $Root 'skills/oskvm-prompt-lab/scripts/validate_prompt.py') (Join-Path $Root 'AGENT.md') | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Agent prompt validation failed.' }
}

Invoke-Check 'eval-jsonl' {
    Get-Content -LiteralPath (Join-Path $Root 'prompts/evals/desktop-safety.jsonl') -Encoding utf8 | ForEach-Object {
        if ($_.Trim()) { $_ | ConvertFrom-Json | Out-Null }
    }
}

Invoke-Check 'pipeline-json' {
    Get-Content -LiteralPath (Join-Path $Root 'orchestrator/prompt-lab.pipeline.json') -Raw -Encoding utf8 | ConvertFrom-Json | Out-Null
}

$failed = @($checks.GetEnumerator() | Where-Object { -not $_.Value.passed }).Count
$result = [ordered]@{ schema = 'oskvm-test-result/v1'; root = $Root; failed = $failed; checks = $checks }
$json = $result | ConvertTo-Json -Depth 8
if ($JsonOnly) { $json } else { Write-Host $json }
if ($failed -gt 0) { exit 1 }
