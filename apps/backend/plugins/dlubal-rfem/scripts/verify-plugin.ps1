param([Parameter(Mandatory = $true)][string]$Artifact)
$ErrorActionPreference = 'Stop'
uv run python -m scripts.verify_plugin $Artifact
