# Schema ChessTrainer

Motore configurato: SQL Server tramite `mssql-django`. La fonte dello schema applicativo è `repertoire/migrations`; Django mantiene anche le migrazioni dei propri moduli installati.

Preparare l'ambiente Python e la configurazione del database come descritto nel README principale, quindi eseguire dalla root:

```powershell
.venv/Scripts/python.exe manage.py showmigrations
.venv/Scripts/python.exe manage.py migrate
```

Il comando `migrate` applica le dipendenze nell'ordine corretto, anche su un database vuoto. Per ispezionare il SQL di una singola migrazione:

```powershell
.venv/Scripts/python.exe manage.py sqlmigrate repertoire 0001
```

Le migrazioni sono i sorgenti versionati dello schema. Repertori, partite e progressi registrati nel database non sono necessari per ricreare la struttura.
