# tools/jalankan_stack_5c.ps1 — Peluncur Lokal Platform 5C (Mosquitto + Ingestion + Dashboard)
# Catatan keamanan: Jangan menyimpan password di file ini. Gunakan file `.env` lokal (di-.gitignore)
# atau variabel lingkungan PowerShell sebelum menjalankan skrip.

param(
    [switch]$CheckOnly,
    [string]$BrokerHost = "127.0.0.1",
    [int]$BrokerPort = 1883,
    [int]$DashboardPort = 8050,
    [string]$DbPath = "cloud/database/iot5_platform.db",
    [string]$ExportDir = "hasil"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")

# Cari binary Mosquitto di PATH atau lokasi instalasi default Windows
$MosqCmd = Get-Command mosquitto -ErrorAction SilentlyContinue
$MosqExe = if ($MosqCmd) { $MosqCmd.Source } else { "C:\Program Files\mosquitto\mosquitto.exe" }
$PwCmd = Get-Command mosquitto_passwd -ErrorAction SilentlyContinue
$PwExe = if ($PwCmd) { $PwCmd.Source } else { "C:\Program Files\mosquitto\mosquitto_passwd.exe" }

# Cari Python asli (hindari stub WindowsApps)
$PyReal = Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"
$PyCmd = Get-Command python -All -ErrorAction SilentlyContinue | Where-Object { $_.Source -notmatch "WindowsApps" } | Select-Object -First 1
$PyExe = if ($PyCmd) { $PyCmd.Source } elseif (Test-Path $PyReal) { $PyReal } else { "python" }

Write-Host "=== Pemeriksaan Stack 5C (Kelompok 5) ==="
Write-Host "RepoRoot  : $RepoRoot"
Write-Host "Mosquitto : $MosqExe (Ada: $(Test-Path $MosqExe))"
Write-Host "PasswdBin : $PwExe (Ada: $(Test-Path $PwExe))"
Write-Host "Python    : $PyExe (Ada: $(Test-Path $PyExe))"
Write-Host "PasswdFile: $(Join-Path $RepoRoot 'mqtt\broker\passwd') (Ada: $(Test-Path (Join-Path $RepoRoot 'mqtt\broker\passwd')))"
Write-Host "EnvFile   : $(Join-Path $RepoRoot '.env') (Ada: $(Test-Path (Join-Path $RepoRoot '.env')))"

if ($CheckOnly) {
    exit 0
}

if (-not (Test-Path $MosqExe)) { throw "Eclipse Mosquitto belum ditemukan: $MosqExe" }
if (-not (Test-Path (Join-Path $RepoRoot "mqtt\broker\passwd"))) {
    throw "File mqtt\broker\passwd belum ada. Buat dulu dengan:`n  & `"$PwExe`" -c mqtt\broker\passwd svc_ingestion_5c`n  & `"$PwExe`" mqtt\broker\passwd svc_ota_5c`n  & `"$PwExe`" mqtt\broker\passwd esp32s3-kel5-01"
}

# Muat .env lokal bila ada (tanpa mencetak nilainya)
$EnvPath = Join-Path $RepoRoot ".env"
if (Test-Path $EnvPath) {
    Get-Content $EnvPath | ForEach-Object {
        $line = $_.Trim()
        if ($line -and -not $line.StartsWith("#") -and $line.Contains("=")) {
            $k, $v = $line.Split("=", 2)
            [System.Environment]::SetEnvironmentVariable($k.Trim(), $v.Trim(), "Process")
        }
    }
    Write-Host "[OK] Variabel lingkungan lokal dimuat dari .env"
}

Write-Host "Membuka 3 jendela proses lokal: Mosquitto, Ingestion, dan Dashboard..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RepoRoot'; & '$MosqExe' -c mqtt\broker\mosquitto.conf -v"
Start-Sleep -Seconds 1
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RepoRoot'; & '$PyExe' cloud\ingestion\ingestion_service.py --broker $BrokerHost --port $BrokerPort --db '$DbPath' --export-dir '$ExportDir'"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RepoRoot'; & '$PyExe' cloud\dashboard\server.py --host 127.0.0.1 --port $DashboardPort --db '$DbPath' --broker $BrokerHost --broker-port $BrokerPort"
Write-Host "Dashboard tersedia di: http://127.0.0.1:$DashboardPort"
