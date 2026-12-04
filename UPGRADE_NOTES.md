# Latest operational update

See **SITE_UPGRADE.md** for the current features and database upgrade. The five recommendations listed in the earlier update below are now implemented for the SQLite edition, with actual site data to be supplied and PostgreSQL restore drills pending server commissioning.

# Equipment overview, animations and services update

## What changed

- Overview now has an equipment-category selector and an individual-asset selector inside the Selected equipment card. Every configured asset in the selected substation is available.
- The selected image, three summary readings, condition, data quality, measurement trend and equipment-condition table follow the selection. Non-transformer assets no longer display transformer-only facts or temperature units.
- Clicking the image, equipment name or Open equipment opens that exact asset's information. Explore operation opens its animation; the trend link opens its trend page. Selection is retained independently per organisation and substation.
- The transformer image is derived from the approved overview reference. Seven matching transparent representative equipment renders cover bushings, on-load tap changers, circuit breakers, CT/VT instrument transformers, surge arresters, protection IEDs and batteries/DC equipment.
- Animations is a new top-navigation tab. All eight categories have an automatically looping 20-second operating-principle sequence with realistic equipment imagery and an illustrated mechanism or signal path. No Play/Pause/Replay buttons are present. The displayed animation is explanatory and does not indicate actual equipment motion or operate equipment.
- Services is a new tab covering the five agreed TECM services, scope and deliverables. It includes a local downloadable service-enquiry draft; it sends no email or external message.
- Equipment detail pages show the corresponding representative image and operating explanation.

## Upgrade an existing laptop installation

1. Stop TECM and make a database backup with the existing installation.
2. Extract the updated ZIP into a separate folder.
3. If you want to retain existing records, copy the old installation's `data` folder into the new `TECM_Operations` folder while both applications are stopped. If `TECM_DATA_DIR` points elsewhere, retain that setting instead. Copy your private `.env` and users file only as needed; do not share them.
4. Run `SETUP_TECM.bat`, then `START_TECM.bat` from the new folder. Do not run both installations against the same databases simultaneously.
5. Open Overview, choose the equipment category and specific asset, then click the picture to verify its information. Open Animations and Services from the top bar.

The earlier imagery-only update required no schema change. The latest operational update uses the additive schema-2 upgrade described in SITE_UPGRADE.md. SQLite remains the laptop default. PostgreSQL is still selected through configuration. The ZIP contains no live database, user credentials or site-specific photos.

## Representative images

These are generated catalogue-style illustrations, not verified photographs of installed assets. Multiple assets in a category share their representative image. An individual transformer, relay or breaker may have a different manufacturer/model. Uploading and assigning actual site photos is a recommended next enhancement.

## Recommended next professional additions

| Priority | Addition | Practical benefit |
|---|---|---|
| 1 | Actual asset photographs, nameplate scans and document attachments | Engineers can identify the exact installed equipment and find its drawings and manual. |
| 1 | Per-asset limits, rule approval and calibration due dates | Thresholds and confidence reflect each instrument and equipment rating. |
| 1 | Station-level permissions, MFA/SSO and supervised service monitoring | Access and service operation fit staff responsibilities at a real site. |
| 2 | Clickable single-line diagram and feeder relationships | Staff can locate an asset electrically and see affected circuits. |
| 2 | Configured alert escalation, response deadlines and notification delivery | Critical conditions reach the responsible duty team and overdue actions are visible. |
| 2 | Scheduled backups with a recorded restore exercise | Recovery becomes a maintained operational process rather than an untested backup file. |
| 3 | Maintenance attachments, inspection photos and event-linked trends | A complete evidence trail supports fault review and follow-up. |

NIST's OT guidance provides a useful basis for secure site deployment and asset management: https://csrc.nist.gov/pubs/sp/800/82/r3/final . NIST's OT Backup Quick Start Guide recommends regular backups, testing and review during recovery exercises: https://csrc.nist.gov/pubs/sp/1339/final . These are references for the proposed future work; this release is not a certification or completed site commissioning.
