# TireStorageManager – Hinweise für Claude Code

Windows-Anwendung zur Reifeneinlagerung (Flask, SQLite, waitress) mit eigenem Installer und Selbst-Update. Wird als Release-Datei ausgeliefert, nicht über den Homeserver betrieben.

## Git
- Default-Branch ist `master`. Nie direkt darauf pushen. Immer Branch und Pull Request, Merge nur durch Tom.
- Ein Merge auf `master` veröffentlicht ein Release, das Installationen selbst einspielen. Der Branchname bestimmt die Version (README, „Versioning“).
- Änderungen unter `[Unreleased]` in `CHANGELOG.md` eintragen.

## Tests
- `pip install .[test]`, dann `python -m pytest tests/` (Python 3.12)
- `ruff check tsm/ installer/ config.py run.py tools/updater.py`

## Sicherheit
- Die App hat bewusst keinen Login (`docs/security/risks.md`).
- Das Selbst-Update lädt und startet eine EXE. Die Adressen dafür bleiben fest auf GitHub mit https.
