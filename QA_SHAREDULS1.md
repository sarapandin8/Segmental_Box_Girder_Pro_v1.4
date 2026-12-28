# COMMERCIAL.SHAREDULS1 — QA checkpoint

Base: COMMERCIAL.FLEXRESOLVE1. No private project JSON or actual user workbook is included in distribution.

## Confirmed source basis for BG45 workflow

- ULS Section 5: factored external actions + secondary prestress; primary excluded. Section 6 flexural route uses raw demands unchanged.
- Section 7: derived concrete-only actions, primary effective axial/shear/moment added exactly once. AASHTO LRFD 2020 §5.12.5.3.8b, p.5-232: primary effective longitudinal prestress shear component at factor 1.0 for alternative segmental member method.
- Final SLS: total prestress already included; no extra primary force or loss factor applied to imported SLS. Transfer unchanged. Derived results are not an independent CSiBridge rerun.
- For a verified straight aligned section (P tension-positive, local 2 up, positive M3 top compression), local primary V2 = sum(Pe_i * depth-change_i / 3D chord length_i). Loss solver's spatial stress reconstructed with jacking orientation, friction, seating and compatibility shifts; reconciled to existing saved ledger. At knots choose the true Before/After tangent. Same fixed signed offset applied to Min and Max individually; independent extrema not simultaneous. Additional primary P and M3 are derived for joint contact using centroid and eccentricity. Net V3, T, M2 must cancel to numeric tolerance; otherwise use dedicated reviewed source.
- Original source SHA retained as imported file identity; separate derived input fingerprint and per-tendon CSV. No mutation of original source. Stale losses or source mismatches block calculation rather than defaulting to zero.
- Section 7.1/7.7 UI tested with detached actual Project JSON in Streamlit AppTest: shared source is default, no uploader; advanced dedicated route displays uploader; joint CAD requirement preserved. Actual Windows deployment not run.

## Detached numerical QA — BG45 B2_SPAN2

Using user-provided actual Section 5 ULS, adopted 16 tendons, effective extent 43.525 m, 18 strength cases / 88 cuts / 2,816 rows; **trial fc and fci = 50 MPa** with linked material estimates (not an alteration of user's saved project). Same loss solver produced final aggregate Pe = 57,023.02 kN, mean loss 17.05984%. Local primary shear range −5,746.35 to +5,784.17 kN; 1,408 tendon-by-cut values. All raw row identities and SLS/transfer records unchanged. Every derived component reconciles raw + primary; T/V3/M2 unchanged. Full imported V2 extrema remained −13,650.78 / +14,093.74 kN, governed outside sample B-region. Full T extrema −6,919.75 / +10,328.68 kN.

Trial member B-region 5.93523–37.58977 m, candidate gross section parameters, phi=0.85, fpc enhancement=0, no actual rebar approved. Governing signed V2 at 37.58977 m Cut 77 After, U2A_02 Max: 11,323.684 − 5,746.354 = 5,577.330 kN. Concrete cap D/C = 0.76430; dimensional screen D/C = 0.74531. These are **numerical QA only**, not final structural design acceptance; local deviators/anchorages, dry joints, actual effective net widths, reinforcement, load basis, and all between-cut conditions remain unverified. The plot connects actual imported cuts; physical deviator jumps may lie between cuts. Do not treat the trial scope as approval of all points within it.

Word generated with 14 embedded figures and signed shear calculation. JSON serialize/reload passed; modified concrete strength made result stale; current shared route blocked until loss recalculation. Actual QA data and graphs are separate from the distributable app. No alteration to prior phi logic in Section 6 or resistance formulas in Section 7.

## Automated checks

New tests: exact one-sided kink force and moment, asymmetry rejection, out-of-span rejection, spatial extension preserves ledger, directional friction. First broad regression surfaced two legacy presentation-label expectations; preserved existing dedicated trace names and paired coverage label when both sources present, then reran.

Final regression: full suite 688 passed, one old UI text-contract assertion expected "Sections 6–9 are not yet connected"; replaced that obsolete assertion with the requested new Section 5 reuse/ULS/SLS source-basis assertions. Targeted retest of the changed UI contract, both legacy presentation contracts and five new spatial tests: 8 passed. No numerical regression observed. Final full suite not rerun after this test-only assertion update.
