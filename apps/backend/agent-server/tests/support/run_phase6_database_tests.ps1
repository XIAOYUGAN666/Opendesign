param(
    [string[]]$PytestArgs = @('tests/integration/test_approval_execution_flow.py'),
    [switch]$ApiServer
)
$ErrorActionPreference = 'Stop'
$phase6Container = 'phase6-approval-' + [Guid]::NewGuid().ToString('N')
$phase6Password = [Guid]::NewGuid().ToString('N')
$phase6OldAdmin = $env:API_SERVER_TEST_ADMIN_URL
$phase6Exit = 1
try {
    docker run -d --rm --name $phase6Container --label phase6.approval=$phase6Container -e "POSTGRES_PASSWORD=$phase6Password" -p 127.0.0.1::5432 postgres:18.4 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Disposable database startup failed' }
    $phase6Port = ((docker port $phase6Container 5432/tcp) -split ':')[-1].Trim()
    $phase6Ready = $false
    for ($phase6Attempt = 0; $phase6Attempt -lt 60; $phase6Attempt++) {
        docker exec $phase6Container pg_isready -U postgres 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $phase6Ready = $true; break }
        Start-Sleep -Milliseconds 500
    }
    if (-not $phase6Ready) { throw 'Disposable database did not become ready' }
    $env:API_SERVER_TEST_ADMIN_URL = "postgresql+psycopg://postgres:${phase6Password}@127.0.0.1:${phase6Port}/postgres"
    if ($ApiServer) {
        if (-not $PSBoundParameters.ContainsKey('PytestArgs')) { $PytestArgs = @() }
        Push-Location (Resolve-Path (Join-Path $PSScriptRoot '../../../api-server')).Path
        try {
            uv run --frozen python -m pytest -q --tb=short @PytestArgs
            $phase6Exit = $LASTEXITCODE
        } finally { Pop-Location }
    } else {
        uv run --frozen python -m pytest -q --tb=short @PytestArgs
        $phase6Exit = $LASTEXITCODE
    }
} finally {
    $env:API_SERVER_TEST_ADMIN_URL = $phase6OldAdmin
    $phase6Label = docker inspect --format '{{index .Config.Labels "phase6.approval"}}' $phase6Container 2>$null
    if ($phase6Label -eq $phase6Container) {
        docker stop $phase6Container | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Disposable database cleanup failed' }
    }
}
exit $phase6Exit
