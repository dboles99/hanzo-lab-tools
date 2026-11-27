$ErrorActionPreference = 'Stop'
$Project = Split-Path -Parent $PSScriptRoot
$Stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
$Directory = Join-Path $Project 'evidence\hanzo-catalog'
New-Item -ItemType Directory -Path $Directory -Force | Out-Null
$Response = Invoke-RestMethod -Uri 'https://api.hanzo.ai/v1/models' -Method Get -TimeoutSec 45
$Path = Join-Path $Directory "models-$Stamp.json"
$Response | ConvertTo-Json -Depth 50 | Set-Content -LiteralPath $Path -Encoding UTF8
Write-Host "Saved public model catalog: $Path"
Write-Host 'No task evidence, credential, or model inference request was sent.'

