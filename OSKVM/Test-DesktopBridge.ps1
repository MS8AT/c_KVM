[CmdletBinding()]
param(
    [int]$Port = 8788,
    [string]$ScreenshotPath = '',
    [ValidateRange(1, 4096)]
    [int]$ScreenshotWidth = 480,
    [ValidateRange(1, 100)]
    [int]$ScreenshotQuality = 40
)

$ErrorActionPreference = 'Stop'
$tokenPath = Join-Path $env:LOCALAPPDATA 'OSKVM\bridge-token.txt'
if (-not (Test-Path -LiteralPath $tokenPath)) {
    throw 'Bridge token not found. Run Start-DesktopBridge.ps1 first.'
}
$token = (Get-Content -LiteralPath $tokenPath -Raw).Trim()
$headers = @{ 'X-Desktop-Bridge-Token' = $token }
$uri = "http://127.0.0.1:$Port/mcp"

function Invoke-McpRequest {
    param([int]$Id, [string]$Method, [hashtable]$Params = @{})
    $body = @{ jsonrpc = '2.0'; id = $Id; method = $Method }
    if ($Params.Count -gt 0) { $body.params = $Params }
    Invoke-RestMethod -Method Post -Uri $uri -Headers $headers -ContentType 'application/json' -Body ($body | ConvertTo-Json -Depth 12)
}

$health = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -Headers $headers
if ($health.status -ne 'ok') { throw 'Health check failed.' }

$initialize = Invoke-McpRequest -Id 1 -Method 'initialize'
if ($initialize.result.serverInfo.name -ne 'windows-desktop-nanokvm-compat') {
    throw 'Unexpected MCP server identity.'
}

$tools = Invoke-McpRequest -Id 2 -Method 'tools/list'
$toolNames = @($tools.result.tools | ForEach-Object name)
if ('kvm_screenshot' -notin $toolNames -or 'kvm_actions' -notin $toolNames) {
    throw 'Required NanoKVM-compatible tools are missing.'
}

$shot = Invoke-McpRequest -Id 3 -Method 'tools/call' -Params @{
    name = 'kvm_screenshot'
    arguments = @{ width = $ScreenshotWidth; quality = $ScreenshotQuality }
}
$image = @($shot.result.content | Where-Object type -eq 'image')[0]
if (-not $image.data -or $image.mimeType -ne 'image/jpeg') {
    throw 'Screenshot response is invalid.'
}
$imageBytes = [Convert]::FromBase64String($image.data)
$savedScreenshotPath = ''
if (-not [string]::IsNullOrWhiteSpace($ScreenshotPath)) {
    $savedScreenshotPath = [IO.Path]::GetFullPath($ScreenshotPath)
    $screenshotParent = [IO.Path]::GetDirectoryName($savedScreenshotPath)
    if (-not (Test-Path -LiteralPath $screenshotParent -PathType Container)) {
        throw "Screenshot directory does not exist: $screenshotParent"
    }
    [IO.File]::WriteAllBytes($savedScreenshotPath, $imageBytes)
}

[pscustomobject]@{
    Health = $health.status
    InputEnabled = $health.input_enabled
    Server = $initialize.result.serverInfo.name
    Tools = $toolNames -join ', '
    ScreenshotBytes = $imageBytes.Length
    ScreenshotPath = $savedScreenshotPath
    Capture = "$($shot.result.meta.capture_width)x$($shot.result.meta.capture_height)"
}

# SIG # Begin signature block
# MIIHPAYJKoZIhvcNAQcCoIIHLTCCBykCAQExDzANBglghkgBZQMEAgEFADB5Bgor
# BgEEAYI3AgEEoGswaTA0BgorBgEEAYI3AgEeMCYCAwEAAAQQH8w7YFlLCE63JNLG
# KX7zUQIBAAIBAAIBAAIBAAIBADAxMA0GCWCGSAFlAwQCAQUABCDFyJ/d6ilXeEbw
# /DQxTGMYCu8nqjFqNAM+GSVw5Qt/pqCCBCQwggQgMIICiKADAgECAhArQ12eM2ka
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
# BgorBgEEAYI3AgEVMC8GCSqGSIb3DQEJBDEiBCC3Pg/1ns8OBOlQwytby1xdUzqt
# TAQLQuFKAaMso3fhETANBgkqhkiG9w0BAQEFAASCAYBNV7JipaOhKWn0B51DwhtP
# psrGnVbhyiCWMC6OYJxoF/WBjvGW6x8ETLbxVMN1p95BOGedfbxpG4a4BPQn7SE1
# TsXp1cr1ZCXjrN2+PwaX1M8UbyDSD7zjyaASUPFeiMNQHWORPYC/2tblmbSekWLQ
# hF2QryfVHx727T1CQxw1DVjI3hn0v5RBujH3YEcMQ6v2on8saIzLlGOftLuP2JWt
# 5K/1gLPsnz+9V5iBAjaR2wNzICN2U4AGhbmRPVQnwp4armA0RKlU8PyegNHu6irc
# 4YtYK5tInsGgJ2+pX1mgt0vyGL+lRy/ISyl+sR2ooyAFWL0j2HEl5OytcIKUzKjZ
# 2fnPawuScKJWV6FzND6bJOPY/8FC0DCc6eG8NIVKkD8qPQXo2QTGgIW5YfZtBETc
# v4adFs/j7uHQJlzzfHgcdGRKOapK8u5rTFMK8YJoIpzpcuqZ8cjduhTVs102lWbj
# F9CVqqE9e2MqxDtXhdCMOiwSmVbRGBNXi/9In/Zdkzc=
# SIG # End signature block
