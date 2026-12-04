# TECM interface colour update — 3 December 2026

The entire interface now follows the supplied reference: royal-blue navigation and actions, white cards, a light-grey workspace and dark text. The Python/Streamlit application and existing database configuration are retained.

| Element | Colour |
| --- | --- |
| Main blue | `#0755E9` |
| Workspace background | `#F3F6FB` |
| Cards and form surfaces | `#FFFFFF` |
| Main text | `#18253B` |
| Secondary text | `#526176` |
| Borders | `#DCE4EF` |

Equipment condition remains distinct: green for Normal, amber for Warning, red for Critical, and neutral colours for Unknown/data quality. Status words remain visible alongside colour.

## Updated views

- Site sign-in, shared header, navigation and input controls.
- Overview summary cards, alerts, selected equipment, chart labels, tables and maintenance actions.
- Equipment readings, passports, files, limits and calibration forms.
- Alerts, trends, reports, maintenance, settings and Ask TECM.
- Interactive sensor paths, electrical single-line diagrams, all eight equipment animations and all five service walkthroughs.
- Showcase page framing. The existing video and equipment photographs are retained.

Shared application styles live in `tecm/theme.css`. The Streamlit light theme is configured in `.streamlit/config.toml`. Embedded components have their own matching styles because they render in separate frames.

## Upgrade an existing installation

1. Close TECM and its launcher, and back up the existing installation and organisation databases.
2. Extract this package into a separate folder. Copy its application files into your existing TECM Operations folder, including `tecm/theme.css`, both frontend folders, and `.streamlit/config.toml`.
3. Keep your existing `data` folder, `.env`, configured user file and uploaded documents. The release contains no databases or credentials.
4. Start with `START_TECM.bat`. If your browser retains the previous appearance, refresh with Ctrl+F5. This edition continues to use `http://localhost:8520` by default.

For a new installation, follow `README.md` and run `SETUP_TECM.bat` first.

## Verification

All 76 existing Python checks passed, including rendering all 12 application pages. Additional checks passed for the site sign-in form and invalid-credential handling. JavaScript DOM checks passed for all eight equipment selectors and animation loops, all five service loops, single-line navigation, empty states and escaping.

Checks ran on Linux/Python 3.12. Windows/Python 3.15 remains the intended user environment and was not available for verification here. Rendered-browser visual inspection could not be completed because a working browser executable was unavailable and its download was blocked. No public website deployment was performed.
