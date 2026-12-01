param([switch]$KnowledgeFixture, [switch]$TaskEndFixture, [switch]$UserInputFixture)

$ErrorActionPreference = "Stop"
if (@($KnowledgeFixture, $TaskEndFixture, $UserInputFixture | Where-Object { $_ }).Count -gt 1) {
  throw "Choose one browser fixture."
}

$agentWorkspaceRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$runRoot = Join-Path `
  ([System.IO.Path]::GetTempPath()) `
  ("opendesign-workspace-preflight-" + [Guid]::NewGuid().ToString("N"))
$applicationRoot = Join-Path $runRoot "application"
New-Item -ItemType Directory -Path $applicationRoot -Force | Out-Null

Copy-Item `
  -LiteralPath (Join-Path $PSScriptRoot "workspace_preflight_agent.py") `
  -Destination $applicationRoot
Copy-Item `
  -LiteralPath (Join-Path $PSScriptRoot "workspace_preflight_control_api.py") `
  -Destination $applicationRoot
if ($KnowledgeFixture) {
  Copy-Item `
    -LiteralPath (Join-Path $PSScriptRoot "knowledge_subagent_agent.py") `
    -Destination $applicationRoot
}
if ($TaskEndFixture) {
  Copy-Item `
    -LiteralPath (Join-Path $PSScriptRoot "task_end_browser_agent.py") `
    -Destination $applicationRoot
}

$config = Get-Content `
  -LiteralPath (Join-Path $PSScriptRoot "workspace_preflight.langgraph.json") `
  -Raw | ConvertFrom-Json
$config.dependencies = @($agentWorkspaceRoot)
if ($env:E2E_FRONTEND_PORT) {
  $config.http.cors.allow_origins += "http://127.0.0.1:$($env:E2E_FRONTEND_PORT)"
}
if ($KnowledgeFixture) {
  $config.graphs.agent = "./knowledge_subagent_agent.py:server_agent"
}
if ($TaskEndFixture) {
  $config.graphs.agent = "./task_end_browser_agent.py:agent"
  $config.http.app = "./task_end_browser_agent.py:app"
  $config.auth.path = "./task_end_browser_agent.py:auth"
  $env:PHASE0_UI_TOKEN = "e2e-development-access-token"
  $env:PHASE0_INTERNAL_TOKEN = "task-end-test-runtime-token"
  $env:PHASE0_CONTROL_TOKEN = "task-end-test-control-token"
  $env:PHASE0_AGENT_SERVER_URL = "http://127.0.0.1:8123"
  $env:AGENT_SERVER_URL = "http://127.0.0.1:8123"
  $env:AGENT_SERVER_UI_TOKEN = $env:PHASE0_UI_TOKEN
  $env:AGENT_SERVER_STATE_DIR = Join-Path $runRoot "state"
  $env:E2B_API_KEY = ""
  $env:LANGSMITH_API_KEY = ""
}
if ($UserInputFixture) {
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot "user_input_agent.py") -Destination $applicationRoot
  $config.graphs.agent = "./user_input_agent.py:agent"
  $config.http.app = "./user_input_agent.py:app"
  $env:AGENT_SERVER_UI_TOKEN = "e2e-development-access-token"
}
$config | ConvertTo-Json -Depth 10 | Set-Content `
  -LiteralPath (Join-Path $applicationRoot "workspace_preflight.langgraph.json") `
  -Encoding utf8

$apiStdoutLog = Join-Path $PSScriptRoot ".workspace-preflight-api.stdout.log"
$apiStderrLog = Join-Path $PSScriptRoot ".workspace-preflight-api.stderr.log"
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

try {
  $apiReady = $false
  $healthHeaders = @{
    Authorization = "Bearer " + ("e" * 64)
  }
  for ($attempt = 0; $attempt -lt 100; $attempt++) {
    if ($apiProcess.HasExited) {
      throw "Workspace preflight API fixture exited before readiness."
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
    throw "Workspace preflight API fixture did not become ready."
  }

  Push-Location $applicationRoot
  & uv run --project $agentWorkspaceRoot langgraph dev `
    --config workspace_preflight.langgraph.json `
    --no-browser --no-reload --host 127.0.0.1 --port 8123
  $exitCode = $LASTEXITCODE
  Pop-Location
} finally {
  if ($apiProcess -and -not $apiProcess.HasExited) {
    Stop-Process -Id $apiProcess.Id -Force
  }
  if (Test-Path -LiteralPath $runRoot) {
    $temporaryParent = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath()).TrimEnd('\', '/')
    $resolvedRunRoot = [System.IO.Path]::GetFullPath($runRoot)
    if (-not $resolvedRunRoot.StartsWith($temporaryParent + [System.IO.Path]::DirectorySeparatorChar, [System.StringComparison]::OrdinalIgnoreCase) -or
        -not ([System.IO.Path]::GetFileName($resolvedRunRoot) -match '^opendesign-workspace-preflight-[0-9a-f]{32}$')) {
      throw "Refusing to remove an unexpected fixture directory."
    }
    Remove-Item -LiteralPath $runRoot -Recurse -Force
  }
}

exit $exitCode
