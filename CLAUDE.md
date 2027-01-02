# TireStorageManager – Hinweise für Claude Code

Windows-Anwendung zur Reifeneinlagerung (Flask, SQLite, waitress) mit eigenem Installer und Selbst-Update. Wird als Release-Datei ausgeliefert, nicht über den Homeserver betrieben.

## Git
- Default-Branch ist `master`. Nie direkt darauf pushen. Immer Branch und Pull Request, Merge nur durch Tom.
- Ein Merge auf `master` veröffentlicht ein Release, das Installationen selbst einspielen. Der Branchname bestimmt die Version (README, „Versioning“).
- Änderungen unter `[Unreleased]` in `CHANGELOG.md` eintragen.

## Prüfung vor jedem Push (Entscheidung von Tom, 2027-01-01)
- Vor jedem Push Lint und die betroffenen Tests lokal ausführen.
- Review: Ändert ein PR mehr als etwa 30 Zeilen produktiven Code (ohne Tests, Doku, generierte Dateien, Submodul-Zeiger), vor dem Öffnen einen unabhängigen Subagenten als Reviewer starten, nur mit Kurzplan und Diff. Er prüft Korrektheit, Randfälle, Regressionen und ob die Tests bei kaputtem Code rot würden, ändert selbst nichts und meldet BLOCKER, MAJOR und MINOR mit Datei und Zeile. BLOCKER und MAJOR vor dem PR beheben.
- Security-Review (eigener Subagent): unabhängig von der Größe, aber nur bei Änderungen an Login, Rechten, Nutzereingaben, Uploads, Datenbank oder Deploy, beim Selbst-Update immer.
- Diese Regel erlaubt ausdrücklich, dafür Subagenten zu starten. Der volle `/feature`-Ablauf ist nicht vorgeschrieben.

## Tests
- `pip install .[test]`, dann `python -m pytest tests/` (Python 3.12)
- `ruff check tsm/ installer/ config.py run.py tools/updater.py`

## Sicherheit
- Die App hat bewusst keinen Login (`docs/security/risks.md`).
- Das Selbst-Update lädt und startet eine EXE. Die Adressen dafür bleiben fest auf GitHub mit https.
