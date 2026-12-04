# TECM deployment and database configuration

## SQLite first

Leave `.env` absent. `launch.py` initialises the separate organisation databases, starts the collector and opens the Streamlit application on loopback port 8520. SQLite ships with Python. The application defaults to illustrative local acquisition so it works immediately after package installation.

To keep application files separate from durable data, copy `.env.example` to `.env` and set `TECM_DATA_DIR` to an absolute directory. Do not use the same data folder concurrently from different computers or a shared network drive.

## PostgreSQL later

1. Provision the PostgreSQL server and a dedicated least-privilege application role. Create three databases owned by that role: `tecm_kengen`, `tecm_ketraco`, `tecm_kplc`. Database creation is an administrator action outside the application. Do not use a PostgreSQL superuser for TECM.
2. Install `python -m pip install -r requirements-postgres.txt` in the same environment.
3. Copy `.env.example` to `.env`. Set:

```dotenv
TECM_DATABASE_URL=postgresql+psycopg://tecm:URL_ENCODED_PASSWORD@YOUR_SERVER:5432/tecm_{organisation}?sslmode=require
TECM_DATA_DIR=C:/TECM/site-data
TECM_SOURCE=jsonl
TECM_MODE=site
TECM_USERS_FILE=C:/TECM/private/users.json
TECM_HOST=127.0.0.1
```

Use certificate verification appropriate for your installation, ideally `sslmode=verify-full` and a trusted certificate. URL-encode reserved characters in the database password. For a local server without TLS, use the connection options approved for that local installation. Keep `.env` and user files out of shared source archives.

4. Run `python manage.py init`. Tables are created through SQLAlchemy in the configured organisation databases. A missing driver, invalid URL or unavailable database is an error; TECM does not silently fall back to SQLite.
5. Set up site users below, then start `python launch.py` for a supervised local check. On a server supervise the UI and `worker.py` separately, with restart-on-failure, restricted service accounts and monitored logs.

**Switching the URL does not migrate SQLite data.** It selects a different database backend. Retain the SQLite backup. If existing history must be moved, perform a planned, verified data migration before cutover. This release does not contain a PostgreSQL history-migration utility.

## Site users and scope

The laptop profile has automatic local Engineer access. The site profile requires users and has no anonymous workspace. Generate hashes with `python manage.py password-hash` (password entry is hidden). Store a private JSON file:

```json
{
  "operator1": {
    "name": "Site Engineer",
    "password_hash": "PASTE_ARGON2_HASH_HERE",
    "role": "engineer",
    "organisations": ["KENGEN"]
  },
  "viewer1": {
    "name": "Read-only Reviewer",
    "password_hash": "PASTE_ANOTHER_ARGON2_HASH_HERE",
    "role": "viewer",
    "organisations": ["KENGEN"]
  }
}
```

Roles: viewers read scoped data; technicians record alert/work-order actions; engineers and admins also edit passports, add equipment and read the audit trail. Admin is not an organisation-scope bypass. Users are managed through this protected file, not a public registration page. Existing sessions refresh grants on rerun; removed accounts lose access. Protect the site with HTTPS and your organisation's network access controls. Local Argon2 authentication is implemented; SSO/MFA and per-substation grants are not implemented in this release. Use a suitable identity-aware reverse proxy when those are required. Do not expose laptop mode publicly.

## Connect a read-only gateway

Configure `TECM_SOURCE=jsonl` and `TECM_MODE=site`. The collector reads append-only files:

```text
<TECM_DATA_DIR>/inbox/kengen.jsonl
<TECM_DATA_DIR>/inbox/ketraco.jsonl
<TECM_DATA_DIR>/inbox/kplc.jsonl
```

Each newline-terminated JSON record contains normalised engineering units:

```json
{"event_id":"gateway-unique-000001","point":"KENGEN-MAS-TRANSFORMER-002.top_oil","observed":1796054400.0,"value":68.4,"quality":"Good"}
```

