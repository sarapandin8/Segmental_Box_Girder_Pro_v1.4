# COMMERCIAL.TENDONLINK.1 — adopted tendon data → Prestress Losses
Date: 2026-12-28 (Asia/Bangkok).
Baseline: COMMERCIAL.BG40.LOADFIGURES.2 (latest supplied development ZIP).
Baseline SHA-256: c8862900476ab065bd3b07227961cb0e87cf01f61c1857f88f12dac07502395d.

## Workflow
- Reviewed supplied 2. Adopted tendon data.pdf (16 tendons, 8 groups, 22-T15.2, 3,080 mm²/tendon, 49,280 mm² total), and 4. Prestress losses.pdf, together with active application routes.
- Section 2.4 Adopted Tendon Data owns the actual strand/stressing schedule. Existing confirmed current schedules are reused unchanged. Source CSI area/force/profile immutable; linked count derived from nominal material area and locked CSI area, without rounding inconsistent quantities. A chosen actual supplier-area correction may commit atomically with a valid schedule save. No implicit change of nominal area.
- JackFrom identifies the stressing end, not actual stage order; L/R name matching is only a proposal. A missing actual stage arrangement must be selected once in 2.4, then saved. No repeated confirmation field; Save adopts the selected actual basis. Documented mixed sizes remain editable only there.
- Section 4 removed the duplicate tendon/strand size and stage editor. Read-only count, physical strand configuration (or clearly labeled source inference), sum of CSI Aps/Pj, stage status and trace; direct link to the correct 2.4 tab. Source/extent and actual schedule gates must pass before running. Section 4 never writes the schedule/material area.
- Prior current/stale gates and solver inputs remain; actual source changes invalidate current loss and recorded CSI final SLS trial results via existing fingerprint checks. Historical records retained. No modified engineering formulas, code basis, numerical audit thresholds, project schema or force/design/report-figure implementations.
- Remaining friction and seating coefficients, construction/load dates and documented special overrides are genuine loss inputs, not tendon size fields.

## QA verification
- Focused loss workflow and smart-workflow / navigation suite: 14 passed. The new direct-navigation tests verify a single schedule save followed by a loss calculation, explicit supplier-area correction without premature change, rejection of invalid/changed schedule without partial save, and stale-factor protection. Existing current/recorded CSI factor and navigation checks retained.
- Separate synthetic configuration matching screenshot (not actual BG45 project): 16 x 22-T15.2, 49,280 mm². Passed one end-to-end UI test covering read-only linked source before schedule adoption, confirmed schedule round-trip and all six component/QA subpages with shared setup open. No added tendon editors.
- Historical provided JSON (B2_SPAN1, 16 x 24-T15.2, 53,760 mm²): loaded via Streamlit AppTest, only 2.4 allowed edit/reconciliation, selected QA-only 140 mm² and simultaneous L/R arrangement with suggested dates, calculated in 4.1. App-proxy factor 0.90666 reproduced from previous QA. Original source JSON bytes, adopted tendon snapshot, and FEA source records unchanged. This is a software regression case, not a verified actual arrangement, actual BG45 loss result, or CSI factor.
- Full regression: 653 passed (174.39 s), 5 dependency deprecation warnings; separately added screenshot-configuration test passed (1 additional).
- No live Windows/CSiBridge reanalysis. No claim about actual BG45 results or supplier/stressing-order verification. AASHTO LRFD 2020 remains the governing basis.
