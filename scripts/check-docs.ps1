param(
  [Parameter()]
  [string] $RepositoryRoot = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Stop"
$root = [System.IO.Path]::GetFullPath($RepositoryRoot)
$violations = [System.Collections.Generic.List[string]]::new()

$requiredDocuments = @(
  "README.md",
  "AGENTS.md",
  "docs/README.md",
  "docs/product.md",
  "docs/status.md",
  "docs/roadmap.md",
  "docs/CHANGELOG.md",
  "docs/governance.md",
  "docs/architecture/overview.md",
  "docs/architecture/plugin-delivery.md",
  "docs/architecture/target-architecture.md",
  "docs/architecture/target-api-server.md",
  "docs/architecture/adr/README.md",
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
  "docs/architecture/adr/0019-use-agent-owned-plugin-runtime.md",
  "docs/architecture/adr/0020-use-one-python-backend-with-two-processes.md",
  "docs/development/setup.md",
  "docs/development/testing.md",
  "docs/development/troubleshooting.md",
  "apps/desktop/AGENTS.md",
  "apps/desktop/README.md",
  "apps/desktop/src/AGENTS.md",
  "apps/desktop/src-tauri/AGENTS.md",
  "apps/desktop/docs/README.md",
  "apps/desktop/docs/architecture.md",
  "apps/desktop/docs/design-system.md",
  "apps/desktop/docs/design-system-foundations.md",
  "apps/desktop/docs/design-system-components.md",
  "apps/desktop/docs/frontend-engineering.md",
  "apps/desktop/docs/tauri-engineering.md",
  "apps/backend/AGENTS.md",
  "apps/backend/memories/AGENTS.md",

  "apps/backend/docs/README.md", "apps/backend/docs/api.md",
  "apps/backend/docs/agent.md",
  "apps/backend/src/agent/graphs/README.md"
)

function Get-RepositoryPath {
  param([string] $Path)
  return $Path.Replace('\', '/').TrimStart('./')
}

function Add-Violation {
  param([string] $Message)
  $violations.Add($Message)
}

$obsoleteDesktopGuidancePatterns = [ordered]@{
  'obsolete Desktop target document' = 'frontend-target-architecture\.md'
  'obsolete Desktop server directory' = '(?:src[/\\])?lib[/\\](?:api-server|agent-server)\b|src[/\\](?:api_server|agent_server)\b'
  'obsolete Desktop private directory' = '(^|[/\\])_(private|bootstrap|providers|shell|workbench)([/\\]|$)'
  'obsolete Desktop public location' = 'src[/\\]public|src/public'
  'obsolete Desktop dependency direction' = 'app\s*(?:→|->)\s*features\s*(?:→|->)\s*shared'
  'obsolete Desktop shell abstraction' = '\b(DesktopClientRoot|AppProviders|AppShell|ArtifactPane|ArtifactViewport)\b'
  'obsolete Desktop fixture name' = '\b(start_workbench_e2e\.ps1|workbench\.langgraph\.json|workbench_deterministic_agent\.py|test_workbench_persistence\.py|workbench-mvp\.spec\.ts)\b'
  'obsolete Desktop framework guidance' = '\b(Vite|Vitest|React Router)\b|\bVITE_[A-Z0-9_]+\b|vite\.config\.'
}

function Get-TrackedDesktopGuidanceFiles {
  $files = [System.Collections.Generic.List[string]]::new()
  if (-not (Test-Path -LiteralPath (Join-Path $root '.git'))) {
    return $files
  }

  $tracked = & git -C $root ls-files --cached 2>$null
  if ($LASTEXITCODE -ne 0) {
    return $files
  }

  foreach ($file in $tracked) {
    $normalized = Get-RepositoryPath $file
    $isGuidanceFile =
      $normalized -match '^(?:README[^/]*\.md|AGENTS\.md)$' -or
      $normalized -match '^docs/.+\.md$' -or
      $normalized -match '^apps/.+\.md$' -or
      $normalized -match '^apps/desktop/src/.+\.(?:ts|tsx)$' -or
      $normalized -match '^apps/desktop/tests/.+\.(?:ts|tsx)$' -or
      $normalized -match '^apps/desktop/[^/]+\.(?:js|mjs|ts|json)$' -or
      $normalized -match '^apps/backend/tests/.+\.(?:py|json|ps1)$' -or
      $normalized -match '^scripts/.+\.(?:ps1|md)$'
    if (-not $isGuidanceFile) {
      continue
    }
    if ($normalized -eq 'docs/CHANGELOG.md' -or
        $normalized -like 'docs/superpowers/*' -or
        $normalized -eq 'scripts/check-docs.ps1' -or
        $normalized -eq 'scripts/tests/check-docs.ps1') {
      continue
    }
    if (Test-Path -LiteralPath (Join-Path $root $normalized) -PathType Leaf) {
      $files.Add($normalized)
    }
  }

  return $files | Sort-Object -Unique
}

function Test-PathWithinRoot {
  param([string] $Path)
  $fullPath = [System.IO.Path]::GetFullPath($Path)
  $rootWithSeparator = $root.TrimEnd([System.IO.Path]::DirectorySeparatorChar, [System.IO.Path]::AltDirectorySeparatorChar) + [System.IO.Path]::DirectorySeparatorChar
  return $fullPath.StartsWith($rootWithSeparator, [System.StringComparison]::OrdinalIgnoreCase) -or $fullPath -eq $root
}

foreach ($document in $requiredDocuments) {
  if (-not (Test-Path -LiteralPath (Join-Path $root $document) -PathType Leaf)) {
    Add-Violation "required document missing: $document"
  }
}

foreach ($directory in @("docs/_archive", "docs/templates")) {
  if (Test-Path -LiteralPath (Join-Path $root $directory)) {
    Add-Violation "forbidden documentation directory: $directory"
  }
}

foreach ($document in Get-TrackedDesktopGuidanceFiles) {
  $content = Get-Content -LiteralPath (Join-Path $root $document) -Raw
  foreach ($pattern in $obsoleteDesktopGuidancePatterns.GetEnumerator()) {
    if ($content -match $pattern.Value) {
      Add-Violation "obsolete Desktop guidance: $($pattern.Key): $document"
    }
  }
}

$governedDirectories = @(
  "docs",
  "apps/desktop/docs",
  "apps/backend/docs"
)
$explicitNearCodeReadmes = @(
  "apps/backend/src/agent/graphs/README.md"
)
$discoveredDocuments = [System.Collections.Generic.List[string]]::new()
foreach ($directory in $governedDirectories) {
  $directoryPath = Join-Path $root $directory
  if (Test-Path -LiteralPath $directoryPath -PathType Container) {
    Get-ChildItem -LiteralPath $directoryPath -Filter '*.md' -File -Recurse | ForEach-Object {
      $relativePath = Get-RepositoryPath $_.FullName.Substring($root.Length)
      if ($relativePath -notlike 'docs/superpowers/*') {
        $discoveredDocuments.Add($relativePath)
      }
    }
  }
}
foreach ($document in $explicitNearCodeReadmes) {
  if (Test-Path -LiteralPath (Join-Path $root $document) -PathType Leaf) {
    $discoveredDocuments.Add($document)
  }
}
foreach ($document in $discoveredDocuments | Sort-Object -Unique) {
  if ($requiredDocuments -notcontains $document) {
    Add-Violation "unregistered permanent document: $document"
  }
}

$statusLabels = @("已实现并接通", "已实现但未接通", "部分实现", "未实现")
$statusPath = Join-Path $root "docs/status.md"
if (Test-Path -LiteralPath $statusPath -PathType Leaf) {
  $statusContent = Get-Content -LiteralPath $statusPath -Raw
  foreach ($label in $statusLabels) {
    if (-not $statusContent.Contains($label)) {
      Add-Violation "required status label missing: $label"
    }
  }
}

$docsReadmePath = Join-Path $root "docs/README.md"
if (Test-Path -LiteralPath $docsReadmePath -PathType Leaf) {
  $docsReadmeContent = Get-Content -LiteralPath $docsReadmePath -Raw
  foreach ($document in $requiredDocuments | Where-Object { $_ -notmatch '.+/AGENTS\.md$' }) {
    if (-not $docsReadmeContent.Contains($document)) {
      Add-Violation "permanent document not named in docs/README.md: $document"
    }
  }
}

$rootAgentsPath = Join-Path $root "AGENTS.md"
if (Test-Path -LiteralPath $rootAgentsPath -PathType Leaf) {
  $rootAgentsContent = Get-Content -LiteralPath $rootAgentsPath -Raw
  foreach ($document in $requiredDocuments | Where-Object { $_ -match '(^|/)AGENTS\.md$' -and $_ -ne 'AGENTS.md' }) {
    if (-not $rootAgentsContent.Contains($document)) {
      Add-Violation "scoped AGENTS file not named in root AGENTS.md: $document"
    }
  }
}

foreach ($scopedAgents in $requiredDocuments | Where-Object { $_ -match '(^|/)AGENTS\.md$' -and $_ -ne 'AGENTS.md' }) {
  $instructionChain = [System.Collections.Generic.List[string]]::new()
  $instructionChain.Add("AGENTS.md")
  $directorySegments = $scopedAgents.Split('/')[0..($scopedAgents.Split('/').Count - 2)]
  $currentDirectory = ""
  foreach ($segment in $directorySegments) {
    $currentDirectory = if ($currentDirectory) { "$currentDirectory/$segment" } else { $segment }
    $candidate = "$currentDirectory/AGENTS.md"
    if ($candidate -ne $scopedAgents -and $requiredDocuments -contains $candidate) {
      $instructionChain.Add($candidate)
    }
  }
  $instructionChain.Add($scopedAgents)

  $instructionBytes = 0
  $completeChain = $true
  foreach ($instructionFile in $instructionChain) {
    $instructionPath = Join-Path $root $instructionFile
    if (-not (Test-Path -LiteralPath $instructionPath -PathType Leaf)) {
      $completeChain = $false
      break
    }
    $instructionBytes += [System.Text.Encoding]::UTF8.GetByteCount((Get-Content -LiteralPath $instructionPath -Raw))
  }

  if ($completeChain -and $instructionBytes -ge 32768) {
    Add-Violation "AGENTS instruction chain exceeds 32767 UTF-8 bytes: $($instructionChain -join ' + ') ($instructionBytes bytes)"
  }
}

foreach ($document in $requiredDocuments) {
  $documentPath = Join-Path $root $document
  if (-not (Test-Path -LiteralPath $documentPath -PathType Leaf)) {
    continue
  }

  $content = Get-Content -LiteralPath $documentPath -Raw
  if ($content -match 'apps/(desktop-host|agent-server)') {
    Add-Violation "obsolete repository path: $document"
  }

  $lineCount = (Get-Content -LiteralPath $documentPath).Count
  if ($lineCount -gt 300) {
    Write-Host "WARNING: review long document: $document ($lineCount lines)"
  }

  foreach ($match in [regex]::Matches($content, '!?(?:\[[^\]]*\])\((?<target>[^)\s]+)(?:\s+[^)]*)?\)')) {
    $target = $match.Groups['target'].Value.Trim('<', '>')
    $target = $target -replace '#.*$', ''
    if ([string]::IsNullOrWhiteSpace($target) -or $target.StartsWith('#') -or $target -match '^(https?|mailto):') {
      continue
    }
    if ($target -match '^(file:///|[A-Za-z]:[\\/])' -or $target -match '(?i)(^|[\\/])users[\\/]') {
      Add-Violation "non-portable local path: $document -> $target"
      continue
    }
    $resolvedTarget = [System.IO.Path]::GetFullPath((Join-Path (Split-Path -Parent $documentPath) $target))
    if (-not (Test-PathWithinRoot $resolvedTarget) -or -not (Test-Path -LiteralPath $resolvedTarget)) {
      Add-Violation "broken local link: $document -> $target"
    }
  }
}

if (Test-Path -LiteralPath (Join-Path $root '.git')) {
  $graphifyFiles = & git -C $root ls-files -- graphify-out 2>$null
  if ($LASTEXITCODE -eq 0 -and @($graphifyFiles).Count -gt 0) {
    foreach ($file in $graphifyFiles) {
      Add-Violation "tracked graphify output: $file"
    }
  }

  $superpowersDocuments = & git -C $root ls-files -- docs/superpowers 2>$null | Where-Object { $_ -match '\.md$' }
  if ($LASTEXITCODE -eq 0 -and @($superpowersDocuments).Count -gt 0) {
    Write-Host "REMINDER: tracked docs/superpowers Markdown records active task work."
  }
}

if ($violations.Count -gt 0) {
  $violations | Sort-Object -Unique | ForEach-Object {
    [Console]::Error.WriteLine("ERROR: $_")
  }
  exit 1
}

Write-Host "Documentation checks passed."
exit 0
