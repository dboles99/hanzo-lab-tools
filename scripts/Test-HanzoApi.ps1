<#
.SYNOPSIS
  Verify Hanzo API access: list models, then one tiny enso-auto chat call.

.DESCRIPTION
  Expects HANZO_API_KEY in the environment (set it for this process only).
  Prints status, model count, the reply text and token usage only. Never prints
  the key or request headers. Saves a redacted result under reports/hanzo/.
  The chat call counts against the Free plan's daily enso-auto requests.
#>
param([switch]$ModelsOnly, [string]$Model = 'enso-auto')
$ErrorActionPreference = 'Stop'
if (-not $env:HANZO_API_KEY) { throw 'HANZO_API_KEY is not set' }
$base = 'https://api.hanzo.ai/v1'
$headers = @{ Authorization = "Bearer $($env:HANZO_API_KEY)" }
$result = [ordered]@{ checked_at = [DateTime]::UtcNow.ToString('o'); base = $base }

$models = Invoke-RestMethod -Uri "$base/models" -Headers $headers -TimeoutSec 45
$ids = @($models.data | ForEach-Object { $_.id })
$result.models_count = $ids.Count
$result.models_sample = $ids | Select-Object -First 15
Write-Host "GET /models: $($ids.Count) models"

if (-not $ModelsOnly) {
    $body = @{ model = $Model; max_tokens = 8; messages = @(@{ role = 'user'; content = 'Reply with the single word OK.' }) } | ConvertTo-Json -Depth 5
    $chat = Invoke-RestMethod -Uri "$base/chat/completions" -Method Post -Headers $headers -ContentType 'application/json' -Body $body -TimeoutSec 90
    $result.chat_model = $chat.model
    $result.chat_reply = $chat.choices[0].message.content
    $result.chat_usage = $chat.usage
    Write-Host "POST /chat/completions ($Model): model=$($chat.model) reply=[$($chat.choices[0].message.content)] tokens=$($chat.usage.total_tokens)"
}

$dir = Join-Path (Split-Path -Parent $PSScriptRoot) 'reports\hanzo'
New-Item -ItemType Directory -Path $dir -Force | Out-Null
$path = Join-Path $dir ("api-check-{0}.json" -f [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ'))
$result | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $path -Encoding UTF8
Write-Host "Saved: $path"
