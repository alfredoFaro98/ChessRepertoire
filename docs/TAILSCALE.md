# Accesso privato dal telefono

Il backend rimane su `127.0.0.1:5076`. Tailscale Serve espone HTTPS sulla porta 8450 soltanto nella tailnet; il certificato e l'identità del proxy sono gestiti da Tailscale.

La configurazione ignorata da Git `.local/remote-access.json` contiene:

```json
{
  "Origin": "https://NOME-PC.NOME-TAILNET.ts.net:8450",
  "Apollo": {
    "Url": "http://localhost:5050",
    "InternalUrl": "http://127.0.0.1:5050",
    "RemoteUrl": "https://NOME-PC.NOME-TAILNET.ts.net"
  }
}
```

Le variabili d'ambiente `CHESS_REMOTE_ORIGIN`, `APOLLO_URL`, `APOLLO_INTERNAL_URL` e `APOLLO_REMOTE_URL` prevalgono sul file. Il dominio remoto entra in `ALLOWED_HOSTS` e la sua origine esatta in `CSRF_TRUSTED_ORIGINS`.

`repertoire/remote_access.py` controlla host/porta attesi, indirizzo del proxy loopback e identità Tailscale prima di riconoscere HTTPS e marcare i cookie di sessione/CSRF Secure. Gli header forwarded da soli non sono sufficienti. Il login e i link account/ritorno usano l'indirizzo Apollo coerente con l'ingresso; le API fra programmi rimangono locali.

Test senza database: `.venv\Scripts\python.exe manage.py test repertoire.test_remote_access`. Controllo Django: `.venv\Scripts\python.exe manage.py check`. I cinque test e il controllo sono passati nella prima configurazione. Il riavvio per questa modifica ha usato il server esistente senza eseguire `migrate`.
