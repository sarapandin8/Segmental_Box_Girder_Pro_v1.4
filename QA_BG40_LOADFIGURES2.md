# COMMERCIAL.BG40.LOADFIGURES.2 — force result presentation QA
Date: 2026-12-28 (Asia/Bangkok).
Baseline: COMMERCIAL.BG40.FIGURES.1.
Base ZIP SHA-256: d66b8b732182fca762d912f58e487dbefb9bf824fdefcf249637525162bc27b4.

## Source and engineering boundaries
The seven user-supplied graph crops from BG40_Final_Complete_R10 establish visual reference: individual load-case P/V2/M3 curves labeled and colored consistently, cyan signed ULS P/V2/T/M3 envelopes, dark blue bounds, black zero, max/min text. New app uses actual native CSiBridge signs; it does not reproduce the original report's graphical/numerical sign discrepancy (positive label versus negative plotted M3). Native source coordinates and Before/After cuts preserved; no arbitrary steps or added endpoints. Axial and moment source values and actual imported extent are not forced to the idealized reference span.

One separate optional `load_cases` source is stored outside `stage_imports`. Parser allows true single state with optional StepType, and paired Min/Max with complete cut map. Import validates one active BridgeObj, numeric values and units, full case/step inventory, valid envelope order, unique source identities, and actual project span bounds when available. Rejected source replacements do not replace existing valid data. This optional source never modifies ULS/Transfer/SLS fingerprint or downstream calculations, and is not required for other checks. No independent basic load is inferred from combined results. No sum of nonconcurrent extrema. Net Static is plotted only if its actual combination is in the imported file.

## Implementation
- New `core/load_case_diagrams.py`: source isolation, validation, atomic replacement, saved selection.
- New `visualization/force_diagrams.py`: common numerical trace objects with matching interactive and high-resolution (240 dpi) Word graphs, user reference colors and native signs, legends outside plot data, dynamic case grouping, actual max/min box. More than nine normal cases are split into multiple sets; long labels may reduce group size. Single-state axial reference lines may use dashed styling; paired Max/Min always solid/dashed.
- `core/report_forces.py`: raw-source-based view data and selected-case bounds, standalone ULS, optional selected-case diagrams and load case report figures. Transfer/SLS remain compact. Overall ULS remains in every report even if narrower case is selected.
- 5.6 load case plotting and optional importer in 5.1; summary and component tabs of 5.2 share persisted case choice. Previously used engineering source and numerical solvers remain unchanged. Added optional presentation fields round-trip in JSON without requiring a schema revision.
- Report can add pages: all selected load cases and 4 overall ULS figures, plus 4 for a selected ULS case. Native source extrema table still shows overall ULS.

## QA
- Full automated regression: 651 passed, 5 dependency deprecation warnings (130.88s).
- After final visual spacing / group-size refinements: 51 focused tests passed (16.71s, 1 dependency warning). Ten new tests include case isolation, atomic rejection of five malformed sources, single states without StepType, actual imported Net Static, raw native signed bound and no mutation, JSON round-trip and Word 12-figure count, Streamlit AppTest selection and ULS summary. Prior force report count test deliberately expects four standalone ULS figures.
- Historical supplied JSON: existing ULS source (B2_SPAN1, 2560 rows, 80 cuts, 18 actual OutputCases) rendered all 4 graph components in screen/Word formats without reconstructing unavailable basic loads. P extrema -9456.88 / +2244.55 kN observed on plot. No numerical design acceptance asserted; historic M2 source limitation remains.
- Synthetic multiple basic cases and separate ENV_ULS_QA workbook rendered at 1440x560 and Word 240 dpi; six-page synthetic Chapter 5 document with 8 figures rendered and inspected, including visible legend after final adjustment. Missing stage notices are expected in this isolated QA sample. Synthetic data not bundled as actual project results.
- No Windows test or CSiBridge reanalysis; validated import is not proof of load factors/model/engineering design. AASHTO LRFD 2020 governing basis remains unchanged.
