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

function Assert-NoLegacyMainline {
  $patterns = @(
    ("capability-" + "registry"),
    ("tool-" + "runtime-state"),
    ("workflow-" + "profile"),
    ("harness-" + "policy"),
    ("software" + "_read"),
    ("software" + "_write"),
    ("software" + "_execute"),
    ("software" + "_export"),
    ("workspace" + "_file"),
    "create_governance_graph",
    "get_capability_registry",
    "get_tool_runtime_state",
    "set_runtime_tool_enabled",
    "install_provider",
    "start_provider",
    "stop_provider",
    "refresh_provider_health",
    "ProviderRuntimeAdapter",
    "provider_runtime"
  )
  $paths = @(
    "apps\agent-server",
    "apps\desktop-host\src",
    "apps\desktop-host\src-tauri\src",
    "apps\desktop-host\src-tauri\tests",
    "packages\tool-contracts",
    "scripts"
  )
  $files = foreach ($path in $paths) {
    Get-ChildItem -Path (Join-Path $root $path) -Recurse -File
  }
  $scriptPath = $PSCommandPath
  $matches = $files |
    Where-Object {
      $_.FullName -ne $scriptPath -and
      $_.FullName -notmatch "\\(__pycache__|\.pytest_cache|node_modules|dist|target)\\"
    } |
    Select-String -Pattern $patterns
  if ($matches) {
    $matches | ForEach-Object {
      Write-Host "$($_.Path):$($_.LineNumber): $($_.Line)"
    }
    throw "Legacy mainline references remain in source."
  }
}

New-Item -ItemType Directory -Force -Path $pytestTmp | Out-Null
$env:UV_CACHE_DIR = $uvCache
$env:TMP = $pytestTmp
$env:TEMP = $pytestTmp
$env:PYTEST_DEBUG_TEMPROOT = $pytestTmp
$env:PYTEST_ADDOPTS = "-p no:cacheprovider"

Invoke-Step "contracts" {
  Push-Location (Join-Path $root "packages\tool-contracts")
  try {
    uv run python -m pytest -q
  }
  finally {
    Pop-Location
  }
}

Invoke-Step "agent-server" {
  Push-Location (Join-Path $root "apps\agent-server")
  try {
    uv run python -m pytest -q
  }
  finally {
    Pop-Location
  }
}

Invoke-Step "desktop react" {
  Push-Location (Join-Path $root "apps\desktop-host")
  try {
    npm test
    npm run build
  }
  finally {
    Pop-Location
  }
}

Invoke-Step "tauri" {
  Push-Location (Join-Path $root "apps\desktop-host\src-tauri")
  try {
    cargo test
    cargo check
  }
  finally {
    Pop-Location
  }
}

Invoke-Step "legacy mainline scan" {
  Assert-NoLegacyMainline
}

Write-Host ""
Write-Host "Mainline local smoke checks completed."
