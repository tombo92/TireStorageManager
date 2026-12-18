# TireStorageManager – Hinweise für Claude Code

Windows-Desktop-App (Python 3.12, Flask, PyInstaller) mit Installer und Updater.

## Git
- Entwickelt wird auf `develop`: PRs gehen nach `develop`. Merges nach `master` bumpen die Version nach dem Branch-Präfix (README, Abschnitt Versioning), Merge nur durch Tom.

## Tests (wie in der CI)
- `pip install .[test]`
- Lint: `ruff check tsm/ installer/ config.py run.py tools/updater.py`
- `python -m pytest tests/ -v --tb=short`
- Build und Release-Tests laufen in der CI unter Windows (`pyinstaller TireStorageManager.spec`), nicht lokal.

## AI-Toolchain
Agents und Skills liegen im Submodul `.ai-toolchain` (Symlinks in `.claude/`, Hook in `.claude/settings.json`). Nach dem Clone `git submodule update --init --recursive`, dann `bash .ai-toolchain/setup.sh` und die Claude-Code-Sitzung neu starten. Ablauf: `/feature <Aufgabe>`.
