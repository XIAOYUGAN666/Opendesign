param(
  [Parameter(Mandatory = $true)][string]$OutputDirectory,
  [Parameter(Mandatory = $true)][string]$CacheDirectory
)
$ErrorActionPreference = 'Stop'
uv run python -m scripts.build_plugin --output $OutputDirectory --cache $CacheDirectory
