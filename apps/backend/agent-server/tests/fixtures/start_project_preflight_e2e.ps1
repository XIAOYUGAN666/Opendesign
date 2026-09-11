$ErrorActionPreference = "Stop"

$agentProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$runRoot = Join-Path `
  ([System.IO.Path]::GetTempPath()) `
  ("opendesign-project-preflight-" + [Guid]::NewGuid().ToString("N"))
$applicationRoot = Join-Path $runRoot "application"
New-Item -ItemType Directory -Path $applicationRoot -Force | Out-Null

Copy-Item `
  -LiteralPath (Join-Path $PSScriptRoot "project_preflight_agent.py") `
  -Destination $applicationRoot
Copy-Item `
  -LiteralPath (Join-Path $PSScriptRoot "project_preflight_control_api.py") `
  -Destination $applicationRoot

$config = Get-Content `
  -LiteralPath (Join-Path $PSScriptRoot "project_preflight.langgraph.json") `
  -Raw | ConvertFrom-Json
$config.dependencies = @($agentProjectRoot)
$config | ConvertTo-Json -Depth 10 | Set-Content `
  -LiteralPath (Join-Path $applicationRoot "project_preflight.langgraph.json") `
  -Encoding utf8

$apiStdoutLog = Join-Path $PSScriptRoot ".project-preflight-api.stdout.log"
$apiStderrLog = Join-Path $PSScriptRoot ".project-preflight-api.stderr.log"
$apiProcess = Start-Process `
  -FilePath "uv" `
  -ArgumentList @(
    "run", "--project", $agentProjectRoot, "uvicorn", "project_preflight_http_app:app",
    "--host", "127.0.0.1", "--port", "8124"
  ) `
  -WorkingDirectory $PSScriptRoot `
  -WindowStyle Hidden `
  -RedirectStandardOutput $apiStdoutLog `
  -RedirectStandardError $apiStderrLog `
  -PassThru

try {
  $apiReady = $false
  $healthHeaders = @{
    Authorization = "Bearer " + ("e" * 64)
  }
  for ($attempt = 0; $attempt -lt 100; $attempt++) {
    if ($apiProcess.HasExited) {
      throw "Project preflight API fixture exited before readiness."
    }
    try {
      $health = Invoke-WebRequest `
        -Uri "http://127.0.0.1:8124/ok" `
        -Headers $healthHeaders `
        -UseBasicParsing
      if ($health.StatusCode -eq 200) {
        $apiReady = $true
        break
      }
    } catch {
      # The fixture is still starting; keep the bounded readiness probe.
    }
    Start-Sleep -Milliseconds 100
  }
  if (-not $apiReady) {
    throw "Project preflight API fixture did not become ready."
  }

  Push-Location $applicationRoot
  & uv run --project $agentProjectRoot langgraph dev `
    --config project_preflight.langgraph.json `
    --no-browser --no-reload --host 127.0.0.1 --port 8123
  $exitCode = $LASTEXITCODE
  Pop-Location
} finally {
  if ($apiProcess -and -not $apiProcess.HasExited) {
    Stop-Process -Id $apiProcess.Id -Force
  }
  if (Test-Path -LiteralPath $runRoot) {
    Remove-Item -LiteralPath $runRoot -Recurse -Force
  }
}

exit $exitCode