The example timestamp is only a format example: send the actual UTC epoch seconds from acquisition. Samples more than 60 seconds in the future are rejected. Use the exact point IDs exported from Settings; do not copy IDs from the design mockup. Quality must be `Good`, `Bad` or `Uncertain`. Equipment states use text; numeric points require finite numbers. Normalise scale, CT/VT ratios and units in the gateway before writing. Do not append raw unscaled registers to engineering-unit tags.

The collector records its file cursor in the organisation database. Duplicate event IDs are ignored. Out-of-order samples remain in history but do not overwrite a newer latest value. Partial final lines wait until the newline arrives. Invalid rows are quarantined into an adjacent `.rejected.jsonl` file and logged in the audit trail. Do not truncate or replace the input file in place; archive it during a stopped maintenance session and reset the `inbox_offset` state deliberately before commissioning the new file. Retain input files until their records are safely imported and backed up. On database failure the cursor transaction rolls back and the source file remains the durable buffer.

The gateway itself is external to this package: no Modbus, IEC 61850, OPC UA or vendor SCADA connection is preconfigured. There is no equipment-write/control interface. Point mappings, acquisition interval and instrument availability must be verified on site. The global stale interval defaults to 90 seconds; set it to suit the configured collection interval. Mixed-rate per-tag freshness policies require a later tag-policy extension.

## Rules and recovery

Current defaults live in `tecm/service.py` as version 1 engineering review rules. Thresholds are review examples, not manufacturer limits: top-oil >90°C / recover <85°C; DC bus <110V / recover >115V; gas density <30 / recover >32 kg/m³; bushing leakage >14 / recover <13mA; OLTC temperature >65 / recover <60°C; arrester resistive leakage >110 / recover <100µA. Cooling detection requires fan command ON, fan speed below 100rpm and a fresh rising top-oil trend; recovery fan feedback exceeds 500rpm. Detection persistence is 30 seconds with advancing samples. A cooling alert suppresses a duplicate thermal warning for the same asset.

Thresholds and instrument applicability must be reviewed for each commissioned asset. Category defaults now apply only to the illustrative laptop source. Site mode uses the versioned, approved point limits configured in Equipment → Limits & calibration; actual manufacturer-specific values must be supplied by the responsible engineer. New alerts contain immutable version/evidence snapshots. Initial local review fixtures are explicitly marked as demo evidence.

Acknowledge → inspect → repair → sustained fresh recovery → resolve. At least 60 seconds of advancing recovery samples and fresh evidence are required. Stale or invalid input cancels the recovery timer. Work-order completion does not close an alert. A returned fault creates a new alert after detection persistence.

## Services, backups and maintenance

- Supervise `python worker.py` independently from `python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8520`. Use the reverse proxy for HTTPS and permitted network access. Configure the same environment for both processes.
- Run one collector process per data directory; the OS lock handles duplicate local starts. Multi-host coordination is not implemented.
- Monitor `collector.log`, the Settings heartbeat and data-quality indicators. Logs omit connection URLs and raw credentials. A worker error is retried on the next cycle; stale sample age reveals acquisition failure.
- Numeric history retention defaults to seven days through `TECM_RETENTION_DAYS`. Audit, alert and work-order records are retained. Plan disk capacity for the configured collection volume; the demo updates rapidly for interaction.
- SQLite: `manage.py backup` / `restore` provides online per-database snapshots and guarded restore. Scheduled snapshots are now managed in Settings. PostgreSQL automation uses installed `pg_dump`/`pg_restore` tools; full server restore drills remain an explicit site commissioning step. See SITE_UPGRADE.md.
- Schema version 2 adds asset files, approved limits, calibration, topology, escalation and backup records. Version 1 upgrades additively, with a pre-upgrade SQLite copy. Unknown versions stop startup. Keep the prior ZIP and backups for rollback. Never overwrite the only current data copy while upgrading.
- Before site acceptance: verify inventory, tag mappings, clock synchronisation, units/scaling, stale-data policy, alert thresholds/persistence, scopes, gateway outage/reconnect, restart recovery, backup/restore, performance, storage capacity and supervised service startup.
