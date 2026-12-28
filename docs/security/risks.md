# Akzeptierte Risiken

| Risiko | Entscheidung | Seit |
|---|---|---|
| Kein Login, die App lauscht im ganzen Netz | Tom: bleibt so, gedacht für kleine, vertrauenswürdige Netze. Schutz: README, Abschnitt „Network Access“ | 2026-12-23 |
| Folge daraus: Jeder im Netz kann Sicherungen zurückspielen, importieren und das zweite Backup-Ziel setzen (auch auf eine fremde Netzwerkfreigabe). Der Windows-Dienst läuft als SYSTEM und meldet sich dort mit dem Computerkonto an | Mit den Funktionen übernommen. Schutz wie oben: nur im vertrauenswürdigen Netz betreiben | 2026-12-28 |
