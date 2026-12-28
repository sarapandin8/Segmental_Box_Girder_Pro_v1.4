# COMMERCIAL.FLEXRESOLVE1 — Flexure resistance trial and full-span chart

Baseline: COMMERCIAL_CHARTSTD1. Governing code basis remains AASHTO LRFD 2020, Section 5. This is a restricted PT-only uniaxial P–M3 engineering review, not a verified complete design. The prior factor 0.75 × hollow-column reduction was not an applicable blanket girder factor.

## Actual BG45 detached verification (user-provided input)

Imported 18 selected strength cases and 88 actual cuts, effective station extent 43.525 m. The original project file was not edited. In a detached verification copy, f'c and f'ci were set to 50 MPa and code-estimated concrete properties and linked loss ledger recalculated. Aps 49,280 mm²; current minimum fpe 1078.186 MPa; total loss 17.059843%. Evaluation generated 3,168 direction/cut/case rows and 1,595 directional demand rows. The all-case display has 176 face–cut positions, 60 zero-credit positions and no unknown capacity gap; no unresolved demanded row. 931 zero-credit case/cut/face values, 2,237 positive PT-only bound values. True unknowns remain gaps in other inputs.

| Same cut U2A_02 / Cut 45 After / x=21.7625 m | Factor | Mu (kN·m) | Mr (kN·m) | D/C |
|---|---:|---:|---:|---:|
| Legacy restricted trial | 0.69973125 | 137917.0826 | 126350.6733 | 1.091542 |
| 0.75 no hollow-column factor sensitivity | 0.75 | 137917.0826 | 135329.0261 | 1.019124 |
| Conditional 0.90 girder trial | 0.90 | 137917.0826 | 162119.5652 | 0.850712 |
| CSI 2014 Design/Rating at same cut | 0.90 | 144036.7247 | 203296.7844 | 0.708505 |

The app's effective resultant tendon stress at the trial governing cut is 1418.38–1419.45 MPa, compared with CSI exported 1810.840 MPa. The CSI bonded-form reverse check reproduces fps and Mr at the same cut (1810.840279 MPa, 203296.7932 kN·m); CSI Bonding Type = Bonded per user screenshot. Wobble zero is not an unbonded design setting. Different Design/Rating vs raw imported force definitions, code editions, and tendon modeling remain separate. Do NOT assume CSI resistance is a valid unbonded benchmark or copy it into app capacity.

## Scope and interpretation

- AASHTO 2020 Art. 5.5.4.2 gives 0.90 for tension-controlled unbonded PT sections; the actual extreme tensile steel net strain state per 5.6.2.1 has **not** been demonstrated in this representative external-tendon model. 0.90 is conditional, not an unconditional design factor or formal PASS. The alternative 0.75 at the same cut shows why this distinction matters. Hollow-column factor in 5.6.4.7.2c is not applied in this girder trial; actual local stability is still unresolved.
- Existing stress block and unbonded tendon stress relation (5.6.3.1.2 and its SI conversion) retained. D/C is evaluated only against a positive bound. The stringent 1.33 Mu screen is not satisfied at the governing cut; cracking moment alternative and segmental applicability still require review. Biaxial, local anchorage/deviators, joints, effective width, reinforcement and complete stability checks remain unverified.
- A zero resistance credit is an explicit nonpositive / no tensile-branch PT-only bound, NOT computed full-section zero resistance and NOT permission to ignore negative demand. A positive demand without positive resistance is unresolved. No artificial interpolation or CSI resistance replacement. Actual before/after rows retained.
- Chart defaults to all reviewed ULS combinations and signed positive-down M3, with case-correlated D/C; minimum directional capacity across selected cases is plotted independently. Plotted extrema do not constitute a single coincident case.
- Actual BG45 Word compact export generated and reopened (12 inline shapes, 57 tables); report's Figure 6.2 uses all-case chart. New PNG preview rendered and inspected; interactive browser visual inspection not performed. User project data and sample calculation results are not embedded in the release ZIP.

## Regression record

Full initial run: 682 passed, one chart style assertion failed (explicit solid line property). Fixed by setting dash=solid; focused retest including original failing assertion, current numeric evaluation and new all-case coverage test: 19 passed. Final focused testing recorded separately below. Non-calculation warnings from pytest dependency only. Tests validate code/plot/report behavior, not bridge safety acceptance.

Final focused regression on final code: 33 passed (span UI AppTest, both-face all-case coverage, shared chart/PNG, numeric audit + Word report modes, CSI benchmark). No full-suite rerun after the last presentation and sensitivity changes; the full run and targeted follow-ups are distinguished above.
