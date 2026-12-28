# COMMERCIAL.CHARTSTD.1 — unified engineering response diagrams
Baseline: COMMERCIAL.MATBASIS.1. Presentation and read-only diagrams only; no solver, material, code, JSON schema or result-cache changes.

## Scope
- Shared framed white Cartesian response charts, fine dotted grids, dark zero line, engineering station spacing, blue source traces and cyan envelope. Distinct orange capacity/limit traces and clear governing points. Existing non-quantitative engineering schematics retain geometry-appropriate axes.
- Signed M3 uses positive downward in ULS, load-case, transfer, service and combined flexure views; source magnitudes, signs, Max/Min labels, table/CSV values and D/C remain unchanged. Directional flexure magnitudes and D/C remain upright; P, V2, T, stress, displacement and other physical quantities retain their existing signs and direction.
- Flexure lower bounds are solid orange, not a general full-section design resistance. Absent/unresolved face capacity stays a gap. Governing Mu and D/C labels are separated. Chapter 6 shares the same moment trace data.
- Chapter 7.3/7.4: case-selectable native signed demand from the current dedicated member ULS source. V2 includes the existing ±phi Vn,max concrete shear cap ONLY over the reviewed B-region, not rebar-dependent design resistance. No stand-alone torsion capacity is invented; retain combined/steel requirement diagrams. Both signed charts included in Word for a current member review. If no current review, Section 7 can display a clearly source-only diagram from a validated dedicated or Section 5 ULS import; no member capacity or ratio.
- Existing load case overlays use only imported cases, ULS sheets retain overall plus selected case. No smoothing, artificial supports, substituted zeros, synthetic force pairs or fabricated missing load cases. All actual Before/After cuts retained.
- SLS normal/principal stress, transfer, joint, displacement, reinforcement, loss development and diagnostic chart styles follow the shared response format; report uses styled figures. Diagnostic-only plots stay outside adopted engineering report. Compact transfer/service four-panel report plots preserve their existing summary layout and use matching M3 axis direction.
- Export PNG/Word uses Matplotlib Agg, including the selected axis direction and governing annotations; no new browser dependency.

## QA
- Python compilation passed; focused suite 32 passed, final full regression 683 passed (7 dependency deprecation warnings).
- Exact trace comparisons against source records; tests verify Word PNG axis inversion, no input mutation, no invented torsional resistance, correct reviewed shear cap and member Word captions, gap handling and source-only UI.
- Actual BG45 source: B2_SPAN2, 18 ULS cases, 88 cuts, 0–43.525 m. Raw V2 min/max −13,650.781/+14,093.742 kN; T −6,919.745/+10,328.6848 kN·m; M3 −8,366.7365/+137,917.0826 kN·m. Read-only real-load-case workbook overlays rendered. Actual Streamlit AppTest 7.3 and 7.4 source-only fallback both passed; actual BG45 JSON contains no dedicated member review source, so no actual member capacity asserted.
- Detached 50 MPa trial (fc/fci), original imported ULS data, existing representative loss and restricted P–M3 calculation: total loss 17.059842981876272%, U2A_02 max D/C 1.091542126550804, identical to MATBASIS1 trial. This is NOT new FEA or design acceptance. User JSON unchanged.
- Visually inspected Word-export PNGs from actual BG45 V2, T, M3 load case and flexure; corrected label overlap. Interactive browser screenshot attempt unavailable due missing Chromium binary; AppTest exercised actual UI specs. Windows GUI installation is not verified.

Commit summary: Unify response diagram presentation and signed M3 axis, add source-traced member V2/T diagrams and matched report graphics without changing engineering results.
