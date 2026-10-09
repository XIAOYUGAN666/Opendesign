$ErrorActionPreference = "Stop"

$agentWorkspaceRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$systemTempRoot = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath())
$ownerToken = [Guid]::NewGuid().ToString("N")
$runRoot = [System.IO.Path]::GetFullPath(
  (Join-Path $systemTempRoot ("opendesign-workspace-execution-" + $ownerToken))
)
$tempPrefix = $systemTempRoot.TrimEnd([System.IO.Path]::DirectorySeparatorChar) + `
  [System.IO.Path]::DirectorySeparatorChar
if (-not $runRoot.StartsWith($tempPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
  throw "Refusing to create the browser fixture outside the system temporary directory."
}

$applicationRoot = Join-Path $runRoot "application"
$ownerMarker = Join-Path $runRoot ".opendesign-workspace-execution-owner"
$apiProcess = $null
$exitCode = 1
New-Item -ItemType Directory -Path $applicationRoot | Out-Null
Set-Content -LiteralPath $ownerMarker -Value $ownerToken -Encoding utf8NoBOM

try {
  foreach ($fixtureName in @(
    "workspace_preflight_agent.py",
    "workspace_preflight_control_api.py"
  )) {
    Copy-Item `
      -LiteralPath (Join-Path $PSScriptRoot $fixtureName) `
      -Destination $applicationRoot
  }

  $config = Get-Content `
    -LiteralPath (Join-Path $PSScriptRoot "workspace_preflight.langgraph.json") `
    -Raw | ConvertFrom-Json
  $config.dependencies = @($agentWorkspaceRoot)
  if ($env:E2E_FRONTEND_PORT) {
    $config.http.cors.allow_origins += "http://127.0.0.1:$($env:E2E_FRONTEND_PORT)"
  }
  $config | ConvertTo-Json -Depth 10 | Set-Content `
    -LiteralPath (Join-Path $applicationRoot "workspace_execution.langgraph.json") `
    -Encoding utf8NoBOM

  $apiStdoutLog = Join-Path $runRoot "api.stdout.log"
  $apiStderrLog = Join-Path $runRoot "api.stderr.log"
  $apiProcess = Start-Process `
    -FilePath "uv" `
    -ArgumentList @(
      "run", "--project", $agentWorkspaceRoot, "uvicorn", "workspace_preflight_http_app:app",
      "--host", "127.0.0.1", "--port", "8124"
    ) `
    -WorkingDirectory $PSScriptRoot `
    -WindowStyle Hidden `
    -RedirectStandardOutput $apiStdoutLog `
    -RedirectStandardError $apiStderrLog `
    -PassThru

  $apiReady = $false
  $healthHeaders = @{ Authorization = "Bearer " + ("e" * 64) }
  for ($attempt = 0; $attempt -lt 100; $attempt++) {
    if ($apiProcess.HasExited) {
      throw "Workspace execution API fixture exited before readiness."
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
      # Keep probing within the bounded startup deadline.
    }
    Start-Sleep -Milliseconds 100
  }
  if (-not $apiReady) {
    throw "Workspace execution API fixture did not become ready."
  }

  Push-Location $applicationRoot
  try {
    & uv run --project $agentWorkspaceRoot langgraph dev `
      --config workspace_execution.langgraph.json `
      --no-browser --no-reload --host 127.0.0.1 --port 8123
    $exitCode = $LASTEXITCODE
  } finally {
    Pop-Location
  }
} finally {
  if ($apiProcess -and -not $apiProcess.HasExited) {
    Stop-Process -Id $apiProcess.Id -Force
  }
  if (Test-Path -LiteralPath $runRoot) {
    $resolvedRunRoot = [System.IO.Path]::GetFullPath($runRoot)
    $markerIsValid = `
      (Test-Path -LiteralPath $ownerMarker -PathType Leaf) -and `
      ((Get-Content -LiteralPath $ownerMarker -Raw).Trim() -eq $ownerToken)
    if (
      -not $resolvedRunRoot.StartsWith(
        $tempPrefix,
        [System.StringComparison]::OrdinalIgnoreCase
      ) -or -not $markerIsValid
    ) {
      throw "Refusing to remove an unowned browser fixture directory."
    }
    Remove-Item -LiteralPath $resolvedRunRoot -Recurse -Force
  }
}

exit $exitCode
