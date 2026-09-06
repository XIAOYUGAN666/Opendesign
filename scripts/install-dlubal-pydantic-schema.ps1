param(
    [string]$RfemSitePackages = "D:\APP\Dlubal\Dlubal\RFEM 6.14\bin\Lib\site-packages",
    [string]$VenvPath
)

$ErrorActionPreference = "Stop"

$workspace = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
if ([string]::IsNullOrWhiteSpace($VenvPath)) {
    $VenvPath = Join-Path $workspace "apps\backend\mcp-providers\dlubal-rfem\.venv"
}
$sourceSite = (Resolve-Path -LiteralPath $RfemSitePackages).Path
$targetVenv = (Resolve-Path -LiteralPath $VenvPath).Path
$targetSite = Join-Path $targetVenv "Lib\site-packages"
$python = Join-Path $targetVenv "Scripts\python.exe"

if (-not $targetSite.StartsWith($workspace, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Refusing to install into path outside workspace: $targetSite"
}
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw "RFEM MCP venv Python not found: $python"
}

$schemaSource = Join-Path $sourceSite "dlubal\pydantic_schema"
$distInfoSource = Join-Path $sourceSite "dlubal_pydantic_schema-9.8.9.dist-info"
$googleSource = Join-Path $sourceSite "google\protobuf"
foreach ($path in @($schemaSource, $distInfoSource, $googleSource)) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Required Dlubal schema source path not found: $path"
    }
}

& uv pip install --python $python `
    pydantic==2.11.7 `
    protobuf_to_pydantic==0.3.3.1 `
    protobuf_pydantic_gen==0.1.7 `
    protogen==0.3.1

$targetDlubal = Join-Path $targetSite "dlubal"
$targetGoogleProtobuf = Join-Path $targetSite "google\protobuf"
New-Item -ItemType Directory -Force -Path $targetDlubal, $targetGoogleProtobuf | Out-Null

Copy-Item -LiteralPath $schemaSource -Destination $targetDlubal -Recurse -Force
Copy-Item -LiteralPath $distInfoSource -Destination $targetSite -Recurse -Force
Copy-Item -LiteralPath (Join-Path $googleSource "any_p2p.py") -Destination $targetGoogleProtobuf -Force
Copy-Item -LiteralPath (Join-Path $googleSource "empty_p2p.py") -Destination $targetGoogleProtobuf -Force
Copy-Item -LiteralPath (Join-Path $googleSource "wrappers_p2p.py") -Destination $targetGoogleProtobuf -Force

& uv pip check --python $python
& $python -c "import dlubal.pydantic_schema, google.protobuf.any_p2p; print('dlubal.pydantic_schema installed')"
