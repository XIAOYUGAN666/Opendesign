$ErrorActionPreference = "Stop"

$repositoryRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$checker = Join-Path $repositoryRoot "scripts\check-docs.ps1"
$temporaryRoots = [System.Collections.Generic.List[string]]::new()
$passedCases = 0

function Assert-Equal {
  param([object] $Actual, [object] $Expected, [string] $Message)
  if ($Actual -ne $Expected) {
    throw "$Message Expected '$Expected', got '$Actual'."
  }
}

function Assert-Contains {
  param([string] $Actual, [string] $Expected, [string] $Message)
  if (-not $Actual.Contains($Expected)) {
    throw "$Message Expected output to contain '$Expected'. Output: $Actual"
  }
}

function Assert-NotContains {
  param([string] $Actual, [string] $Expected, [string] $Message)
  if ($Actual.Contains($Expected)) {
    throw "$Message Expected output not to contain '$Expected'. Output: $Actual"
  }
}

function Invoke-Checker {
  param([string] $FixtureRoot)
  $output = & pwsh -NoProfile -File $checker -RepositoryRoot $FixtureRoot 2>&1 | Out-String
  [pscustomobject]@{ ExitCode = $LASTEXITCODE; Output = $output }
}

$requiredDocuments = @(
  "README.md", "AGENTS.md", "docs/README.md", "docs/product.md", "docs/status.md", "docs/roadmap.md", "docs/CHANGELOG.md", "docs/governance.md",
  "docs/architecture/overview.md",
  "docs/architecture/plugin-delivery.md", "docs/architecture/target-architecture.md", "docs/architecture/target-api-server.md", "docs/architecture/adr/README.md",
  "docs/architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md",
  "docs/architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md",
  "docs/architecture/adr/0003-project-workspace-api-ownership.md",
  "docs/architecture/adr/0004-use-project-scoped-e2b-sandboxes.md",
  "docs/architecture/adr/0005-use-workspace-snapshots-and-changesets.md",
  "docs/architecture/adr/0006-use-an-application-global-permission-profile.md",
  "docs/architecture/adr/0007-use-scoped-local-api-principals.md",
  "docs/architecture/adr/0008-use-operator-managed-postgresql-for-phase-1.md",
  "docs/architecture/adr/0009-enforce-project-bound-thread-metadata.md",
  "docs/architecture/adr/0010-use-bounded-workspace-sync-and-offline-e2b-runs.md",
  "docs/architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md",
  "docs/architecture/adr/0012-gate-model-tools-with-action-bound-permits.md",
  "docs/architecture/adr/0013-use-tauri-hosted-plugin-runtime.md",
  "docs/architecture/adr/0014-use-managed-rhino-bridge-and-yak-lifecycle.md",
  "docs/architecture/adr/0015-use-thread-scoped-execution-environments.md",
  "docs/architecture/adr/0016-use-local-chat-attachments.md",
  "docs/architecture/adr/0017-use-scoped-native-agent-http.md",
  "docs/architecture/adr/0018-use-gated-model-independent-web-tools.md",
  "docs/development/setup.md", "docs/development/testing.md", "docs/development/troubleshooting.md", "apps/desktop/AGENTS.md", "apps/desktop/README.md", "apps/desktop/src/AGENTS.md", "apps/desktop/src-tauri/AGENTS.md",
  "apps/desktop/docs/README.md", "apps/desktop/docs/architecture.md", "apps/desktop/docs/design-system.md", "apps/desktop/docs/design-system-foundations.md", "apps/desktop/docs/design-system-components.md", "apps/desktop/docs/frontend-engineering.md", "apps/desktop/docs/tauri-engineering.md", "apps/backend/AGENTS.md", "apps/backend/memories/AGENTS.md",
  "docs/architecture/adr/0019-use-agent-owned-plugin-runtime.md",
  "docs/architecture/adr/0020-use-one-python-backend-with-two-processes.md",
  "apps/backend/docs/README.md", "apps/backend/docs/api.md", "apps/backend/docs/agent.md", "apps/backend/src/agent/graphs/README.md"
)

