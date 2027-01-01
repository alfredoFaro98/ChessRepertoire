# Avvio locale in background, richiamato da Apollo Suite all'accesso a Windows.
[CmdletBinding()]
param(
    [ValidateRange(1, 900)][int]$DatabaseTimeoutSeconds = 180,
    [ValidateRange(1, 5)][int]$StartAttempts = 3,
    [ValidateRange(5, 120)][int]$StartupTimeoutSeconds = 45
)

$ErrorActionPreference = 'Stop'
$chessRoot = Split-Path -Parent $PSScriptRoot
$localDir = Join-Path $chessRoot '.local'
$pythonPath = Join-Path $chessRoot '.venv\Scripts\python.exe'
New-Item -ItemType Directory -Force -Path $localDir | Out-Null
$logPath = Join-Path $localDir 'startup.log'

function Write-ChessStartupLog([string]$message) {
    Add-Content -LiteralPath $logPath -Value "$(Get-Date -Format s) $message" -Encoding UTF8
}

function Test-ChessHttpReady {
    try {
        # This page queries the configured database: a listening socket alone is insufficient.
        $response = Invoke-WebRequest -Uri 'http://127.0.0.1:5076/health' -UseBasicParsing -TimeoutSec 3
        return ($response.StatusCode -eq 200 -and $response.Content -match 'chesstrainer')
    } catch { return $false }
}

$startupMutex = New-Object System.Threading.Mutex($false, 'Local\ChessRepertoire.Startup')
$hasStartupLock = $false
try {
    try { $hasStartupLock = $startupMutex.WaitOne(0) }
    catch [System.Threading.AbandonedMutexException] { $hasStartupLock = $true }
    if (-not $hasStartupLock) {
        Write-ChessStartupLog 'Un altro avvio di ChessTrainer e gia in corso.'
        return
    }
    if (Get-NetTCPConnection -State Listen -LocalPort 5076 -ErrorAction SilentlyContinue) {
        if (Test-ChessHttpReady) {
            Write-ChessStartupLog 'ChessTrainer gia attivo e verificato via HTTP sulla porta 5076.'
            return
        }
        throw 'Porta 5076 occupata ma applicazione non pronta: controllare .local\stderr.log.'
    }
    if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Ambiente Python mancante: seguire README.md.' }

    Write-ChessStartupLog "Attendo SQL Server e il database configurato (massimo ${DatabaseTimeoutSeconds}s)."
    $databaseLog = Join-Path $localDir 'database-ready.log'
    $databaseErrors = Join-Path $localDir 'database-ready-stderr.log'
    $databaseCheck = Start-Process -FilePath $pythonPath `
        -ArgumentList @('manage.py', 'wait_for_database', '--timeout', $DatabaseTimeoutSeconds, '--interval', '3') `
        -WorkingDirectory $chessRoot -WindowStyle Hidden -Wait -PassThru `
        -RedirectStandardOutput $databaseLog -RedirectStandardError $databaseErrors
    if ($databaseCheck.ExitCode -ne 0) {
        throw 'Database non pronto entro il tempo previsto: controllare .local\database-ready*.log.'
    }
    # Dopo un aggiornamento lo schema si allinea da solo; se non c'e nulla da fare il comando termina subito.
    Write-ChessStartupLog 'Database pronto; controllo lo schema.'
    $migration = Start-Process -FilePath $pythonPath `
        -ArgumentList @('manage.py', 'migrate', '--noinput') `
        -WorkingDirectory $chessRoot -WindowStyle Hidden -Wait -PassThru `
        -RedirectStandardOutput (Join-Path $localDir 'migrate.log') `
        -RedirectStandardError (Join-Path $localDir 'migrate-stderr.log')
    if ($migration.ExitCode -ne 0) {
        throw 'Aggiornamento dello schema non riuscito, il database e rimasto com''era: controllare .local\migrate-stderr.log.'
    }
    Write-ChessStartupLog 'Schema aggiornato; avvio del server.'

    for ($attempt = 1; $attempt -le $StartAttempts; $attempt++) {
        $process = Start-Process -FilePath $pythonPath `
            -ArgumentList @('manage.py', 'runserver', '127.0.0.1:5076', '--noreload') `
            -WorkingDirectory $chessRoot -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput (Join-Path $localDir 'stdout.log') `
            -RedirectStandardError (Join-Path $localDir 'stderr.log')
        $startupClock = [System.Diagnostics.Stopwatch]::StartNew()
        while ($startupClock.Elapsed.TotalSeconds -lt $StartupTimeoutSeconds) {
            $process.Refresh()
            if ($process.HasExited) { break }
            if (Get-NetTCPConnection -State Listen -LocalPort 5076 -ErrorAction SilentlyContinue) {
                if (Test-ChessHttpReady) {
                    Write-ChessStartupLog "ChessTrainer avviato e verificato via HTTP (PID $($process.Id), tentativo $attempt, porta 5076)."
                    return
                }
            }
            Start-Sleep -Seconds 1
        }
        $process.Refresh()
        if (-not $process.HasExited) {
            # Do not spawn another server on top of a process which is still starting.
            throw 'Server avviato ma pagina non pronta entro il tempo previsto: controllare .local\stderr.log.'
        }
        Write-ChessStartupLog "Server terminato durante l'avvio (tentativo $attempt, codice $($process.ExitCode))."
        if (Test-Path -LiteralPath (Join-Path $localDir 'stderr.log')) {
            Get-Content -LiteralPath (Join-Path $localDir 'stderr.log') -Tail 4 | ForEach-Object {
                Write-ChessStartupLog "Dettaglio: $_"
            }
        }
        if ($attempt -lt $StartAttempts) { Start-Sleep -Seconds 3 }
    }
    throw "Avvio fallito dopo $StartAttempts tentativi: controllare .local\stderr.log."
} catch {
    Write-ChessStartupLog "Avvio fallito: $($_.Exception.Message)"
    throw
} finally {
    if ($hasStartupLock) { $startupMutex.ReleaseMutex() }
    $startupMutex.Dispose()
}
