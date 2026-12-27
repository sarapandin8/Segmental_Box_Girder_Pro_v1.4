# COMMERCIAL.FLEXURE.UI.1 — QA and handoff

Baseline archive: Segmental_Box_Girder_Pro_COMMERCIAL_SMARTWORKFLOW3_clean.zip  
Baseline SHA-256: e189dd728197cafe4c324afd2697a92c8d4d823ff7cb7f4d906e404ddc90f448

## Scope and design boundaries

- Source diagnosis: existing core solver computes directional demand from the signed M3 envelope. Where the selected direction is not demanded, it does not produce a resistance or D/C result. A gap in Bottom is therefore not necessarily a missing source cut. No capacity for a non-evaluated direction is fabricated.
- Added display-only projection with original (station, cut, side) keys, measured full span, current scope and source case. Never remove Before/After identities at equal stations, substitute D/C=0 or connect missing face values. N/A cut, unresolved face result, and outside-scope region are distinct; directional data are not signed by raw local CSI M3 sign. Both view is Top positive, Bottom negative; separate views are magnitudes.
- Style: project-supplied CONCRETE_SECTION_PRO_APP_STYLE_SKILL.md, CSP_STYLE_SCREENSHOTS_REFERENCE.pdf (ULS flexure reference p.10), existing shared figure theme and view mode, 560 px plot height, horizontal legend, signed moment and positive D/C charts, 1440 × 560 PNG. Blue demand, red dashed resistance lower bound, black governing evaluated ratio, distinct cyan in combined Bottom D/C. Limit = 1.0. Native Plotly legend preserved in PNG and interactive graph.
- Section 6.3 selects case and face without changing stored calculation inputs; defaults to case with an unresolved result first, otherwise highest evaluated D/C. Exceeds and unresolved are not suppressed; within-projection is not full design acceptance. Original source results CSV and numerical audit remain accessible. Section 6.2 and QA use the existing actual-section compression block figure in a canvas container.
- No new spreadsheet/source acceptance, design formula, solver, schema, JSON migration or Word report content change. Restricted PT-only, projected P–M3 bound is not full biaxial or complete bridge-code acceptance. The report release identifier changes only.

## Verification

- Synthetic CSiBridge-like import fixture with genuine audited existing solver: 10 actual cuts, 6 with Bottom directional demand and 4 Bottom N/A, including repeated x at Before/After; Top 10 cuts, combined 10 cuts. Six PNG exports inspected at 1440 × 560 (case and mode subtitles, correct axes and colors, status markers, native legends, no interpolated middle in Bottom, no N/A markers on D/C). Synthetic values are QA-only, not a project benchmark.
- Five new regression tests: exact data mapping and no source mutation; selected direction N/A versus unresolved; entirely absent face and excluded extent; shared configuration/mode style; Streamlit AppTest JSON load and Both/Bottom/6.1/6.2/QA navigation. No browser/Windows install tested.
- Supplied historical B2_SPAN1 JSON, 2,560 ULS source records: its ULS units omit M2. Existing current design gate requires original Bridge Forces_ULS.xlsx containing M2 in kN-m for a valid review. Source-only U1A_01 has 80 distinct cut keys (78 nonnegative M3 envelopes, one with both signs, one nonpositive); this older source is not assumed to match the screenshots or the current adopted local sign/scope. No actual design result or numerical match to the user's screenshots is claimed. Original project JSON untouched. Current project with accepted complete source remains usable without special new inputs.
- Focused tests: 19 passed before visual title/annotation adjustments; final-source focused rerun: **19 passed, 1 dependency warning in 80.13s**.

## Commit summary

Standardize the Section 6 figures; make full-span directional coverage, governing data and gaps explicit while preserving the calculation and source integrity.

Full parallel regression: **633 passed, 5 warnings in 277.66s (0:04:37)**. The last presentation-only title/label placement refinements were also verified by the final focused rerun and PNG inspection.
