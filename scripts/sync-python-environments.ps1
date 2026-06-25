param(
    [string]$PythonVersion = "3.12.10",
    [switch]$Recreate,
    [switch]$SkipDlubalSchema
)

$ErrorActionPreference = "Stop"

$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path

$runtimeAgent = Join-Path $root ".venvs\agent-server"
$runtimeRfem = Join-Path $root ".venvs\dlubal-rfem-mcp"
$devAgent = Join-Path $root "apps\agent-server\.venv"
$devContracts = Join-Path $root "packages\tool-contracts\.venv"
$devRfem = Join-Path $root "packages\mcp-servers\dlubal-rfem\.venv"

$allowedVenvs = @(
    $runtimeAgent,
    $runtimeRfem,
    $devAgent,
    $devContracts,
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

function Sync-ProjectIntoVenv {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ProjectPath,
        [Parameter(Mandatory = $true)]
        [string]$VenvPath,
        [string[]]$SyncArgs = @()
    )

    $target = Resolve-AllowedVenvPath -Path $VenvPath
    $previousVenv = $env:VIRTUAL_ENV

    try {
        $env:VIRTUAL_ENV = $target
        Invoke-InDirectory -Path $ProjectPath -Script {
            & uv sync --active @SyncArgs
        }
    }
    finally {
        $env:VIRTUAL_ENV = $previousVenv
    }
}

function Install-RuntimeAgentServer {
    Write-Host "Syncing runtime Agent Server dependencies"
    $python = Join-Path $runtimeAgent "Scripts\python.exe"
    $agentProject = Join-Path $root "apps\agent-server"
    $contractsProject = Join-Path $root "packages\tool-contracts"
    Sync-ProjectIntoVenv `
        -ProjectPath $agentProject `
        -VenvPath $runtimeAgent `
        -SyncArgs @("--frozen", "--no-dev")
    & uv pip install --python $python --no-deps -e $agentProject -e $contractsProject
    & uv pip check --python $python
}

function Install-RuntimeRfemMcp {
    $python = Join-Path $runtimeRfem "Scripts\python.exe"
    $project = Join-Path $root "packages\mcp-servers\dlubal-rfem"
    Write-Host "Syncing runtime RFEM MCP dependencies"
    Sync-ProjectIntoVenv `
        -ProjectPath $project `
        -VenvPath $runtimeRfem `
        -SyncArgs @("--frozen", "--no-dev")
    & uv pip install --python $python --no-deps -e $project

    if (-not $SkipDlubalSchema) {
        & (Join-Path $PSScriptRoot "install-dlubal-pydantic-schema.ps1") -VenvPath $runtimeRfem
    }
    else {
        & uv pip check --python $python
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
    $project = Join-Path $root "packages\mcp-servers\dlubal-rfem"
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

New-UvVenv -Path $runtimeAgent -Prompt "opendesign-agent-runtime"
Install-RuntimeAgentServer

New-UvVenv -Path $runtimeRfem -Prompt "opendesign-rfem-runtime"
Install-RuntimeRfemMcp

New-UvVenv -Path $devAgent -Prompt "agent-server"
Sync-UvProject -ProjectPath (Join-Path $root "apps\agent-server")

New-UvVenv -Path $devContracts -Prompt "tool-contracts"
Sync-UvProject -ProjectPath (Join-Path $root "packages\tool-contracts")

New-UvVenv -Path $devRfem -Prompt "dlubal-rfem-mcp"
Install-RfemDevDependencies

Write-Host ""
Write-Host "Python environments are synced with uv."
