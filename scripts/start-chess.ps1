# Avvio locale in background, richiamato da Apollo Suite.
$ErrorActionPreference = 'Stop'
$chessRoot = Split-Path -Parent $PSScriptRoot
$localDir = Join-Path $chessRoot '.local'
$pythonPath = Join-Path $chessRoot '.venv\Scripts\python.exe'
New-Item -ItemType Directory -Force -Path $localDir | Out-Null
$logPath = Join-Path $localDir 'startup.log'
if (Get-NetTCPConnection -State Listen -LocalPort 5076 -ErrorAction SilentlyContinue) {
    Add-Content $logPath "$(Get-Date -Format s) Porta 5076 gia attiva: nessun nuovo processo."
    return
}
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Ambiente Python mancante: seguire README.md.' }
$process = Start-Process -FilePath $pythonPath -ArgumentList @('manage.py','runserver','127.0.0.1:5076','--noreload') -WorkingDirectory $chessRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $localDir 'stdout.log') -RedirectStandardError (Join-Path $localDir 'stderr.log') -PassThru
for ($attempt=0; $attempt -lt 30; $attempt++) {
    if (Get-NetTCPConnection -State Listen -LocalPort 5076 -ErrorAction SilentlyContinue) {
        Add-Content $logPath "$(Get-Date -Format s) Chess Repertoire avviato (PID $($process.Id), porta 5076)."
        return
    }
    $process.Refresh()
    if ($process.HasExited) { throw 'Avvio fallito: controllare .local\stderr.log.' }
    Start-Sleep -Seconds 1
}
throw 'La porta 5076 non risponde: controllare .local\stderr.log prima di rilanciare.'
