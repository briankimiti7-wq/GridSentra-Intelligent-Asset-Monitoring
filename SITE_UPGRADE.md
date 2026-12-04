# TECM site-workflow upgrade

This release implements the five requested operational additions and a service-specific animated walkthrough for every TECM service. SQLite remains the laptop default; PostgreSQL remains optional through configuration.

## Where to use each feature

| Feature | Open | What to provide |
|---|---|---|
| Service animations | Services → choose a service | Nothing. Every service has a different automatic walkthrough, manual-task comparison and operator benefit. |
| Real asset photographs, nameplate scans and manuals | Equipment → select asset → Files & QR | Your PNG/JPEG photographs or scans and PDF manuals, drawings or calibration certificates. |
| QR identification | Equipment → Files & QR | Nothing for an ID-only label. Configure the site URL for browser-opening QR links. |
| Electrical single-line | Single-line | An engineer-reviewed mapping of actual connectivity. The initial diagram is an explicitly unverified reference template. |
| Approved operating limits | Equipment → Limits & calibration | Instrument units, warning/critical/recovery values, persistence and the manufacturer/engineering basis. |
| Calibration reminders | Equipment → Limits & calibration; Maintenance | Due date, responsible person and calibration/certificate record. |
| Alert escalation | Settings → Alert escalation policy; Alerts → deadlines and inbox | Responsible staff or duty role, acknowledgement deadline, inspection deadline and escalation recipient. |
| Scheduled backups | Settings → Scheduled backups and restore checks | Optional schedule and backup location. Defaults to every 24 hours while the worker runs, beginning with the first eligible worker cycle. |

## 1. Real documents and asset identification

Uploads are checked for category, file extension, size and image integrity. PNG/JPEG/PDF are accepted up to 15 MB; images are limited to 32 megapixels. PDFs are checked for their PDF header and stored for download; the application does not execute PDF content or claim antivirus scanning. Use your organisation's normal document-scanning process.

Files are stored beneath `<TECM_DATA_DIR>/files/<organisation>/` with generated filenames and SHA-256 checksums. Their original names, category, author and upload time are recorded in the organisation database. A duplicate file in the same category on the same asset is not stored twice. Users can download the original file. No actual site file is fabricated by the release.

The latest uploaded **Asset photo** replaces the representative category image in Overview and Equipment. A nameplate scan or manual does not replace the photo. If an uploaded image is missing or fails its checksum, the view explicitly falls back to a representative image. Operating-principle animations continue to use representative catalogue imagery because their diagrams describe general mechanisms, not a particular installed device.

The QR PNG and printable PDF label identify the organisation and exact asset ID. With no public site URL the code contains `TECM:<organisation>:<asset ID>`; paste it into dashboard search to locate the asset within the selected scope. For browser-opening codes configure:

```dotenv
TECM_PUBLIC_URL=https://your-tecm-server.example
```

The QR then points to the configured application URL with organisation/asset query parameters. Site authentication and organisation permissions still apply. The app opens the correct substation and asset after authentication. Do not use `localhost` as a phone-accessible site address: it refers to the phone itself.

## 2. A reviewed electrical single-line diagram

The initial template shows four transformer branches, with circuit-breaker and transformer symbols, between two buses. **It is not a claim about actual site wiring.** Click a symbol to open its exact mapped asset. Condition dots reflect the selected asset's condition; line colours do not establish energisation or safe working conditions.

Download the topology JSON, map it to your site drawing, then import or edit it under Review or update site connectivity. Each asset node must reference an asset in the current substation. A node has a unique `id`, a `type` (`bus`, `asset`, `terminal`) and numeric `x`/`y` coordinates in the drawing area. Buses have `width`; asset nodes have `asset_id`; connections name the `from` and `to` node IDs. Use `label` for a short annotation.

An engineer/admin can save a draft or explicitly confirm verification against the approved site drawing and save an Approved mapping. Approval name, timestamp and audit entry are retained. Importing a JSON file alone does not approve it. No breaker control or switching command is provided.

## 3. Approved limits and calibration

An engineer/admin proposes a numeric point limit in the displayed engineering units. High limits require `recovery < warning <= critical`; low limits require `critical <= warning < recovery`. Persistence ranges from 15 seconds to 24 hours. A meaningful manufacturer or engineering reference is required.

A **Draft** does not trigger an operational alert. Explicit approval activates the version and supersedes the previous approved version for that point. Detection uses fresh Good-quality evidence and advancing samples over the configured persistence period. Alerts retain the immutable approved values, version, approver and triggering evidence. A new approval does not rewrite the evidence or recovery rule of an existing alert.

Resolution still requires acknowledgement, inspection findings and at least 60 seconds of fresh, advancing recovery evidence. Stale input or an evaluator outage resets the relevant persistence/recovery timer. A returned fault creates another alert rather than reopening the resolved record.

Illustrative category rules run only for the laptop demo source. **Site acquisition uses approved asset-specific limits.** A site asset without approved limits is shown as Unknown even if its measurements are fresh; fresh data alone is not an equipment assessment. Approval is by an authorised engineer/admin; a separate two-person approval process is not enforced in this release.

