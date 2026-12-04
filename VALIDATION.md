# Verification record — services and site-workflow upgrade

**76 pytest checks passed** using Python 3.12 on Linux with the application dependencies and added QR library. The existing operations tests remain in place.

## New feature checks

- Uploaded photographs are stored by organisation/asset, deduplicated and retrieved with checksum validation. They replace the representative overview/detail image for that asset. Invalid formats, damaged images, cross-organisation access and viewer writes are rejected.
- QR payloads, PNG generation and the exact asset/substation deep link are checked. Printable PDF label generation is exercised when equipment pages render.
- Draft limits do not alert; approval activates a version. Numeric validation, supersession, approved-limit detection, guarded recovery, stale evidence and worker-outage persistence reset are checked. Site assets without approved limits are not reported as healthy merely because their data is fresh.
- Calibration records produce the expected overdue reminder and enforce permissions.
- Topology mappings validate asset scope, retain approval metadata, escape labels and generate clickable mapped asset symbols.
- Escalations are persistent, do not duplicate on repeated worker cycles and become satisfied when acknowledgement/inspection is recorded.
- Scheduled backups run by policy, include actual uploaded documents and pass an isolated restore check. A restored Store reads its assets and uploaded photo. Archive tampering and restore to an existing directory are rejected.
- The legacy all-organisation backup/restore path includes uploaded files.
- Services has five distinct automatically looping walkthroughs and operator-benefit explanations.
- The version-1 to version-2 upgrade is tested with the new tables absent, preserving existing equipment data and creating a pre-upgrade SQLite copy.
- All twelve pages render in Streamlit AppTest, including Single-line, Services, Equipment files/QR and limits/calibration views. Existing equipment selection, organisation switching, role checks, ingestion, fault workflow and export tests remain covered.

## JavaScript and process checks

`verification/site-ui.txt` records five service-animation loops, active-caption transitions, eight clickable single-line symbols and the nested component navigation bridge. `verification/equipment-ui.txt` retains checks for all eight equipment selectors, matching information links, equipment animation loops, escaping and empty states.

`verification/site-worker.txt` records an actual launcher health check, clean shutdown and prompt-free start. With no browser session open, the worker created and restore-verified one scheduled archive for each of KenGen, KETRACO and KPLC and produced ten overdue in-app escalation records in the KenGen reference data.

## Verification limits

- Windows/Python 3.15 remains the laptop target; that operating system/interpreter combination was not available here. Use the included setup/verification scripts there.
- Full rendered browser screenshot comparison and physical-camera QR scanning were not performed. Component logic is tested with DOM harnesses and page rendering with AppTest.
- A running PostgreSQL server was not available. Configuration and SQL compilation checks pass. PostgreSQL backup archive checks are implemented, but a full isolated PostgreSQL restore drill remains a site commissioning step and is never labelled Verified restore by the application.
- The release contains representative equipment imagery and a reference single-line template. Actual site photographs/documents, approved engineering limits, calibration dates, responsible people and verified wiring must be supplied by the site team.
- Escalation is in-app. No external email, SMS or other message was sent or configured.
- Scheduled backups run while the worker is running. The package does not certify compliance with NIST or replace the site's recovery exercises and security controls.

Read `SITE_UPGRADE.md` before migrating an existing installation. Run `VERIFY_DASHBOARD.bat` after setup or `python -m pytest -q` in the configured environment.
