[CmdletBinding()]
param(
    [int]$Port = 8788,
    [switch]$AllowInput,
    [switch]$ListenOnLan,
    [switch]$VerboseBridge
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$runtime = Join-Path $env:LOCALAPPDATA 'OSKVM'
$tokenPath = Join-Path $runtime 'bridge-token.txt'

New-Item -ItemType Directory -Force -Path $runtime | Out-Null
if (-not (Test-Path -LiteralPath $tokenPath)) {
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $token = [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
    Set-Content -LiteralPath $tokenPath -Value $token -Encoding ascii -NoNewline
}

$token = (Get-Content -LiteralPath $tokenPath -Raw).Trim()
[Environment]::SetEnvironmentVariable('DESKTOP_BRIDGE_TOKEN', $token, 'User')
$hostAddress = if ($ListenOnLan) { '0.0.0.0' } else { '127.0.0.1' }
$arguments = @(
    (Join-Path $root 'windows_desktop_mcp.py'),
    '--host', $hostAddress,
    '--port', $Port
)
if ($AllowInput) { $arguments += '--allow-input' }
if ($VerboseBridge) { $arguments += '--verbose' }

Write-Host "Desktop bridge: http://${hostAddress}:$Port/mcp"
Write-Host "Input enabled: $($AllowInput.IsPresent)"
Write-Host 'Keep this window open. Press Ctrl+C to stop.'
$oldToken = $env:DESKTOP_BRIDGE_TOKEN
$env:DESKTOP_BRIDGE_TOKEN = $token
try { & python @arguments } finally { $env:DESKTOP_BRIDGE_TOKEN = $oldToken }

# SIG # Begin signature block
# MIIHPAYJKoZIhvcNAQcCoIIHLTCCBykCAQExDzANBglghkgBZQMEAgEFADB5Bgor
# BgEEAYI3AgEEoGswaTA0BgorBgEEAYI3AgEeMCYCAwEAAAQQH8w7YFlLCE63JNLG
# KX7zUQIBAAIBAAIBAAIBAAIBADAxMA0GCWCGSAFlAwQCAQUABCB7oG57B/0IN4pa
# dyOMMpESrj4w1JhRfJYyAYNB5WTau6CCBCQwggQgMIICiKADAgECAhArQ12eM2ka
# gkp59WeuN7OAMA0GCSqGSIb3DQEBCwUAMCgxJjAkBgNVBAMMHU9TS1ZNIExvY2Fs
# IFRlc3QgQ29kZSBTaWduaW5nMB4XDTI2MDgwNjE4MDIyOFoXDTI2MTEwNDE4MTIy
# OFowKDEmMCQGA1UEAwwdT1NLVk0gTG9jYWwgVGVzdCBDb2RlIFNpZ25pbmcwggGi
# MA0GCSqGSIb3DQEBAQUAA4IBjwAwggGKAoIBgQDCfg1Cd/CxlkCsTy/ko+6vXMXN
# jZYNRZYn0PCHWIwPoKIFOih548Nl7zKvpbbGPzXWUjMH+iJ9X1prJyKYCM1Rl9iP
# df+qxi6WIGzRABFVzmlD9U4FN+wQZEbf9oiNv8HvOg5QHO6fHWydbTAHUCNk8sBx
# siM3UnqvTLgoweHmRtG+3MEr30XhcElQD978XNUjPvcxKmq5KsVQvwLTxukSah6r
# NvAigOBVpiDmvWDMChaMfo8DfP3KRNmDbfG/3Y7ar0055AHZPojrTa90sTPalAQq
# yU4/SBa8xqiskIMfvF/FmPrgQs0Fu4dAWH8Yjb4j48GG4C9cygXyFx4Bf5tbW6Af
# naqs3Ijf1OOGtPpA5rZubhbotEfFibkEAHZ1HStqq1E4Ih7EE5zKKUKI1c9IJ06f
# 8j747aGKhbGCWO5Fy8GvkD3KbWdY/n5LP6cqsLnfxYygZR9IJg2Kt6LPkQZ6kxlt
# 4EXErlORsdkRNueOy7vWboTSGJDWmkUiWQMgwiUCAwEAAaNGMEQwDgYDVR0PAQH/
# BAQDAgeAMBMGA1UdJQQMMAoGCCsGAQUFBwMDMB0GA1UdDgQWBBTW5ZjK/MUDUSvM
# nr36a737aoJIrzANBgkqhkiG9w0BAQsFAAOCAYEAfVAE08uXo6xtOp1aKlYHzTgN
# PBb4EmS75FxJa/VHgae2KIabfFT6fkEThYItSWJStrBnSp10dHYKY7RgSZqQBVyl
# JQSqCvNCC4+w7hWV6yN/PunVTvo1mUtniQWTicgS7hm7QoC6bpwZfaXtk5r7TwDU
# bCBaCIDLWMLT8OfqHS4yNYQsmMhnQphOuC2a38ronA5l+VLEBAwmpqCXeYjiy47O
# UCF98i/fzJh22j9Hbnf4483gL6Tyrc3yMa7UyFN95pE/O1jx2BAY/UlmrMsUvzii
# NuPyjz8aMUpZBHZUPe1NogAwOfjEefkDdsu2UVzdnSyh4DGoxrmEaTbyU7a14WDJ
# 5nFOYLdwDIksqCIMM7MTEvOzIiC9QaFLc+dFtlaycnHx2GYL/nM9gsHQfxBjxBTT
# Ux8LNlnQP4w6Wm0WBgOnCjJmQ6RugdXxLVUXA2+cBNE+WbIMChFEDlutORxZk206
# vBEMVP9f1/tdc+eWyKn4fbxT1W6694BDH6wJaYw9MYICbjCCAmoCAQEwPDAoMSYw
# JAYDVQQDDB1PU0tWTSBMb2NhbCBUZXN0IENvZGUgU2lnbmluZwIQK0NdnjNpGoJK
# efVnrjezgDANBglghkgBZQMEAgEFAKCBhDAYBgorBgEEAYI3AgEMMQowCKACgACh
# AoAAMBkGCSqGSIb3DQEJAzEMBgorBgEEAYI3AgEEMBwGCisGAQQBgjcCAQsxDjAM
# BgorBgEEAYI3AgEVMC8GCSqGSIb3DQEJBDEiBCAsmbCZFG+d/tkWPk23zB0og356
# dHV7OhCJk3t8e4RwkTANBgkqhkiG9w0BAQEFAASCAYBXTcEnmNS6VBQUX1vM+Pzt
# 9VclLSpK1Guoasj33zpfGfj6rzDm1enI1nB0b+ttE/S00+JrGJK3ww1DEEeAxTcD
# lW2MiPPhb+HOuLY4Cd4sGyZMDtK1yMB+9TolOBD9WDNHVRewRH0wApaRU7+xINh1
# d452c88IPAi/IKRhBNA1WHB2fWZ/7mtGChQsa1vmxbkeLeumPV/SrAeM3yDcx/mt
# 9UThyGusJe1DHD4iGI04Yl8gQ6AkM6WbMDuJFmcgWHHqS1WnCBzlyVk5cqU4HUw9
# aeQl5K4r/O2L3QSDdDVKDJyjezmOS0t284b2oZWotUZhWN+slONeBgjtrAnfaHrm
# 95f3R2oEGrY4iqK5ZBbzP8SqZ1WZYHfQNiUtj5/7S+jZ1ZeekjIqlb32aHJa3Ahk
# yJQf17zQcaE4XsT+7/HseuzI+IhDURUz+n8h3/ZXlBDYOhByAEKg5u4E06LHwZ/1
# fABcVAsDhb/V+n1+l2dCjr5busp/iM+qcXwfeO0PboA=
# SIG # End signature block
