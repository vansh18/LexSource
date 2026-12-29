$ErrorActionPreference = "Stop"

Set-Location -LiteralPath $PSScriptRoot

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker was not found. Install and open Docker Desktop, then run this script again."
}

docker compose version *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Docker Compose is unavailable. Update Docker Desktop and try again."
}

$dockerInfoErrorAction = $ErrorActionPreference
try {
    # Docker may write harmless kernel capability warnings to stderr. In
    # PowerShell 7, ErrorActionPreference=Stop can turn that warning into a
    # terminating NativeCommandError before LASTEXITCODE is checked.
    $ErrorActionPreference = "Continue"
    docker info *> $null
    $dockerInfoExitCode = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $dockerInfoErrorAction
}
if ($dockerInfoExitCode -ne 0) {
    throw "Docker is installed but not running. Start Docker Desktop, wait until it says Running, then rerun this script."
}

$envFile = Join-Path $PSScriptRoot ".env"
$envLines = if (Test-Path -LiteralPath $envFile) {
    @(Get-Content -LiteralPath $envFile)
} else {
    @()
}

function Get-EnvValue([string[]] $lines, [string] $name) {
    $match = $lines | Where-Object { $_ -match "^$([regex]::Escape($name))=(.*)$" } | Select-Object -Last 1
    if ($null -eq $match) { return $null }
    return ($match -replace "^$([regex]::Escape($name))=", "")
}

function New-RandomSecret {
    $bytes = New-Object byte[] 32
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $generator.GetBytes($bytes) } finally { $generator.Dispose() }
    return [System.BitConverter]::ToString($bytes).Replace("-", "").ToLowerInvariant()
}

foreach ($name in @("POSTGRES_PASSWORD", "AUTH_SECRET")) {
    $currentValue = Get-EnvValue $envLines $name
    $isPlaceholderSecret = $name -eq "AUTH_SECRET" -and $currentValue -match "replace-with|change-me|local-development"
    if ([string]::IsNullOrWhiteSpace($currentValue) -or $isPlaceholderSecret) {
        $envLines = @($envLines | Where-Object { $_ -notmatch "^$([regex]::Escape($name))=" })
        $envLines += "$name=$(New-RandomSecret)"
    }
}
if ([string]::IsNullOrWhiteSpace((Get-EnvValue $envLines "BACKEND_PORT"))) {
    $envLines += "BACKEND_PORT=8010"
}

Set-Content -LiteralPath $envFile -Value $envLines -Encoding ascii
Write-Host "Starting LexSource. Docker will build the app, create its database, apply migrations, and preload the three in-scope IT and data-protection PDFs with local embeddings. The first run can take several minutes while the embedding model is downloaded." -ForegroundColor Cyan

docker compose up --build --detach --wait --wait-timeout 1800
if ($LASTEXITCODE -ne 0) {
    Write-Host "Startup did not finish successfully. Inspect details with: docker compose logs --tail 100 db backend seed-library frontend" -ForegroundColor Red
    exit $LASTEXITCODE
}

$frontendPort = Get-EnvValue $envLines "FRONTEND_PORT"
if ([string]::IsNullOrWhiteSpace($frontendPort)) { $frontendPort = "3000" }
$backendPort = Get-EnvValue $envLines "BACKEND_PORT"
if ([string]::IsNullOrWhiteSpace($backendPort)) { $backendPort = "8010" }
$postgresPort = Get-EnvValue $envLines "POSTGRES_PORT"
if ([string]::IsNullOrWhiteSpace($postgresPort)) { $postgresPort = "5433" }

Write-Host ""
Write-Host "LexSource is ready." -ForegroundColor Green
Write-Host "Research workspace: http://localhost:$frontendPort"
Write-Host "API documentation:  http://localhost:$backendPort/docs"
Write-Host "Bundled corpus:      three in-scope PDFs indexed and embedded"
Write-Host "PostgreSQL (optional pgAdmin): localhost:$postgresPort"
Write-Host "Create your first account in the app; it becomes the administrator."
Write-Host "Stop the app with: docker compose down (your documents and database are preserved)."
