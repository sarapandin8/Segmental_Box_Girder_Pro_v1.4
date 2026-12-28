# COMMERCIAL.MATBASIS.1 — concrete material basis and tendon distinction
Base: COMMERCIAL.FLEXBENCH.1.

## Changes
- Section 1.2 normal-weight AASHTO 2020 concrete reference values: Ec under 5.4.2.4-1, fr under 5.4.2.6 (lambda=1), alpha1 and beta1 from the same 5.6.2.2 function as ULS review. ksi/MPa, kcf/kN/m³ conversions explicit. Replaces old display-only 4734 sqrt(fc) estimate.
- Existing project/measured Ec and fr retained on load by default. Select "AASHTO normal-weight estimates" once to track f′c automatically. beta1 always derived when Materials is opened with valid inputs. Manual values can be adopted again; no redundant confirm. f′ci remains independent.
- For DL unit weight outside 0.090–0.155 kcf (including BG45 24.5 kN/m³), Ec reference uses nominal 0.145 kcf K1=1, clearly marked review estimate; no extrapolation or change to actual DL gamma. A measured/project modulus can be retained instead. Section 4 Eci remains its separate linked estimate based on f′ci.
- Stored current dependent results are invalidated by existing material fingerprints when relevant inputs change. No rerun or alteration of external FEA workbook. Report material evidence includes code reference and discrepancy notes.
- Section 6.3 CSI benchmark explicitly differentiates Bonding Type from wobble k=0. Old independent ULS capacity and screening phi route unchanged.

## Actual BG45 trial — user-provided JSON retained unmodified
Changed fc and fci to 50 MPa on detached trial only, Ec nominal code estimate, fr code estimate, beta updated. Rebuilt current linked loss inputs and ran actual staged representative loss solver, independent audit and ULS P–M3 review. Used originally imported forces; new FEA or design acceptance not inferred. At 50 MPa: Ec nominal 33449.148799 MPa, fr 4.456108280 MPa, beta1 0.687405656, gamma_DL 24.5 kN/m³ (0.1559 kcf); Ec estimate uses 0.145 kcf.
- Final loss 17.059842982%; mean fpe 1157.122904892 MPa; reviewed minimum local fpe 1078.186123800 MPa.
- U2A_02 cut 45 After, station 21.7625 m, projected Aps 49280 mm², dp 2625 mm, original raw Mu 137917.0826 kN·m. Existing restricted effective phi 0.69973125, Mr bound 126350.673277 kN·m, D/C 1.091542127.
- Diagnostic sensitivity using phi=0.9, no wall multiplier, re-solve both Pu endpoints: Mr 162119.565166 kN·m, D/C 0.850712142. NOT an adopted design result, not a verified unbonded strain classification; code applicability and actual flexural mechanism need verification.
- CSI screenshot shows Bonded in Design Parameters, consistent with already verified bonded-form reverse-calculation. Wobble zero is a friction-loss setting, not a bonding-class switch. CSI Design/Rating remains a reference; no copied resistance or false PASS.
- Actual BG45 Streamlit test: load original JSON; change f′c and f′ci to 50; check retained manual Ec/fr and warning; select estimates; check Ec, fr and beta1; switch back and confirm editable values; no exception.
- Focused regression: 27 tests passed.

- Final full regression: 678 passed (fresh run after source edits).
