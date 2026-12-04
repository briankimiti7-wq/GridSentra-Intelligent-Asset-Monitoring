# GridSentra — Intelligent Electrical Asset Monitoring

**GridSentra** is the product identity for an intelligent electrical asset management and condition-monitoring platform. This repository currently contains the **TECM Operations** edition: a Python/Streamlit operations foundation with asset views, condition/alert workflows, maintenance records, data collection and backup/restore capabilities.

> **Status:** Operations prototype / active development  
> **Default mode:** Local laptop with SQLite  
> **Site mode:** Configurable PostgreSQL and JSONL gateway input  
> **Default local URL:** http://localhost:8520

## Purpose

GridSentra is intended to help operators manage electrical equipment information, monitor condition evidence, identify potential abnormal states, track maintenance actions and support engineering decisions. It is designed to expand across electrical power equipment rather than remain transformer-only.

The current release is an operations foundation. Field deployment still requires site-specific commissioning, gateway integration, tag mapping, engineering rules and equipment surveys.

## Current documented capabilities

- Organisation and substation selectors, plus scoped equipment, tag and alert search.
- Summary cards, priority queue, selected-asset view, thermal history and maintenance actions.
- Configurable reference inventories for KenGen, KETRACO and KPLC; these are illustrative templates, not verified installed-asset surveys.
- Transformer measurement display, separately labelled calculated indicators and equipment states; missing values remain missing.
- Instrument signal-path visualization for DGA, moisture, fan tachometer, temperature, bushing CT/IED and cabinet environmental instrumentation.
- Asset passports, equipment additions, tag-register export and asset-document uploads/QR labels.
- Alert assignment, acknowledgement, inspection and guarded resolution; recovery evidence and recurrence handling.
- Work orders, findings, due dates and shift-handover CSV.
- Trend selection and CSV export; equipment CSV, Excel and PDF exports.
- Collector/evaluator separation, input validation, duplicate suppression, quarantine, UTC acquisition timestamps and EAT trend display.
- SQLite backup and checksum/integrity-checked restore to a separate destination.
- User roles and organisation-scope checks for mutations.
- PostgreSQL configuration with separate databases per organisation.

See `VALIDATION.md`, `DEPLOYMENT.md`, `UPGRADE_NOTES.md` and `SITE_UPGRADE.md` for validation, deployment, upgrade and commissioning details, where present in the repository.

## Repository layout

```text
.
├── .streamlit/              # Streamlit configuration
├── data/                    # Local runtime data (not committed)
├── docs/                    # Documentation
├── frontend/                 # Frontend components
├── frontend_sld/             # Single-line diagram interface
├── media/                   # Static media
├── tecm/                    # Core application modules
├── tests/                    # Automated tests
├── verification/              # Verification tools/checks
├── app.py
├── launch.py
├── manage.py
├── worker.py
├── requirements.txt
├── requirements-dev.txt
├── requirements-postgres.txt
├── .env.example
└── .gitignore
```

The local `.venv/`, private `.env`, local `data/`, credentials and private user files should not be committed.

## Requirements

- Windows laptop: Python version supported by the pinned packages and project scripts.
- Git for source control.
- Internet access for initial dependency installation.
- No separate database server is required for the default SQLite laptop mode.

The existing project README identifies Python 3.15 as its Windows target. Confirm compatibility of all pinned packages and deployment environments before standardizing that version for contributors.

## Windows setup

From PowerShell in the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The documented packaged workflow is:

1. Run `SETUP_TECM.bat` once.
2. Run `START_TECM.bat`.
3. Open http://localhost:8520.

Use the project's setup script as the preferred installation path if it performs additional configuration. Keep the terminal/launcher open while running the laptop session.

## Run from VS Code

After setup, run:

```powershell
.\.venv\Scripts\python.exe launch.py
```

Alternatively, the documented launcher command is:

```powershell
python launch.py
```

On Linux/macOS, create a virtual environment, install `requirements.txt` using its Python interpreter, and run `python launch.py`. Platform-specific scripts and package compatibility should be checked before deployment.

## Configuration

Copy `.env.example` to `.env` and adjust values for the intended mode. Do not commit `.env`.

Important documented settings:

| Variable | Purpose |
|---|---|
| `TECM_MODE` | `laptop` or `site` operating mode |
| `TECM_SOURCE` | `demo` or `jsonl` source |
| `TECM_STALE_SECONDS` | Freshness threshold |
| `TECM_RETENTION_DAYS` | Retention configuration |
| `TECM_DATA_DIR` | Optional absolute runtime storage directory |
| `TECM_DATABASE_URL` | PostgreSQL connection template for site mode |
| `TECM_USERS_FILE` | Path to protected user file |
| `TECM_HOST` | Bind host; local automatic access is restricted to loopback |
| `TECM_PUBLIC_URL` | Reachable site URL for QR links |
| `TECM_BACKUP_DIR` | Optional external backup destination |
| `TECM_PG_DUMP`, `TECM_PG_RESTORE` | PostgreSQL backup utility paths |

The supplied example configuration documents SQLite laptop mode and a PostgreSQL site-mode pattern. Review and URL-encode database credentials where necessary. Never commit real credentials.

## Data and database

- SQLite is the default laptop storage.
- Database files are created under `data/`, one per organisation, unless storage is redirected.
- Application state is not stored in source files.
- Site mode can use PostgreSQL and separate organisation databases.
- JSONL input is intended for normalized events from an external read-only gateway; it does not silently substitute demo readings.
- A real deployment requires gateway commissioning, site tag mapping, engineering rules and an equipment survey.

## Backup and restore

The project README documents:

```powershell
python manage.py backup C:/TECM_Backups/tecm-backup.zip
python manage.py restore C:/TECM_Backups/tecm-backup.zip C:/TECM_Restored
```

Restore targets a new directory and is not intended to overwrite running databases. Set `TECM_DATA_DIR` to the restored directory before restarting. For a globally consistent maintenance snapshot, stop the collector and UI first. Protect `.env`, credentials and gateway inboxes separately; they are not included in the documented all-organisation backup.

## Tests and verification

Install development dependencies and run:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Review `VALIDATION.md` for reported checks and remaining commissioning work. Do not describe the platform as field-validated unless the relevant tests and site acceptance activities have actually been completed.

## Security and repository hygiene

- Keep `.env`, passwords, API keys, user records, private uploads and production databases out of Git.
- Commit only synthetic or sanitized sample data.
- Do not expose a site deployment on a public interface without appropriate authentication, TLS, authorization and operational hardening.
- Preserve organisation-level authorization checks for every data access and mutation.
- Treat diagnostic outputs as decision support and require qualified engineering review before operational action.

## Roadmap

Potential future work, subject to actual implementation and validation:

- IoT/SCADA gateway commissioning and site tag mapping.
- Expanded asset-health calculations and transparent diagnostic rules.
- Trend-based deterioration and predictive analytics.
- Additional equipment families and configurable condition indicators.
- Deployment automation, documented migrations and CI test workflows.

## Naming note

**GridSentra** is the proposed public product name. **TECM Operations** is the name used in the current edition and some existing scripts, environment variables and documentation. This README intentionally preserves those technical identifiers; renaming them should be a coordinated code/configuration migration, not a simple global text replacement.

## License

Add the license selected by the project owner before distributing or accepting external contributions.
