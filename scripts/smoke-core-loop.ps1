$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$pytestTmp = Join-Path $root ".run\pytest-tmp"
$uvCache = Join-Path $root ".uv-cache"

function Invoke-Step {
  param(
    [Parameter(Mandatory = $true)]
    [string] $Name,
    [Parameter(Mandatory = $true)]
    [scriptblock] $Script
  )

  Write-Host ""
  Write-Host "==> $Name"
  & $Script
}

New-Item -ItemType Directory -Force -Path $pytestTmp | Out-Null
$env:UV_CACHE_DIR = $uvCache
$env:TMP = $pytestTmp
$env:TEMP = $pytestTmp
$env:PYTEST_DEBUG_TEMPROOT = $pytestTmp
$env:PYTEST_ADDOPTS = "-p no:cacheprovider"

Invoke-Step "contracts schema gate" {
  Push-Location (Join-Path $root "packages\tool-contracts")
  try {
    uv run python -m pytest tests/test_schemas.py -q
  }
  finally {
    Pop-Location
  }
}

Invoke-Step "agent mainline gate" {
  Push-Location (Join-Path $root "apps\agent-server")
  try {
    uv run python -m pytest tests/agent/mainline tests/test_langgraph_config.py -q
  }
  finally {
    Pop-Location
  }
}

Invoke-Step "desktop frontend gate" {
  Push-Location (Join-Path $root "apps\desktop-host")
  try {
    npm test -- commands.test.ts legacyFrontendRemoved.test.ts
  }
  finally {
    Pop-Location
  }
}

Invoke-Step "desktop tauri gate" {
  Push-Location (Join-Path $root "apps\desktop-host\src-tauri")
  try {
    cargo test --test mcp_command_tests
    cargo test --test mcp_server_runtime_tests
    cargo test --test legacy_desktop_surface_removed_tests
  }
  finally {
    Pop-Location
  }
}

Write-Host ""
Write-Host "Core loop smoke checks completed."
