# COMMERCIAL.SMARTWORKFLOW.2 — QA and handoff

Baseline archive: Segmental_Box_Girder_Pro_COMMERCIAL_SMARTWORKFLOW1_clean.zip  
Baseline SHA-256: 7716d01b5de2ffece10627d269b83e0ee9b2bb887f689b946bb84b940ed20f2b

## Scope

- Project Dashboard: current-project local-check register, action links, source/criteria gaps and scoped utilization.
- Source/configuration fingerprint validation now separated from evaluation for configuration-only flexure, service stress, automatic transfer and deflection reviews.
- Dashboard does not invoke the design solvers. Saved member and joint result records are still verified in their original routes. Four configuration-only routes keep detachable display rows in the current session, not persisted engineering results. The same existing integrity rules apply; new display rows are cleared on project-load epoch and suppressed when sources/configuration change.
- Largest displayed D/C is **not** a global bridge D/C; a strict 1.33 Mu screening value is not alone a resistance failure. MPa-only exceedances are not hidden or given invented utilization ratios.
- Existing report regeneration, input schema, solver equations, import contracts and calculation templates remain unchanged. Release label in Markdown export is updated.
- No BG40 reference values or PASS are used to fill a missing current-project dashboard result.

## Tests and verification

- Baseline regression: 617 passed, one pre-existing dependency warning.
- Python compile: app.py and modified modules passed.
- Four additional automated tests: blocked solver calls on dashboard, current/stale display rows, project immutability and roundtrip, independently tracked automatic release, action classification, AppTest navigation to Section 7.1 and project-load epoch clearing.
- Supplied source-only project B2_SPAN1: 16 adopted tendons, 53,760 mm², ULS 2,560 / Transfer 80 / Final SLS 720 normalized source rows, 3,360 rows total. Exact tendon and normalized force-record roundtrip verified on a temporary copy; no numeric design result inferred and original input file not modified.
- Streamlit AppTest executed all four dashboard tabs and action-link navigation. Browser screenshot review was attempted but Chromium was not installed in this environment and its download was unavailable. No actual rendered screenshot, Windows installation or full real-project engineering acceptance is asserted.
- Existing report QA tests retained. Actual construction, CSiBridge reanalysis, reinforcement and joint resistance evidence, railway criteria and full code scope remain engineering-review gates.

## Commit summary

Add read-only project decision dashboard using source-verified member/joint records and session-local display rows; prioritize scoped exceedances, route corrective actions, and prevent implicit dashboard solver reruns without changing engineering equations or project JSON.


Final full regression command: `python -m pytest -q -n 4 --dist loadfile`. **621 passed in 50.59 s**. Five warnings are the same AnyIO/Pytest CallSpec2 deprecation emitted by controller and workers; no test failure.