Calibration schedules store a next-due date, responsible person, optional completed date and certificate reference. Maintenance shows Overdue, Due soon (within 30 days) or Scheduled reminders in the site date context. An overdue calibration is a separate reminder; it does not silently alter measured values. Upload the associated certificate through Files & QR when available.

## 4. Responsibility, deadlines and in-app escalation

Critical and Warning policies are configured independently per substation. Default duty-role names are placeholders; replace them with the site's assigned staff or duty roles.

- Level 1: the acknowledgement deadline passes without acknowledgement. An in-app escalation is recorded for the responsible person/role.
- Level 2: the inspection deadline passes without recorded inspection findings. The escalation is recorded for the configured escalation recipient.
- Repeated worker cycles do not duplicate the same alert/level reminder. Acknowledgement and inspection satisfy their reminders; resolution closes them.

The Alerts page shows responsibility, due times, pending/overdue state and the persistent escalation inbox. The background worker runs this independently of browser sessions. Times are displayed in EAT. Existing assigned owners are retained; unassigned alerts receive the configured responsible role.

This release implements **in-app escalation**, not external email/SMS/WhatsApp delivery. No external messages are sent. A future notification integration must be configured and authorised separately.

## 5. Scheduled backups and verified restoration

The worker creates an organisation snapshot when its enabled schedule is due. The default interval is 24 hours, with an immediate first eligible run. Settings can change the interval (1–720 hours), disable scheduling, run a manual snapshot, download an archive or repeat verification. If the laptop/worker is off, the due backup runs when the worker next starts; it cannot run on a powered-off laptop.

By default snapshots are beneath `<TECM_DATA_DIR>/backups/<organisation>/`. To use a protected external destination:

```dotenv
TECM_BACKUP_DIR=D:/TECM_Backups
```

A SQLite snapshot contains the organisation database and its uploaded documents. The online SQLite backup API captures the database; every archive member has a checksum. Verification extracts into an isolated temporary directory, opens the restored database, runs integrity and foreign-key checks, checks all referenced document files against their stored checksums and reads back asset/sample/document counts. **Verified restore** is recorded only after these checks succeed. A failure is recorded and retried no more frequently than every five minutes. The working database is never replaced by a scheduled test.

The tests demonstrate recovery of uploaded photographs as well as equipment records. Actual incident recovery still requires staff, application configuration and periodic site recovery exercises. NIST's OT Backup Quick Start Guide recommends regular backup creation, testing and review during recovery exercises: https://csrc.nist.gov/pubs/sp/1339/final . This implementation follows those principles; it is not a NIST certification.

The schedule keeps archives; it does not automatically delete old recovery points. Monitor storage capacity and manage retention/offsite copies under your organisation's policy. Archives are not encrypted by this package. Protect the backup directory and storage according to your site policy. Private `.env`, site user files and the gateway inbox are not included; maintain protected copies of those separately.

### Command-line verification and restore

For a scheduled organisation archive:

```text
python manage.py verify-operations-backup D:/TECM_Backups/kengen/ARCHIVE.zip
python manage.py restore-operations-backup D:/TECM_Backups/kengen/ARCHIVE.zip C:/TECM_Restore_New
```

The destination must be a new directory. Set `TECM_DATA_DIR` to the recovered directory before starting the app; other organisation stores will need their own recovered snapshots if applicable. Existing all-organisation `manage.py backup` / `restore` commands are retained and now include uploaded asset files.

### PostgreSQL

Server backup support calls `pg_dump` for the organisation database, includes its uploaded documents, checks member checksums and checks the dump using `pg_restore --list`. Configure `TECM_PG_DUMP` and `TECM_PG_RESTORE` if those executables are outside PATH. Database passwords are passed through the child process environment, not command-line arguments.

A readable dump archive is **not** a completed restore drill. PostgreSQL runs are labelled **Restore drill pending**, not Verified restore. Before site cutover, restore into an empty, isolated test database with `pg_restore --exit-on-error --no-owner --no-acl`, verify its records/documents and run the dashboard against that test database. No PostgreSQL server was available in this environment, so server restoration has not been claimed or tested. The automatic full restore check in this release is for the ready-to-run SQLite laptop edition.

## Upgrade and rollback

1. Stop the previous application/worker and take an existing-version backup.
2. Extract the new ZIP into a separate folder; preserve your `.env`, user file and configured data directory. For a default local data folder, copy the stopped installation's complete `data` directory to the new installation.
3. Run `SETUP_TECM.bat` to install the added QR dependency, then `START_TECM.bat`.
4. Schema version 1 upgrades to version 2 by adding new tables only. Before a SQLite version-1 database is extended, a copy is created under `data/schema_backups`. Existing assets, samples, alerts and work orders are retained.
5. For rollback use the previous code with its pre-upgrade backup; do not change the version marker on an upgraded live database.

No actual site documents, approved manufacturer limits, calibration dates or verified electrical connectivity are pre-seeded. Those inputs belong to the responsible site team.
