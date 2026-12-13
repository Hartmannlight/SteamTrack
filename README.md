# SteamTrack

Python 3.13 erfasst Steam-Status und laufende Spiele. PostgreSQL 17 speichert die Zeitabschnitte. Grafana lädt die Datenquelle und das Dashboard automatisch.

![Dashboard mit fünf fiktiven Profilen](dashboard.png)

## Demo mit Docker Compose

Im Projektordner in PowerShell ausführen. Die Demo verwendet ein eigenes Compose-Projekt und fünf fiktive Profile mit 24 Stunden Vorgeschichte. Sie benötigt keinen Steam-Schlüssel.

```powershell
docker compose -p steamtrackdemo --env-file .env.example up -d --build
```

[Grafana öffnen](http://127.0.0.1:3000/d/steamtrack/steamtrack) und mit `admin` und `local-admin-example` anmelden. Vor dem Echtbetrieb die Demo stoppen, um Port und Subnetz freizugeben.

```powershell
docker compose -p steamtrackdemo --env-file .env.example down
```

## Echte Profile einrichten

1. Einmalig mit `Copy-Item .env.example .env` die lokale Konfiguration anlegen.
2. In `.env` alle vier Beispielpasswörter durch eigene, unterschiedliche Passwörter ersetzen. Datenbankrollen und Grafana-Admin werden beim ersten Start des jeweiligen Volumes angelegt. Spätere Änderungen in der Datei ändern bestehende Passwörter nicht automatisch.
3. [Steam Web API Key anfordern](https://steamcommunity.com/dev/apikey) und die folgenden Felder in `.env` anpassen. Beide IDs sind Platzhalter. Die 17-stellige SteamID64 steht bei numerischen Profil-URLs hinter `/profiles/`. Benutzerdefinierte Profilnamen werden nicht aufgelöst.

```dotenv
DEMO=false
STEAM_API_KEY=dein_schluessel
STEAM_IDS=76561198000000001,76561198000000002
POLL_SECONDS=60
```

4. Mit `docker compose up -d --build` starten. Mit `docker compose logs -f tracker` die Abfragen kontrollieren. Nach Änderungen an IDs oder Intervall genügt `docker compose up -d tracker`.

Grafana ist lokal über den konfigurierten `GRAFANA_PORT` erreichbar. Der Benutzer heißt `admin`. PostgreSQL hat keinen veröffentlichten Port. Bei einem Konflikt mit lokalen Netzen kann `STEAMTRACK_SUBNET` auf ein freies Subnetz gesetzt werden (Standard `10.245.97.0/28`).

## Messung und Auswertung

- [GetPlayerSummaries](https://partner.steamgames.com/doc/webapi/ISteamUser#GetPlayerSummaries) wird in Gruppen von maximal 100 IDs abgefragt. Das Intervall gilt für einen vollständigen Durchlauf. Bei langen Antwortzeiten kann der nächste Durchlauf später beginnen.
- Nur von Steam gelieferte Informationen sind sichtbar. Unsichtbare oder private Profile können offline erscheinen und Spiele können fehlen. Nur Profile mit Einverständnis erfassen. Es gibt keinen rückwirkenden Import.
- Die Tabelle `activity` speichert Beginn und voraussichtliches Ende, Profil-ID, Namen, Status, Spiel-ID und Titel. Die Sicht `timeline` begrenzt das Ende auf die aktuelle Zeit und liefert die Dauer in Sekunden. Daten bleiben im Docker-Volume erhalten, auch wenn ein Profil aus der Konfiguration entfernt wird.
- Jede Beobachtung gilt ungefähr bis zur nächsten Abfrage. Bei Ausfällen endet der letzte Abschnitt nach einem Intervall. Kurze Aktivitäten zwischen zwei Abfragen können fehlen. Spielzeit bedeutet, dass Steam das Spiel als laufend gemeldet hat.
- Onlinezeit umfasst alle Zustände außer Offline sowie sichtbare Spielaktivität. Spielzeit ist darin enthalten. Summen über mehrere Profile können den gewählten Zeitraum überschreiten. Grafana begrenzt jeden Abschnitt auf den gewählten Zeitraum und aktualisiert alle 30 Sekunden.
- Violette Abschnitte markieren Spiele. Mit der Maus über einen Abschnitt fahren, um Details zu sehen. Bei vielen Profilen im Zeitstrahl scrollen. Die beiden Ranglisten zeigen jeweils bis zu zehn Einträge.

## Tests

Bei laufender Demo in PowerShell ausführen. Der Datenbanktest arbeitet mit einer temporären Tabelle.

```powershell
Get-Content test_tracker.py -Raw | docker compose -p steamtrackdemo --env-file .env.example exec -T tracker python - -v
```
