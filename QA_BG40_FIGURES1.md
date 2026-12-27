# COMMERCIAL.BG40.FIGURES.1 — visual/result QA
Date: 2026-12-27 (Asia/Bangkok)
Base: COMMERCIAL.FLEXURE.UI.1, original clean ZIP SHA-256
`320ad36143ddde1bf4758a71edc9fd82c02e459df6bc08e4d1c7ad24e6dd8612`.

## Visual reference and mapping
User-supplied BG40_Final_Complete_R10.docx was reviewed, including the report's actual embedded graph images and nearby captions. This release uses the original application's shared engineering figure cards/configuration, not a replica of the CSI window.

| R10 reference | App result output |
| --- | --- |
| Ch. 5, images 50–52 (signed force envelope) | P, V2, T and M3, signed scalar extrema across actual source cases; dark blue bounds, cyan between bounds, black zero, distinct source annotations; compact 2×2 Word results. |
| Fig. 6.1, image 65 (M3 and resistance) | 6.3 default Both signed, actual selected case M3 Min–Max using confirmed compression-face sign convention; orange dashed evaluated Mr bounds; top/bottom magnitude views and 1.0 D/C chart retained. |
| Fig. 7.2–7.4, images 85–87 | Member shear-cap and dimension D/C, required transverse reinforcement and extra longitudinal Al, existing evaluated principal tension upper bound. Local joint and contact bounds use the same palette. |
| Fig. 8.1–8.4, images 89–92 | Four normal-stress graphs (top/bottom at transfer and final); case selection or reviewed-case envelopes; entered/derived compression and tension limits when common. |
| Fig. 9.1–9.2, images 93–94 | Signed transfer and final sampled displacement diagrams; actual imported lower/upper bounds and applicable adopted limits; raw displacement available in chord view. |

No source data or criteria copied from the reference report. R10's Chapter 5 individual basic load curves (images 47–49) cannot be inferred from envelope-only imports. A true coincident-state M3/P vector or unavailable directional resistance cannot be inferred from independent extrema. A single state is not a shaded envelope. Unsupported principal compression curves are not reconstructed. Gaps and cuts outside reviewed scope are retained. The line style is dashed orange rather than copying the reference's solid line convention, to distinguish criteria from demand. Diagnostic charts, geometry sketches and other non-result figures remain existing.

## Implementation
- `visualization/report_span_figures.py` adds gap-safe filled bounds, line charts, limit and governing markers, shared layout and deterministic Matplotlib Agg Word export based on the same visible traces.
- `visualization/fea_figures.py` styles force sources; `visualization/flexure_figures.py` recovers actual reviewed source min/max per exact cut; confirms against analyzed directional demand before plotting. Before/After remain distinct at the same station. No missing resistance treated as zero.
- `app.py`, member/deflection/joint/automatic-transfer UI and report generation integrate shared chart views. The Section 8 default shows both faces; cases with differing criteria must be selected individually to see their specific limits. No additional confirmation workflow.
- Report retains the source audit and calculation trace; extra Al graph may increase page count.
- Calculation solvers, project schema, requirements, original source import behavior and prior Section 4 loss workflow are unmodified.

## Test evidence
- Baseline regression after main implementation: 633 passed.
- New tests: eight automated cases including two sign conventions, authentic solver values, gaps, no invented limits, different SLS criteria, reviewed vs unavailable resistance, PNG output, and Streamlit final service Top/Bottom switching. 
- 111 focused tests passed; separate live Streamlit AppTest passed. Obsolete source-string assertion updated to require signed numeric governing annotation rather than the previous label; targeted test passed again.
- Historical source-only JSON: stage source validated and 12 actual transfer/service/ULS P/V2/T/M3 figures rendered. ULS original 2,560 records / 80 cuts. M2 not present in that old import; do not treat it as a current flexural design verification.
- Synthetic actual solver fixtures: 13 result graphs rendered in interactive form and Word-compatible PNG; inspected examples (flexure demand/resistance, stress, shear D/C and historical V2). Full synthetic Word report rendered to 22 pages; inspected representative chart pages (force, ULS flexure and SLS). This is presentation QA, not a numerical BG40 design certification.
- No Windows installation test or independent CSiBridge reanalysis. Existing source/engineering gates remain. Review actual project inputs, scope and results before engineering use.
- Final regression on the completed release source: **641 passed, 5 dependency deprecation warnings in 167.58 seconds** (pytest -n 4 -q), no failures.
