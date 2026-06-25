$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$capabilityDir = Join-Path $env:APPDATA "OpenDesign\capability-registry"
$capabilityPath = Join-Path $capabilityDir "current.json"
$runtimeDir = Join-Path $env:APPDATA "OpenDesign\tool-runtime-state"
$runtimePath = Join-Path $runtimeDir "current.json"
$runDir = Join-Path $root ".run"
$historyDir = Join-Path $runDir "tool-history"
$historyPath = Join-Path $historyDir "recent.json"
$rfemEnvPath = Join-Path $runDir "smoke-core.env"
$agentPython = Join-Path $root ".venvs\agent-server\Scripts\python.exe"
$rfemPython = Join-Path $root ".venvs\dlubal-rfem-mcp\Scripts\python.exe"
$mcpProcess = $null

foreach ($python in @($agentPython, $rfemPython)) {
  if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw "Python runtime not found: $python. Run .\scripts\sync-python-environments.ps1 first."
  }
}

New-Item -ItemType Directory -Force -Path $capabilityDir | Out-Null
New-Item -ItemType Directory -Force -Path $runtimeDir | Out-Null
New-Item -ItemType Directory -Force -Path $runDir, $historyDir | Out-Null

$rfemEnvContent = @(
  "DLUBAL_RFEM_API_KEY=smoke-key",
  "DLUBAL_RFEM_API_KEY_NAME=smoke",
  "DLUBAL_RFEM_API_URL=localhost",
  "DLUBAL_RFEM_HISTORY_LIMIT=100",
  "OPENDESIGN_TOOL_HISTORY_PATH=$historyPath"
) -join [Environment]::NewLine
[System.IO.File]::WriteAllText(
  $rfemEnvPath,
  $rfemEnvContent,
  [System.Text.UTF8Encoding]::new($false)
)

Copy-Item `
  -Path (Join-Path $root "packages\tool-contracts\examples\capability-registry.example.json") `
  -Destination $capabilityPath `
  -Force

Copy-Item `
  -Path (Join-Path $root "packages\tool-contracts\examples\tool-runtime-state.example.json") `
  -Destination $runtimePath `
  -Force

Write-Host "Capability registry:" $capabilityPath
Write-Host "Tool runtime state:" $runtimePath

try {
  Push-Location (Join-Path $root "packages\mcp-servers\dlubal-rfem")
  $env:OPENDESIGN_RFEM_MCP_PORT = "8765"
  $env:OPENDESIGN_ENV_FILE = $rfemEnvPath
  $mcpProcess = Start-Process -FilePath $rfemPython -ArgumentList "server.py" -WindowStyle Hidden -PassThru
  Start-Sleep -Seconds 3
  if ($mcpProcess.HasExited) {
    throw "RFEM MCP server exited early with code $($mcpProcess.ExitCode)"
  }
  Pop-Location

  Push-Location (Join-Path $root "apps\agent-server")
  $env:OPENDESIGN_CAPABILITY_REGISTRY_PATH = $capabilityPath
  $env:OPENDESIGN_TOOL_RUNTIME_STATE_PATH = $runtimePath
  & $agentPython -c "from app.capability_runtime.reader import read_capability_registry; from app.tool_runtime.reader import read_tool_runtime_state; c=read_capability_registry(); r=read_tool_runtime_state(); print(len(c.capabilities), r.revision, len(r.tools))"
  uv run python -m pytest tests/integration/test_hitl_resume.py -q
  Pop-Location

  Push-Location (Join-Path $root "apps\desktop-host")
  npm test -- src/test/toolRuntimeState.test.ts src/test/GovernanceApprovalPanel.test.tsx src/test/hitlReconnect.test.tsx src/test/langGraphThreadList.test.ts
  npm run build
  Pop-Location

  Push-Location (Join-Path $root "apps\desktop-host\src-tauri")
  cargo test --test tool_runtime_state_store_tests
  cargo check
  Pop-Location

  Write-Host "Core loop smoke checks completed."
}
finally {
  while ((Get-Location).Path -ne $root) {
    Pop-Location
  }
  if ($mcpProcess -and -not $mcpProcess.HasExited) {
    Stop-Process -Id $mcpProcess.Id -Force
  }
}
