<#
.SYNOPSIS
    Starts CartIQ in Exhibition mode (80-product Innovation Village ecosystem)
    without resetting or modifying either SQLite database.
#>

[CmdletBinding()]
param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000,
    [switch]$NoServer
)

$ErrorActionPreference = "Stop"
$RepoRoot = $PSScriptRoot
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$ExhibitionDb = Join-Path $RepoRoot "db_exhibition.sqlite3"
$AcademicDb = Join-Path $RepoRoot "db.sqlite3"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment python not found at '$PythonExe'. Create .venv and install requirements.txt first."
    exit 1
}

if (-not (Test-Path $ExhibitionDb)) {
    Write-Host ""
    Write-Host "ERROR: Exhibition database '$ExhibitionDb' was not found." -ForegroundColor Red
    Write-Host "CartIQ will NOT auto-reset or overwrite any database silently." -ForegroundColor Yellow
    Write-Host "To initialize the isolated 80-product exhibition database once, run:" -ForegroundColor Cyan
    Write-Host "  `$env:CARTIQ_ENV='exhibition'" -ForegroundColor Gray
    Write-Host "  .venv\Scripts\python.exe manage.py migrate" -ForegroundColor Gray
    Write-Host "  .venv\Scripts\python.exe manage.py prepare_exhibition_db" -ForegroundColor Gray
    exit 1
}

$env:CARTIQ_ENV = "exhibition"

# Read-only verification of active exhibition product count and academic isolation
$VerifyScript = @"
import sqlite3, os
ex_db = os.path.abspath('db_exhibition.sqlite3')
ac_db = os.path.abspath('db.sqlite3')
conn = sqlite3.connect(ex_db)
p_count = conn.execute('SELECT COUNT(*) FROM shop_product WHERE active=1').fetchone()[0]
u_count = conn.execute('SELECT COUNT(*) FROM auth_user').fetchone()[0]
print(f'Exhibition DB ready: {p_count} active products, {u_count} accounts')
conn.close()
if os.path.exists(ac_db):
    ac_conn = sqlite3.connect(ac_db)
    ac_p = ac_conn.execute('SELECT COUNT(*) FROM shop_product WHERE active=1').fetchone()[0]
    ac_conn.close()
    print(f'Academic DB untouched: {ac_p} active products')
"@

& $PythonExe -c $VerifyScript
if ($LASTEXITCODE -ne 0) {
    Write-Error "Exhibition database verification failed."
    exit $LASTEXITCODE
}

Write-Host ""
Write-Host "CartIQ Exhibition Mode active (CARTIQ_ENV=exhibition)" -ForegroundColor Green
Write-Host "  Storefront      : http://${BindHost}:${Port}/"
Write-Host "  80-SKU Catalog  : http://${BindHost}:${Port}/products/"
Write-Host "  CartIQ Canvas   : http://${BindHost}:${Port}/canvas/"
Write-Host "  Decision Studio : http://${BindHost}:${Port}/setup/builder/"
Write-Host "  Booth Logins    : exhibition_coder, exhibition_gamer, exhibition_creator"
Write-Host ""

if ($NoServer) {
    exit 0
}

& $PythonExe manage.py runserver "${BindHost}:${Port}" --noreload