function New-ValidFixture {
  $fixtureRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("docs-check-" + [guid]::NewGuid().ToString())
  $temporaryRoots.Add($fixtureRoot)
  New-Item -ItemType Directory -Path $fixtureRoot | Out-Null

  foreach ($document in $requiredDocuments) {
    $path = Join-Path $fixtureRoot $document
    New-Item -ItemType Directory -Path (Split-Path -Parent $path) -Force | Out-Null
    Set-Content -LiteralPath $path -Value "# $document" -NoNewline
  }

  Set-Content -LiteralPath (Join-Path $fixtureRoot "docs/status.md") -Value @(
    "已实现并接通", "已实现但未接通", "部分实现", "未实现"
  )

  $portableLinks = foreach ($document in $requiredDocuments | Where-Object { $_ -notmatch '.+/AGENTS\.md$' }) {
    $from = [Uri]((Join-Path $fixtureRoot "docs/README.md").Replace('\', '/'))
    $to = [Uri]((Join-Path $fixtureRoot $document).Replace('\', '/'))
    "[$document]($($from.MakeRelativeUri($to).ToString()))"
  }
  Set-Content -LiteralPath (Join-Path $fixtureRoot "docs/README.md") -Value $portableLinks

  $agents = $requiredDocuments | Where-Object { $_ -match '(^|/)AGENTS\.md$' }
  Set-Content -LiteralPath (Join-Path $fixtureRoot "AGENTS.md") -Value ($agents -join "`n")
  & git -C $fixtureRoot init --quiet
  & git -C $fixtureRoot add --all
  return [System.IO.Path]::GetFullPath($fixtureRoot)
}

function Test-Case {
  param([string] $Name, [scriptblock] $Action)
  & $Action
  $script:passedCases++
  Write-Host "PASS: $Name"
}

try {
  Test-Case "valid fixture" {
    $result = Invoke-Checker (New-ValidFixture)
    Assert-Equal $result.ExitCode 0 "Valid fixture exit code."
    Assert-Contains $result.Output "Documentation checks passed." "Valid fixture output."
    Assert-NotContains $result.Output "frontend-target-architecture.md" "Deleted document output."
  }
  Test-Case "broken local link" {
    $root = New-ValidFixture; Add-Content (Join-Path $root "docs/product.md") "[missing](missing.md)"
    $result = Invoke-Checker $root; Assert-Equal $result.ExitCode 1 "Broken link exit code."; Assert-Contains $result.Output "broken local link" "Broken link output."
  }
  Test-Case "plugin architecture is required" {
    $root = New-ValidFixture
    Remove-Item -LiteralPath (Join-Path $root "docs/architecture/plugin-delivery.md")
    $result = Invoke-Checker $root
    Assert-Equal $result.ExitCode 1 "Missing plugin architecture exit code."
    Assert-Contains $result.Output "required document missing: docs/architecture/plugin-delivery.md" "Missing plugin architecture output."
  }
  Test-Case "plugin permanent documentation is governed" {
    $root = New-ValidFixture
    Set-Content -LiteralPath (Join-Path $root "docs/architecture/plugin-unregistered.md") -Value "# Unregistered"
    $result = Invoke-Checker $root
    Assert-Equal $result.ExitCode 1 "Unregistered plugin document exit code."
    Assert-Contains $result.Output "unregistered permanent document: docs/architecture/plugin-unregistered.md" "Unregistered plugin document output."
  }
  Test-Case "non-portable file URI" {
    $root = New-ValidFixture; Add-Content (Join-Path $root "docs/product.md") "[private](file:///D:/private/doc.md)"
    $result = Invoke-Checker $root; Assert-Equal $result.ExitCode 1 "File URI exit code."; Assert-Contains $result.Output "non-portable local path" "File URI output."
  }
  Test-Case "tracked graphify output" {
    $root = New-ValidFixture; New-Item -ItemType Directory -Path (Join-Path $root "graphify-out") | Out-Null; Set-Content (Join-Path $root "graphify-out/graph.json") "{}"; & git -C $root add -f -- graphify-out/graph.json
    $result = Invoke-Checker $root; Assert-Equal $result.ExitCode 1 "Graphify exit code."; Assert-Contains $result.Output "tracked graphify output" "Graphify output."
  }
  Test-Case "AGENTS instruction chain budget" {
    $root = New-ValidFixture; Set-Content -LiteralPath (Join-Path $root "AGENTS.md") -Value ("x" * 33000) -NoNewline
    $result = Invoke-Checker $root; Assert-Equal $result.ExitCode 1 "AGENTS budget exit code."; Assert-Contains $result.Output "AGENTS instruction chain" "AGENTS budget output."
  }
  Test-Case "nested AGENTS instruction chain budget" {
    $root = New-ValidFixture; Set-Content -LiteralPath (Join-Path $root "apps/desktop/src/AGENTS.md") -Value ("x" * 33000) -NoNewline
    $result = Invoke-Checker $root; Assert-Equal $result.ExitCode 1 "Nested AGENTS budget exit code."; Assert-Contains $result.Output "AGENTS.md + apps/desktop/AGENTS.md + apps/desktop/src/AGENTS.md" "Nested AGENTS budget output."
  }
  Test-Case "forbidden documentation directory" {
    $root = New-ValidFixture; New-Item -ItemType Directory -Path (Join-Path $root "docs/_archive") | Out-Null; Set-Content (Join-Path $root "docs/_archive/README.md") "old"
    $result = Invoke-Checker $root; Assert-Equal $result.ExitCode 1 "Forbidden directory exit code."; Assert-Contains $result.Output "forbidden documentation directory" "Forbidden directory output."
  }
  Test-Case "required document missing" {
    $root = New-ValidFixture; Remove-Item -LiteralPath (Join-Path $root "docs/product.md")
    $result = Invoke-Checker $root; Assert-Equal $result.ExitCode 1 "Missing document exit code."; Assert-Contains $result.Output "required document missing" "Missing document output."
  }
  Test-Case "scoped local API principal ADR is a required document" {
    $checkerSource = Get-Content -Raw -LiteralPath $checker
    Assert-Contains $checkerSource "docs/architecture/adr/0007-use-scoped-local-api-principals.md" "ADR 0007 registration."
  }
  Test-Case "operator-managed PostgreSQL ADR is a required document" {
    $checkerSource = Get-Content -Raw -LiteralPath $checker
    Assert-Contains $checkerSource "docs/architecture/adr/0008-use-operator-managed-postgresql-for-phase-1.md" "ADR 0008 registration."
  }

  Test-Case "project-bound Thread ADR is a required document" {
    $checkerSource = Get-Content -Raw -LiteralPath $checker
    Assert-Contains $checkerSource "docs/architecture/adr/0009-enforce-project-bound-thread-metadata.md" "ADR 0009 registration."
  }
  Test-Case "bounded Workspace sync ADR is a required document" {
    $checkerSource = Get-Content -Raw -LiteralPath $checker
    Assert-Contains $checkerSource "docs/architecture/adr/0010-use-bounded-workspace-sync-and-offline-e2b-runs.md" "ADR 0010 registration."
  }
  Test-Case "Qdrant knowledge index ADR is a required document" {
    $checkerSource = Get-Content -Raw -LiteralPath $checker
    Assert-Contains $checkerSource "docs/architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md" "ADR 0011 registration."
  }
  Test-Case "action-bound permit ADR is a required document" {
    $checkerSource = Get-Content -Raw -LiteralPath $checker
    Assert-Contains $checkerSource "docs/architecture/adr/0012-gate-model-tools-with-action-bound-permits.md" "ADR 0012 registration."
  }
  Test-Case "long document warning" {
    $root = New-ValidFixture; Set-Content -LiteralPath (Join-Path $root "docs/product.md") -Value (1..301 | ForEach-Object { "line $_" })
    $result = Invoke-Checker $root; Assert-Equal $result.ExitCode 0 "Long document exit code."; Assert-Contains $result.Output "WARNING: review long document" "Long document output."
  }
  Test-Case "unregistered permanent document" {
    $root = New-ValidFixture; Set-Content -LiteralPath (Join-Path $root "docs/unregistered.md") -Value "# Unregistered"
    $result = Invoke-Checker $root; Assert-Equal $result.ExitCode 1 "Unregistered document exit code."; Assert-Contains $result.Output "unregistered permanent document" "Unregistered document output."
  }
  $legacyGuidanceCases = @(
    @{ Label = "obsolete Desktop target document"; Path = "apps/desktop/README.md"; Content = "frontend-target-architecture.md" },
    @{ Label = "obsolete Desktop server directory"; Path = "apps/desktop/README.md"; Content = "src/lib/agent-server" },
    @{ Label = "obsolete Desktop private directory"; Path = "apps/desktop/README.md"; Content = "src/app/_workbench/page.tsx" },
    @{ Label = "obsolete Desktop public location"; Path = "apps/desktop/README.md"; Content = "src/public" },
    @{ Label = "obsolete Desktop dependency direction"; Path = "apps/desktop/README.md"; Content = "app -> features -> shared" },
    @{ Label = "obsolete Desktop shell abstraction"; Path = "apps/desktop/README.md"; Content = "AppShell" },
    @{ Label = "obsolete Desktop fixture name"; Path = "apps/desktop/README.md"; Content = "workbench-mvp.spec.ts" },
    @{ Label = "obsolete Desktop framework guidance"; Path = "apps/desktop/README.md"; Content = "Vite" }
  )
  foreach ($legacyCase in $legacyGuidanceCases) {
    Test-Case "obsolete guidance: $($legacyCase.Label)" {
      $root = New-ValidFixture
      Add-Content -LiteralPath (Join-Path $root $legacyCase.Path) -Value "`n$($legacyCase.Content)"
      & git -C $root add --all
      $result = Invoke-Checker $root
      Assert-Equal $result.ExitCode 1 "Obsolete guidance exit code."
      Assert-Contains $result.Output "obsolete Desktop guidance: $($legacyCase.Label)" "Obsolete guidance output."
    }
  }
  Test-Case "historical changelog terms are excluded" {
    $root = New-ValidFixture
    Set-Content -LiteralPath (Join-Path $root "docs/CHANGELOG.md") -Value "Past migration: Vite used src/features and AppShell."
    & git -C $root add --all
    $result = Invoke-Checker $root
    Assert-Equal $result.ExitCode 0 "Historical changelog exit code."
    Assert-NotContains $result.Output "obsolete Desktop guidance" "Historical changelog output."
  }
  Test-Case "superpowers migration comparisons are excluded" {
    $root = New-ValidFixture
    $specPath = Join-Path $root "docs/superpowers/specs/example.md"
    New-Item -ItemType Directory -Path (Split-Path -Parent $specPath) -Force | Out-Null
    Set-Content -LiteralPath $specPath -Value "Migration notes compare Vite and src/features with the AppShell."
    & git -C $root add --all
    $result = Invoke-Checker $root
    Assert-Equal $result.ExitCode 0 "Superpowers comparison exit code."
    Assert-NotContains $result.Output "obsolete Desktop guidance" "Superpowers comparison output."
  }
  Write-Host "All $passedCases passed cases."
}
finally {
  $tempPath = [System.IO.Path]::GetTempPath()
  foreach ($temporaryRoot in $temporaryRoots) {
    $resolved = [System.IO.Path]::GetFullPath($temporaryRoot)
    if ($resolved.StartsWith($tempPath, [System.StringComparison]::OrdinalIgnoreCase) -and (Test-Path -LiteralPath $resolved)) {
      Remove-Item -Recurse -Force -LiteralPath $resolved
    }
  }
}
