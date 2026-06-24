$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$registryDir = Join-Path $env:APPDATA "OpenDesign\tool-registry"
$registryPath = Join-Path $registryDir "current.json"
$python = Join-Path $root ".venv\Scripts\python.exe"
$mcpProcess = $null

New-Item -ItemType Directory -Force -Path $registryDir | Out-Null

Copy-Item `
  -Path (Join-Path $root "packages\tool-contracts\examples\tool-registry.current.json") `
  -Destination $registryPath `
  -Force

Write-Host "Registry snapshot:" $registryPath

try {
  Push-Location (Join-Path $root "packages\mcp-servers\dlubal-rfem")
  $env:OPENDESIGN_RFEM_MCP_PORT = "8765"
  $mcpProcess = Start-Process -FilePath $python -ArgumentList "server.py" -WindowStyle Hidden -PassThru
  Start-Sleep -Seconds 3
  if ($mcpProcess.HasExited) {
    throw "RFEM MCP server exited early with code $($mcpProcess.ExitCode)"
  }
  Pop-Location

  Push-Location (Join-Path $root "apps\agent-server")
  $env:OPENDESIGN_TOOL_REGISTRY_PATH = $registryPath
  & $python -c "from app.tool_registry.reader import read_tool_registry; r=read_tool_registry(); print(r.revision, len(r.tools))"
  uv run python -m pytest tests/integration/test_hitl_resume.py -q
  Pop-Location

  Push-Location (Join-Path $root "apps\desktop-host")
  npm test -- src/test/toolRegistry.test.ts src/test/GovernanceApprovalPanel.test.tsx src/test/hitlReconnect.test.tsx src/test/langGraphThreadList.test.ts
  npm run build
  Pop-Location

  Push-Location (Join-Path $root "apps\desktop-host\src-tauri")
  cargo test --test tool_registry_store_tests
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
