# COMMERCIAL.FLEXBENCH.1 — BG45 CSI flexure benchmark

Base release: COMMERCIAL.TENDONLINK.2. No change to independent prestress, ULS, SLS, shear or other calculation engine, result fingerprints or pass/check state. The existing restricted P–M3 method remains clearly identified, not a complete flexure design.

## New workflow
Section 6.3 → CSiBridge flexure benchmark → upload an XLSX export containing both
- Bridge Super Design - Design Result Status (Entire Bridge Section)
- Bridge Super Design AASHTOLRFD14 06 - CBoxFlexure
for the active bridge and one design request, in kN, m. CSI station offset from app local station must be constant. All cuts, including Before/After duplicates, match by identity; complete CSI status, valid units and compatible source combinations are required. No upload persistence or overwrite of project JSON. Benchmark only: compare CSI Design/Rating demand envelope and CSI positive/negative resistance with all imported raw app M3 cases and the restricted app resistance where available at the raw demand-governing case. No automatic primary-prestress correction, sign transformation by magnitude, interpolation or filled missing capacities.

Exports: CSV with full original design fields and matched app cut comparison; report-style PNG; standalone compact Word benchmark report. CSI axis positive-down toggle also works in PNG and Word.

## Actual provided BG45 cross-check (28 Dec 2026)
- B2_SPAN2, 88 matched cuts, station origin shift 30.025 m, full extent 43.525 m.
- CSI and app maximum evaluated D/C at Cut 45 After, local x=21.7625 m; max moment case U2A_02.
- CSI DemandMax 144036.7247 kN·m vs app raw M3 max 137917.0826 kN·m. CSI DemandMin 58953.7126 vs app 55011.6848 kN·m.
- CSI ResistPos 203296.7844 kN·m; appraisal Mr bound 128881.408444 kN·m. Ratios 0.7085047 and 1.0701084.
- CSI fc 50 MPa, beta 0.692857, phi 0.9; app fc 60 MPa, beta .65, phi .75 × .932975 = .69973125.
- Both Aps 49280 mm² and positive midspan dp=2625 mm; CSI fps 1810.84023 MPa; app fps 1439.452–1440.666 MPa, app fpe 1096.322 and fpy 1689.9 MPa.
- Reverse substitution at this CSI cut: fpu(1−k c/dp)=1810.840279 MPa; phi Aps fps (dp−a/2)=203296.7932 kN·m. Agreement strongly identifies bonded-form equation arithmetic (AASHTO 2020 5.6.3.1.1), not confirmation of physical bonding/model setting. Actual unbonded route 5.6.3.1.2 caps fps at fpy. Do not adopt CSI bonded-form strength.
- Sensitivity only: same app inputs, phi 0.9, no wall multiplier, re-solve both P endpoints: bound 165348.462853 kN·m, D/C 0.83409958. No adoption without verifying tension-control and applicability (5.5.4.2 / 5.6.2.1), external tendon behavior, material and force definitions. No implication of design PASS.
- Benchmark Word output opened and rendered to one PDF page; chart source values checked, legend and positive-down axis visually checked. Real project files and personal workbook/license metadata are not bundled.

## Next engine milestone
Confirm actual fc in both models, tendon bonding/design parameters and whether Design/Rating demand vs raw force exports have same primary/secondary PT definitions and analysis run. Then implement/check code-consistent strain classification and section/segment-joint effects; do not calibrate phi or fpe to make CSI and app agree. Biaxial M2, reinforcement applicability and all required design checks remain outstanding.

## Final software QA
- Final full automated regression: 674 passed (fresh run after all code edits).
- Focused tests: 18 passed (including existing chart/page tests and new parser/identity checks).
- Real BG45 Streamlit AppTest: project JSON loaded, actual CSI workbook uploaded, no app exceptions/errors, 3 Plotly charts and 5 download controls; 88 matched cuts and correct reverse check/sensitivity.
