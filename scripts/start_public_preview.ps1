<#
.SYNOPSIS
    Starts CartIQ Phase 1 Safe Public Read-Only Preview using Waitress (127.0.0.1 only)
    against an isolated user-scrubbed snapshot of db_exhibition.sqlite3.

    Guarantees:
    - Never opens db.sqlite3 or db_exhibition.sqlite3 for writing.
    - Enforces DEBUG=False, signed-cookie sessions, WhiteNoise staticfiles, and hidden /admin/.
    - Never exposes demo credentials, payment routes, checkout, or database mutations.
    - Does NOT launch Cloudflare Quick Tunnel automatically.
#>

[CmdletBinding()]
param(
    [int]$Port = 8000,
    [string]$SnapshotPath = "",
    [switch]$LocalHttpOnly,
    [switch]$NoServer
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$ExhibitionDb = Join-Path $RepoRoot "db_exhibition.sqlite3"
$AcademicDb = Join-Path $RepoRoot "db.sqlite3"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment python not found at '$PythonExe'. Create .venv and install requirements.txt first."
    exit 1
}

if (-not (Test-Path $ExhibitionDb)) {
    Write-Error "Exhibition database '$ExhibitionDb' not found. Prepare it once before launching preview."
    exit 1
}

if ([string]::IsNullOrWhiteSpace($SnapshotPath)) {
    $SnapshotPath = Join-Path ([System.IO.Path]::GetTempPath()) "cartiq_preview.sqlite3"
}

$ResolvedSnapshot = [System.IO.Path]::GetFullPath($SnapshotPath)
$ResolvedAcademic = [System.IO.Path]::GetFullPath($AcademicDb)
$ResolvedExhibition = [System.IO.Path]::GetFullPath($ExhibitionDb)
if ($ResolvedSnapshot -eq $ResolvedAcademic -or $ResolvedSnapshot -eq $ResolvedExhibition) {
    Write-Error "Refusing to point preview snapshot to db.sqlite3 or db_exhibition.sqlite3."
    exit 1
}

# Build / refresh isolated, user-scrubbed read-only snapshot cleanly via '?mode=ro' source URI
& $PythonExe (Join-Path $RepoRoot "manage.py") prepare_preview_snapshot --source $ExhibitionDb --output $ResolvedSnapshot
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to prepare isolated preview SQLite snapshot."
    exit $LASTEXITCODE
}

# Supply a high-entropy runtime SECRET_KEY if caller did not export one
if ([string]::IsNullOrWhiteSpace($env:DJANGO_SECRET_KEY) -or $env:DJANGO_SECRET_KEY.Length -lt 32) {
    $bytes = New-Object byte[] 48
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $env:DJANGO_SECRET_KEY = [Convert]::ToBase64String($bytes)
    Write-Host "Generated ephemeral 64-char CSPRNG DJANGO_SECRET_KEY for this preview process." -ForegroundColor Cyan
}

$env:DJANGO_SETTINGS_MODULE = "cartiq.settings_preview"
$env:CARTIQ_ENV = "exhibition"
$env:CARTIQ_PUBLIC_PREVIEW = "True"
$env:DJANGO_DEBUG = "False"
$env:CARTIQ_ADMIN_ENABLED = "False"
$env:CARTIQ_DB_PATH = $ResolvedSnapshot

if ($LocalHttpOnly) {
    $env:DJANGO_SECURE_SSL_REDIRECT = "False"
    $env:DJANGO_SESSION_COOKIE_SECURE = "False"
    $env:DJANGO_CSRF_COOKIE_SECURE = "False"
    if ([string]::IsNullOrWhiteSpace($env:DJANGO_ALLOWED_HOSTS)) {
        $env:DJANGO_ALLOWED_HOSTS = "127.0.0.1,localhost"
    }
    if ([string]::IsNullOrWhiteSpace($env:DJANGO_CSRF_TRUSTED_ORIGINS)) {
        $env:DJANGO_CSRF_TRUSTED_ORIGINS = "http://127.0.0.1:${Port},http://localhost:${Port}"
    }
}
else {
    $env:DJANGO_SECURE_SSL_REDIRECT = "True"
}

Write-Host "Collecting WhiteNoise static assets ..." -ForegroundColor Cyan
& $PythonExe (Join-Path $RepoRoot "manage.py") collectstatic --noinput --verbosity 0
if ($LASTEXITCODE -ne 0) {
    Write-Error "collectstatic failed."
    exit $LASTEXITCODE
}

Write-Host "Running Django security & deployment checks ..." -ForegroundColor Cyan
& $PythonExe (Join-Path $RepoRoot "manage.py") check --deploy --fail-level ERROR
if ($LASTEXITCODE -ne 0) {
    Write-Error "Deployment security check failed — aborting preview launch."
    exit $LASTEXITCODE
}

Write-Host ""
Write-Host "CartIQ Phase 1 Read-Only Preview Ready" -ForegroundColor Green
Write-Host "  Local Bind       : http://127.0.0.1:${Port}/ (loopback only)"
Write-Host "  Snapshot DB      : $ResolvedSnapshot (user/order tables purged; PRAGMA query_only=ON)"
Write-Host "  Preserved DBs    : db.sqlite3 & db_exhibition.sqlite3 untouched"
Write-Host "  Public Routes    : /, /products/, /products/<slug>/, /canvas/, /setup/builder/, /cart/ (demo), /recommendations/, /health/"
Write-Host "  Blocked Routes   : /admin/ (404), /login/, /register/, /checkout/, /orders/, /analytics/, /cart/* writes (403)"
Write-Host ""
Write-Host "When ready to expose via Cloudflare Quick Tunnel (separate terminal):" -ForegroundColor Yellow
Write-Host "  cloudflared tunnel --url http://127.0.0.1:${Port}" -ForegroundColor White
Write-Host ""

if ($NoServer) {
    exit 0
}

& $PythonExe -m cartiq.preview_server --port $Port --threads 4
