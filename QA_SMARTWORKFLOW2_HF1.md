# COMMERCIAL.SMARTWORKFLOW.2.HF1 — QA and handoff

Baseline archive: Segmental_Box_Girder_Pro_COMMERCIAL_SMARTWORKFLOW2_clean.zip  
Baseline SHA-256: 319cbf9c33b5dd05838ad2b53da0aaa906e31a24fdbb816745f5455497aac0d1

## Reproduced problem
All Section 4 routes were selected correctly but delivered an identical shared calculation input screen when the linked strand schedule was unresolved. Consequently, changing tabs appeared to do nothing. A valid but outdated inline selector could also persist after navigation or project load.

## Changes
- Distinct context and inputs for General, Friction, Anchor Set, Elastic Shortening, Time-Dependent Losses, Effective Prestress and QA.
- Compact readiness message, specific source discrepancy, NOT CALCULATED / STALE status, direct link to 4.1 General and optional shared setup from component tabs.
- Current verified ledger: individual component metric and tendon tables; net elastic response distinguished from jacking-only elastic shortening; final Pe/Pj distinct from CSI handoff factor. Calculation remains shared and source verified.
- Synchronized selectors; no solver call merely to switch tabs. Existing calculation setup, source integrity checks, material correction confirmation and engineering gates remain.
- No loss equation, structural design solver, source import contract, or project JSON schema change.

## Supplied project check (B2_SPAN1)
Streamlit AppTest loaded the user's supplied source-only project and selected all seven routes successfully. Each showed its specific context; the actual linked-schedule discrepancy was visible. Imported Aps = 3,360 mm² per tendon (16 tendons); nominal strand area in Section 1.2 = 139 mm². The imported area corresponds to 24 x 140 mm², whereas 24 x 139 mm² = 3,336 mm². Confirm supplier strand properties and the actual linked schedule rather than adjusting any source automatically. Exact adopted tendon records, normalized force records, and 139 mm² material input were unchanged in the temporary QA session. No actual project loss result or engineering acceptance is asserted.

## Automated verification
- Python compilation and three new behavioral AppTests: distinct uncalculated views / blockers, current ledger navigation and reload, and stale result suppression.
- Actual-project AppTest: all seven routes passed; no source edits.
- No actual Windows installation or browser visual screenshot review. The calculation remains dependent on verified actual data and project-specific engineering validation.

## Commit summary
Restore distinct prestress-loss review pages, synchronize section selectors, surface actual strand-schedule mismatch, and retain one shared verified calculation ledger.

Final regression: `python -m pytest -q -n 4 --dist loadfile`: **624 passed in 123.21 s**. Five pre-existing AnyIO/Pytest CallSpec2 deprecation warnings; no failures.
