# COMMERCIAL.SMARTWORKFLOW.3 — QA and handoff

Baseline archive: Segmental_Box_Girder_Pro_COMMERCIAL_SMARTWORKFLOW2_HF1_clean.zip  
Baseline SHA-256: 5be128d5fa5d6ca5d28551bf71b339d001192c64299fc0aa5d5770fe88bce6b1

## Scope
- 4.1 General displays the current CSI FINAL SLS TRIAL FACTOR before the setup, with an explicit basis label, final concrete age, net final loss, distinct Pe/Pj and a two-combination CSI example. It prefers a still-current recorded trial; otherwise it computes the existing standalone app proxy. Stale result = no numeric factor. Stale recorded trial with a current loss ledger = explicitly flagged fresh app proxy, never a silently reused record.
- Consolidate actual schedule and loss input adoption into one Calculate action. Required actual stressing arrangement is selected once. Confirmed schedule/configuration is reused by default; no new review checkbox, no separate schedule save in Section 4. Advanced scope and optional CSI evidence collection remain available. Section 2.4 schedule editing is unchanged.
- Mismatched linked area can be corrected by explicit selection of the parser-reconciled actual nominal area; atomic commit of area, schedule, inputs and result only after successful mesh/time refinement and independent numerical audit. No alteration of adopted tendon Aps/Pj or FEA force sources. Unresolved actual area, missing jacking order, source/extent mismatch, undocumented advanced overrides and failed audit remain gates.
- Existing numerical equations, solver implementation, source imports, persistence schema and report calculations unchanged. No automatic CSI handoff certification; recording evidence is an optional separate step for actual-model diagnostics rather than a prerequisite for the displayed trial.

## Supplied historical project B2_SPAN1 — temporary QA only
- Original source-only JSON: 16 adopted tendons; 139 mm² nominal strand versus 3,360 mm² per tendon. Without correction, calculation is blocked even after selecting the stressing arrangement. Explicitly selecting the 140 mm² candidate unlocks calculation but does not change the project until the user calculates.
- AppTest selected the candidate area and eight simultaneous L/R stages on a temporary QA copy; used the suggested curing/SDL ages, other linked inputs and current final age of 27,000 days. The full converged independently audited calculation ran successfully with one click. 4.1/4.6 both displayed 0.90666 as APP PROXY — not CSI verified.
- This is a test of UI/transaction and representative loss model, NOT a supplier attestation, actual field stage verification, actual CSI calibration or design acceptance. Actual selected dates, relaxation values, nominal-density assumption and adopted SDL need project verification.
- Exact adopted tendon and FEA stage records unchanged. Original JSON untouched; QA-modified JSON is not bundled or returned.
- CSI UI wording checked against official online Load Combination Data and Prestress Loss Parameters help. Actual user CSiBridge v19.2.1 screen and Windows installation not tested.

## Automated verification
- Python compilation; new tests cover first-run single-action schedule calculation, current recorded/app/proxy vs stale result, mismatch selection without premature project mutation, rollback on numerical rejection and existing navigation tests.
- No visual browser/Windows installation or full project acceptance asserted. All stage/load cases and actual CSI initial response must still be checked.

## Commit summary
Make Section 4 one-click after selecting actual inputs; include a decision-first final SLS trial-factor card and precise isolated PT case scale-factor example; preserve source integrity and the transaction boundary.

Focused AppTests and transaction tests: 7 passed (one dependency warning).

Final full regression: `python -m pytest -q -n 4 --dist loadfile`: **628 passed, 5 warnings in 219.60s (0:03:39)**.
