param(
    [string]$PythonVersion = "3.12.10",
    [switch]$Recreate,
    [switch]$SkipDlubalSchema
)

$ErrorActionPreference = "Stop"

$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path

$devAgent = Join-Path $root "apps\backend\agent-server\.venv"
$devRfem = Join-Path $root "apps\backend\mcp-providers\dlubal-rfem\.venv"

$allowedVenvs = @(
    $devAgent,
    $devRfem
) | ForEach-Object {
    [System.IO.Path]::GetFullPath($_).TrimEnd('\')
}

function Resolve-AllowedVenvPath {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    $fullPath = [System.IO.Path]::GetFullPath($Path).TrimEnd('\')
    if ($allowedVenvs -notcontains $fullPath) {
        throw "Refusing to manage unexpected virtual environment path: $fullPath"
    }
    if (-not $fullPath.StartsWith($root, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to manage path outside workspace: $fullPath"
    }

    return $fullPath
}

function Test-UvManagedVenv {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    $config = Join-Path $Path "pyvenv.cfg"
    if (-not (Test-Path -LiteralPath $config -PathType Leaf)) {
        return $false
    }

    $content = Get-Content -Raw -LiteralPath $config
    return $content -match "(?m)^uv\s*=" -and $content -match [regex]::Escape($PythonVersion)
}

function New-UvVenv {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path,
        [Parameter(Mandatory = $true)]
        [string]$Prompt
    )

    $target = Resolve-AllowedVenvPath -Path $Path
    $mustCreate = -not (Test-Path -LiteralPath $target)
    $mustRecreate = $Recreate -or (-not (Test-UvManagedVenv -Path $target))

    if ($mustCreate) {
        Write-Host "Creating uv venv: $target"
        & uv venv --python $PythonVersion --prompt $Prompt $target
        return
    }

    if ($mustRecreate) {
        Write-Host "Recreating uv venv: $target"
        & uv venv --python $PythonVersion --prompt $Prompt --clear $target
        return
    }

    Write-Host "Using existing uv venv: $target"
}

function Invoke-InDirectory {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path,
        [Parameter(Mandatory = $true)]
        [scriptblock]$Script
    )

    Push-Location $Path
    try {
        & $Script
    }
    finally {
        Pop-Location
    }
}

function Sync-UvProject {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ProjectPath,
        [string[]]$SyncArgs = @("--frozen")
    )

    Invoke-InDirectory -Path $ProjectPath -Script {
        & uv sync @SyncArgs
    }
}

function Install-RfemDevDependencies {
    $python = Join-Path $devRfem "Scripts\python.exe"
    $project = Join-Path $root "apps\backend\mcp-providers\dlubal-rfem"
    Write-Host "Syncing RFEM MCP development dependencies"
    Sync-UvProject -ProjectPath $project -SyncArgs @("--frozen", "--extra", "test")
    & uv pip install --python $python --no-deps -e $project

    if (-not $SkipDlubalSchema) {
        & (Join-Path $PSScriptRoot "install-dlubal-pydantic-schema.ps1") -VenvPath $devRfem
    }
    else {
        & uv pip check --python $python
    }
}

New-UvVenv -Path $devAgent -Prompt "agent-server"
Sync-UvProject -ProjectPath (Join-Path $root "apps\backend\agent-server")

New-UvVenv -Path $devRfem -Prompt "dlubal-rfem-mcp"
Install-RfemDevDependencies

Write-Host ""
Write-Host "Python environments are synced with uv."
