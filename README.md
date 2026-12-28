# TireStorageManager

> **Sprache / Language:** The UI supports **German** and **English**. The language can be changed in the Settings page.

A lightweight web application for managing tire and wheel storage in workshops.
Customers' wheel sets are tracked by storage position, vehicle, and season.
The application runs as a **Windows Service** and is accessible from any device in the local network via a browser — no installation required on client machines.

---

## Features

- 📦 Manage wheel sets with customer name, vehicle, position, and notes
- 🔢 **German licence-plate validation** — enforces the standard format (`ORT KK 1234`) in the browser and on the server; auto-formats on blur, rejects invalid entries before saving
- � **Extended tire details** _(optional)_ — store tyre manufacturer, size, age/DOT, season (Sommer/Winter/Allwetter), rim type (Stahl/Alu), and exchange note per wheel set; enabled via a toggle in Settings
- ⚠️ **Seasonal overdue detection** _(optional)_ — wheel sets past their seasonal exchange window are highlighted with a pulsing row and warning icon (Sommer tyres: Jan–Apr; Winter tyres: Jul–Sep; swap windows are not flagged)
- 🏷️ Season badges with icons (☀ Sommer, ❄ Winter, 🌦 Allwetter) on the wheel set list; exchange note shown as tooltip
- �🗺️ Visual storage position overview with free/occupied status
- 🔍 Full-text search and filter by customer / vehicle
- 🌙 **Dark mode** — toggled from Settings, shared across all clients
- 🗂️ **Customizable storage positions** — define your own positions from scratch via the Settings UI
- 🔄 Automatic daily database backups with configurable retention
- ♻️ Self-update mechanism via GitHub Releases
- 🖥️ Runs as a Windows Service (via [NSSM](https://nssm.cc/))
- 🖱️ Graphical installer/uninstaller — no Python required on the target machine
- 🔗 Optional desktop shortcut created during installation
- 📜 Impressum page with developer info and project links
- 🔏 Optional EXE code signing (self-signed or CA certificate)

---

## Adapting it to your business

Everything is set in the web interface, no code changes needed.

- **Storage layout** (Settings → Manage positions): define your areas (halls,
  containers, racks) with prefix, units, sides, levels and slots. A position
  code is `prefix + unit + side + level + slot`. Without your own layout the
  app uses 4 containers and 8 garage shelves. A layout that would remove an
  occupied position is not saved.
- **Licence plates** (Settings): Germany (default), Austria, Switzerland or free.
- **Title:** `TSM_APP_NAME` or the installer field.

## Backups, restore and import

- **Restore** (Backups page): pick a backup, check the number of wheel sets and
  confirm. The current state is saved first (`backups/pre_restore_*.db`).
  To move to another computer, copy a `wheel_storage_*.db` file into the
  `backups` folder there and restore it.
- **Second backup target** (Settings): every backup is also copied to a USB
  drive or network share. On Windows use `\\server\share`; mapped drive
  letters are not visible to the service. On Linux the user `tsm` needs write
  access. Problems are shown on the Backups page.
- **Import** (Backups page): CSV or Excel with customer, plate, vehicle and
  position. It shows a preview first and only adds entries.
- **Storage slip:** the QR button in the wheel set list prints a slip whose
  code opens the entry on a phone in the same network.
- **Contact data and call list** (Settings, off by default): optional phone and
  e-mail per wheel set and a list for the season change.

---

## Updates and your data

The database lives in the data directory, never next to the program. Schema
changes only add columns, and the database is copied to
`backups/pre_migration_*.db` before the first change. An older version still
opens a newer database, so rolling back is safe.

## Licence Plate Format

The German format (default):

```text
B-TB 3005          → standard plate
LOS-ZE 123         → standard plate
M-AB 1234 H        → Oldtimer (Historisch)
MIL-XY 99 E        → Electric vehicle
```

| Part | Length | Examples |
|---|---|---|
| Unterscheidungszeichen | 1–3 letters | `B`, `LOS`, `MIL` |
| Erkennungsbuchstaben | 1–2 letters | `A`, `TB`, `ZE` |
| Erkennungsziffern | 1–4 digits | `1`, `99`, `3005` |
| Suffix (optional) | `E` or `H` | Electric / Oldtimer |

**Canonical storage format:** `ORT-KK 1234` — hyphen between the two letter groups, space before the digits.

The input field auto-uppercases while typing, auto-formats on blur (inserts canonical hyphen and space), and shows a live ✓/✗ indicator.
Invalid plates are also rejected on the server before they can be saved.

---

## Quick Start (Developer)

### Prerequisites

- Python 3.12+
- Windows or Linux (macOS for development only)

### Setup

```bash
git clone https://github.com/tombo92/TireStorageManager.git
cd TireStorageManager
python -m venv .venv
source .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install .
pip install .[test]
```

### Run in development mode

```bash
python run.py --dev
```

The app will be available at `http://localhost:5000`.

### Run in production mode (Waitress)

```bash
python run.py
```

---

## Network Access

The app has **no login** and listens on all network interfaces. Everyone who
can reach the port can read and change all data, including customer names and
licence plates. This is a deliberate choice for small, trusted networks.

- Run it only in a network where you trust every device. Keep guest Wi-Fi separate.
- Never forward the port to the internet.
- Limit the port to known workstations in the Windows firewall if possible.

---

## Environment Variables

| Variable           | Default              | Description                                                 |
| ------------------ | -------------------- | ----------------------------------------------------------- |
| `TSM_APP_NAME`   | `Reifenmanager`    | Application title shown in the UI                           |
| `TSM_SECRET_KEY` | _(random)_ | Flask session secret key. If unset, a random key is created once in `TSM_DATA_DIR/secret.key` |
| `TSM_DATA_DIR`   | _(repo root)_      | Base directory for `db/`, `backups/`, `logs/`         |
| `TSM_PORT`       | `5000`             | HTTP port the server listens on                             |
| `TSM_LOG_LEVEL`  | `INFO`             | Python logging level (`DEBUG`, `INFO`, `WARNING`, …) |
| `TSM_PRERELEASE` | `0`                | Set to `1` on develop CI builds to mark as test version   |

---

## Windows Installer

The project ships a standalone **`TSM-Installer.exe`** built with PyInstaller.
It requires no Python installation on the target machine.

### Installer fields

| Field                          | Description                                                              |
| ------------------------------ | ------------------------------------------------------------------------ |
| Installationsverzeichnis       | Directory for `TireStorageManager.exe` and `nssm.exe`                |
| Datenverzeichnis               | Directory for the database, backups, and log files                       |
| HTTP Port                      | Port the web server listens on (default:`5000`)                        |
| Programmtitel                  | Custom application title shown in the UI                                 |
| Geheimer Schlüssel            | Flask session secret key for session security                            |
| Desktop-Verknüpfung erstellen | Creates a `.url` shortcut on the desktop pointing to the web interface |

The installer:

1. Creates all required directories
2. Deploys `nssm.exe` and `TireStorageManager.exe`
3. Seeds the database (if not present)
4. Adds a Windows Firewall inbound rule
5. Registers and starts a Windows Service (auto-start)
6. Creates a scheduled daily service restart at 03:00
7. Optionally creates a desktop shortcut (All Users Desktop)

The uninstaller reverses all steps and optionally keeps the data directory.
Settings (directories, port, display name) are persisted in the Windows Registry between sessions.

---

## Linux

Needs systemd and Debian 12, Raspberry Pi OS Bookworm, Ubuntu 22.04 or newer
(x86_64 or ARM64). Download the Linux ZIP for your CPU from the latest release,
unpack it and run the script:

```bash
sudo bash install-linux.sh                # options: --port, --name, --data-dir
sudo bash install-linux.sh --uninstall    # keeps the data; add --purge to delete it
```

It installs the program to `/opt/tirestoragemanager`, keeps data in
`/var/lib/tirestoragemanager`, settings in `/etc/tirestoragemanager.env`, and
runs it as the user `tsm`. Updates work as on Windows (daily restart at 03:00).
Running the script again also updates and keeps all data.

---

## Downloads

Each release has one ZIP per system: `TireStorageManager-windows-x64.zip`
(installer and app), `-linux-x86_64.zip` and `-linux-aarch64.zip` (install
script and app). The single files next to them are what installations download
when they update themselves, so keep their names.

---

## Building the EXE

```bash
# Install build dependencies
pip install pyinstaller

# Build the main application EXE
pyinstaller TireStorageManager.spec --noconfirm

# Copy into payload so the installer can bundle it
copy dist\TireStorageManager.exe payload\TireStorageManager.exe

# Build the installer EXE
pyinstaller installer/TSM-Installer.spec --noconfirm
# → dist\TSM-Installer.exe
```

### Code Signing (optional)

```powershell
# Create a self-signed certificate (once, as Administrator)
powershell -ExecutionPolicy Bypass -File tools\create_codesign_cert.ps1

# Install on target machines to trust the certificate
powershell -ExecutionPolicy Bypass -File tools\install_codesign_cert.ps1
```

CI signing is automatic when the `CODE_SIGN_PFX_BASE64` and `CODE_SIGN_PASSWORD` secrets are set in the GitHub repository.

---

## Versioning

Versions follow `MAJOR.MINOR.PATCH`.

- **Pushes to `develop`** always bump the patch version (`1.2.3` → `1.2.4`).
- **Merges into `master`** are bump-type-aware, based on the **name of the
  merged branch** (via GitHub's default "Create a merge commit" PR strategy):

  | Branch prefix | Bump | Example |
  |---|---|---|
  | `major/…`, `breaking/…` | **major** (`1.2.3` → `2.0.0`) | `major/v2-redesign` |
  | `feat/…`, `feature/…` | **minor** (`1.2.3` → `1.3.0`) | `feat/recipes` |
  | `fix/…`, `bugfix/…`, `hotfix/…` | **patch** (`1.2.3` → `1.2.4`) | `fix/installer-crash` |
  | anything else, or a direct push (no PR) | **minor** (safe default) | — |

  Detection logic lives in `tools/detect_bump_type.py` (fully unit-tested,
  no GitHub Actions dependency). Squash-merged PRs lose the branch name in
  their commit message, so they also fall back to the minor-bump default —
  prefer "Create a merge commit" for `master` PRs if you want patch or
  major bumps to take effect.

  **When to use `major/**` / `breaking/**`:** reserve this for changes that
  are not safe for an existing installation to silently auto-update into —
  a breaking database/config change, a removed feature, or a large-enough
  UI/UX overhaul that users should be made aware of before updating (the
  self-updater applies new versions automatically; a major bump is the
  signal that "this one is different"). Since the auto-updater doesn't
  currently gate on version jumps, treat the `major/**` prefix as a
  deliberate, manual decision — name the feature/release branch
  accordingly when you know ahead of time that the change qualifies, then
  merge it into `master` via a regular PR merge commit as usual. There is
  no separate manual step: `tools/bump_version.py --major` (also usable
  standalone, e.g. `python tools/bump_version.py --major`) resets both
  `MINOR` and `PATCH` to `0`, exactly like `--minor` resets `PATCH`.

---

## Running Tests

```bash
pytest tests/ -v --tb=short
```

Release Acceptance Tests are started via `tools/release_acceptance_test.py`.
Implementation is split into focused modules under `tools/rat/` (`helpers.py`, `phase1.py`, `phase2.py`, `phase345.py`).

---

## Manual Testing (Smoke Test)

`tools/smoke_test.py` is a self-contained integration test script that runs against a **live application instance** (dev server or built EXE). It covers 10 suites and 39+ checks without needing pytest.

### Quickstart — against the dev server

```bash
# 1. Start the app in one terminal
python run.py --dev

# 2. Run the smoke test in another terminal
python tools/smoke_test.py --base-url http://127.0.0.1:5000
```

### Against the built EXE

```bash
python tools/smoke_test.py \
    --base-url   http://127.0.0.1:59123 \
    --exe-path   dist\TireStorageManager.exe \
    --data-dir   C:\Temp\tsm_smoke
```

The `--exe-path` argument enables two additional suites:

| Suite | What it tests |
|---|---|
| **9 – Update + restart** | Triggers `POST /settings/update-now`, waits for the process to respawn, verifies liveness |
| **10 – Concurrency** | 20 parallel readers, 10 concurrent writers to the same position, 100-user load with latency metrics |

### Test suites

| # | Suite | Key checks |
|---|---|---|
| 1 | Core pages | HTTP 200 for every navigable page |
| 2 | Wheelset CRUD | Create / edit / delete via web UI |
| 3 | Settings | Read/write, dark-mode toggle, auto-update toggle |
| 4 | Update check API | `/api/update-check` returns valid JSON |
| 5 | Positions | Page loads, grid content present |
| 6 | Backups | Page loads, run backup, export CSV |
| 7 | Impressum | Page loads, easter-egg element present |
| 8 | Error handling | 404 on unknown ID, path traversal blocked |
| 9 | Update + restart | _(EXE mode only)_ |
| 10 | Concurrency | _(EXE mode only or `--concurrency` flag)_ |

Exit code `0` = all checks passed. Exit code `1` = one or more failures (details printed to stdout).

---

## CI/CD

The entire pipeline is defined in a single `.github/workflows/ci.yml`.

### Job flow

```mermaid
flowchart TD
    A([changes])

    subgraph TESTS [Tests - all branches]
        B[test-app]
        C[test-installer]
    end

    subgraph BUILD_APP [App Build - all branches]
        E[build-app]
        F[smoke-app]
    end

    subgraph BUILD_INST [Installer Build - all branches]
        G[build-installer]
        H[smoke-installer]
    end

    subgraph RELEASE_GATE [Release Gate - master or manual]
        I{release-test}
    end

    subgraph PUBLISH [Publish - develop and master only]
        D[bump]
        J[commit-bump]
        K([release])
    end

    A -->|app changed| B
    A -->|installer changed| C

    B -->|passed or skipped| D
    A -->|app changed| D
    B -->|passed or skipped| E
    D -->|passed or skipped| E

    E -->|passed| F

    E -->|passed| G
    F -->|passed or skipped| G
    D -->|passed or skipped| G
    G -->|passed| H

    E -->|passed| I
    F -->|passed or skipped| I
    G -->|passed or skipped| I
    H -->|passed or skipped| I

    D -->|passed| J
    E -->|passed| J
    F -->|passed or skipped| J
    G -->|passed or skipped| J
    H -->|passed or skipped| J
    C -->|passed or skipped| J
    I -->|passed or skipped| J

    J -->|passed| K

    classDef trigger fill:#e8f4f8,stroke:#3a86b4,color:#1a4a6b
    classDef tests   fill:#fef9e7,stroke:#d4ac0d,color:#7d6608
    classDef build   fill:#eafaf1,stroke:#1e8449,color:#145a32
    classDef gate    fill:#f9ebea,stroke:#cb4335,color:#7b241c
    classDef publish fill:#eaf0fb,stroke:#2e4bab,color:#1a2a6b

    class A trigger
    class B,C tests
    class E,F,G,H build
    class I gate
    class D,J,K publish
```

**Color legend:**

| Color | Group | Scope |
| ----- | ----- | ----- |
| Blue | Trigger (`changes`) | all branches and PRs |
| Yellow | Tests | all branches and PRs |
| Green | Build | all branches and PRs |
| Red | Release Gate | master PRs/pushes + manual dispatch |
| Indigo | Publish | develop + master only |

Changes to the CI workflow file itself (`.github/workflows/**`) trigger all test and build jobs automatically. The **Publish** group (bump, commit-bump, release) is skipped because those jobs require app source files to have changed.

### Coverage in CI

- `test-app` runs with `pytest-cov` and uploads `coverage.xml` as artifact `coverage-report-<run_id>`.
- `test-installer` runs with `pytest-cov` and uploads `coverage-installer.xml` as artifact `coverage-installer-report-<run_id>`.

### Job reference

| Job | Scope | Condition |
| --- | ----- | --------- |
| `changes` | all | always |
| `lint` | all | always (gates `bump`) |
| `test-app` | all | app files changed |
| `test-installer` | all | `installer/` changed |
| `bump` | develop + master | lint passed, app changed, test-app passed or skipped |
| `build-app` | all | test-app + bump passed or skipped |
| `smoke-app` | all | app changed, build-app passed |
| `build-installer` | all | build-app passed, smoke-app passed or skipped, and (`installer/` changed OR `bump` succeeded) |
| `smoke-installer` | all | installer changed, build-installer passed |
| `release-test` | master + manual | smoke-app + smoke-installer passed or skipped, build-app passed |
| `commit-bump` | develop + master | all previous passed or skipped; on master: release-test must pass |
| `release` | develop + master | commit-bump passed; pre-release on develop, official on master |

Version bump only fires when app source files change (`tsm/`, `templates/`, `static/`, `config.py`, `requirements.txt`).
Bot commits (`github-actions[bot]`) are excluded to prevent infinite loops.

---

## Project Structure

```text
TireStorageManager/
├── tsm/                    # Application package
│   ├── app.py              # Flask app factory
│   ├── models.py           # SQLAlchemy models (WheelSet, Settings, AuditLog, …)
│   ├── routes.py           # URL route handlers (module-level, registered via add_url_rule)
│   ├── db.py               # Database engine, session, auto-migration & DB helpers
│   ├── backup_manager.py   # Automatic backup logic
│   ├── positions.py        # Storage position helpers & custom position support
│   ├── layout.py           # Configurable storage layout
│   ├── plates.py           # Licence plate rules per country
│   ├── utils.py            # CSRF, resource path helpers
│   └── self_update.py      # Self-update via GitHub Releases
├── templates/              # Jinja2 HTML templates
├── static/                 # CSS and JavaScript
├── tests/                  # pytest test suite
├── tools/                  # Developer utilities (version bump, code signing, …)
│   ├── release_acceptance_test.py   # Entry point (imports from tools/rat/)
│   ├── rat/                         # Release Acceptance Test modules
│   │   ├── helpers.py               # HTTP/OS/SQLite infrastructure, test reporter
│   │   ├── phase1.py                # App EXE standalone checks (CRUD, settings, …)
│   │   ├── phase2.py                # Installer end-to-end checks
│   │   └── phase345.py              # Update flow, installer upgrade, update-check
│   └── smoke_test.py                # Live smoke test (10 suites, no pytest required)
├── payload/                # Bundled assets for the installer (nssm.exe, seed DB)
├── installer/              # Installer package
│   ├── installer_logic.py  # Pure-logic install/uninstall steps (no Tkinter)
│   ├── TSMInstaller.py     # Tkinter installer/uninstaller GUI
│   ├── linux/install.sh     # systemd installer for Linux
│   └── TSM-Installer.spec  # PyInstaller spec for the installer EXE
├── config.py               # Central configuration (reads env vars)
├── run.py                  # Application entry point (dev + prod)
└── TireStorageManager.spec # PyInstaller spec for the app EXE
```

---

## License

MIT License — see [LICENSE](LICENSE) for details.

<!-- ↑↑↓↓←→←→BA -->
