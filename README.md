# Segmental Box Girder Pro — COMMERCIAL.CHARTSTD.1

- Consistent engineering response-diagram style: framed axes, fine grids, black zero line, blue/cyan min/max envelope, orange evaluated resistance or limit; signed M3 positive downward without changing source values.
- Section 7.3/7.4 now show actual signed V2/T demand (case or overall envelope) and the current concrete shear cap where applicable. No standalone torsional resistance is inferred. Source-only previews available before member review; Word includes reviewed member diagrams.
- Existing calculation logic, AASHTO 2020 material basis, Project JSON and limitations unchanged. Final regression 683 passed. See QA_CHARTSTD1.md.

---

# Segmental Box Girder Pro — COMMERCIAL.MATBASIS.1

- Materials: one choice between adopted project/measured Ec/fr and linked normal-weight AASHTO 2020 estimates; derived beta1 follows f′c, stage Eci remains separate. Explicit warning for nominal density Ec reference outside equation density range.
- Actual BG45 calculation checked on a detached 50 MPa trial; no external FEA modification or adopted flexural resistance change. CSI benchmark distinguishes bonding and wobble.
- See QA_MATBASIS1.md.

---

# Segmental Box Girder Pro — COMMERCIAL.FLEXBENCH.1

- Section 6.3 optional CSI Flexural Check workbook comparison (AASHTO 2014 reference versus current restricted AASHTO 2020 app review).
- 88 actual BG45 cuts reconciled; imported CSI resistance, raw app M3 envelope, app restricted bound, conditional φ=0.90 sensitivity, and CSI bonded-form reverse-check are separate. Export benchmark chart/CSV/Word. Does not substitute CSI strength or change any design engine.
- See QA_FLEXBENCH1.md for exact actual-project reconciliation, limitations and next engineering milestone.

---

# Segmental Box Girder Pro — COMMERCIAL.TENDONLINK.2

## Automatic adopted tendon schedule reconciliation

- On opening the existing Project JSON, or continuing a live session, the app repairs stale derived strand counts/CSI source caches only from the currently adopted and matching CSiBridge source. Example: a confirmed 24 × 140 mm² count per tendon stored in a schedule becomes 22 × 140 mm² when the adopted source is exactly 3,080 mm²/tendon. The current CSI Pj replaces cached Pj; imported Aps, Pj, profiles, FEA results and Materials remain unchanged.
- Preserve the actual previously confirmed, complete stressing stage map, keyed by tendon identity. A valid linked schedule must still match 1.2 Materials; an explicitly confirmed manual/mixed supplier area and diameter may differ from the generic material default. No nominal area is guessed from the parser's 140 mm² labels.
- A controlled re-adoption can retain the previously confirmed actual arrangement if the prior adopted source is available and verified to be the same object, extent, tendon identities, profiles, stressing ends and unchanged physical metadata; only strand quantity/area/jacking-force-derived properties may change. A stale fingerprint without this proof, new/missing tendon, invalid or unconfirmed arrangement, incompatible material basis, or nonintegral Aps/strand-area ratio retains the review gate in 2.4.
- The repair records a source trace and does not run a solver; prior result/CSI handoff fingerprints become stale. Go directly to 4.1 and calculate once if all other prerequisites are met. A current valid unchanged schedule is not rewritten. No duplicate Tendon data editor, repeated confirmation or change to calculation formulas.
- Full automated regression: 669 passed; 22 focused tests passed. QA-only calculation using supplied historical BG40 geometry with modified 16 × 22-T15.2 source rows reproduces the screenshot's Aps and Pj, passes independent loss audit and reloads current. It is NOT an actual BG45 calculation or CSiBridge verification. See QA_TENDONLINK2.md.
- Open existing project JSON in this version, retain original backup, and save the repaired project after calculation.

---

# Segmental Box Girder Pro — COMMERCIAL.TENDONLINK.1

## Adopted tendon data → Section 4 (single-source workflow)

- Section 2.4 → Adopted Tendon Data is the only tendon / stressing schedule editor. Existing valid saved schedules remain usable. Strand count is derived from current 1.2 nominal area and the adopted CSI Aps where exact reconciliation is possible; imported CSI Aps, Pj and profiles remain immutable.
- If no current schedule exists, select the actual stressing arrangement in 2.4 and save once. The workbook's JackFrom is not evidence of jacking order or simultaneous lock-off. If the nominal material area differs from the CSI-inferred area, review supplier data in 2.4 (or 1.2); an explicit reconciled correction and schedule save commit together. No automatic assumption or extra confirmation.
- 4.1 shows the adopted tendon count, strand configuration, total Aps/Pj and stage count (read-only) and a direct link to 2.4. No strand/count/area/diameter/stage inputs appear in any Section 4 tab. When the source is valid, calculate losses directly, with only remaining loss/construction inputs. Missing or inconsistent source data are explained and not calculated.
- Changing the adopted model or actual schedule invalidates former loss and CSI trial results through existing current-result fingerprint checks. The previous record remains historical. No calculation formula, AASHTO code basis, report layout, ULS/load-case plots, or project schema change.
- Keep existing JSON backup. Reopen it in the new version; complete missing actual stressing arrangement only once and calculate in 4.1. See QA_TENDONLINK1.md for verification and scope.

---

# Segmental Box Girder Pro — COMMERCIAL.BG40.LOADFIGURES.2

## BG40 R10 — force diagrams by load case and ULS

- **5.1 Import / Data Hub or 5.6 Load Case Diagrams:** optionally upload one separate CSiBridge Excel `Bridge Object Forces` workbook with individual actual OutputCases (e.g. DEAD, SDL, LL+IM, PS_Primary, LF, HF, TU, WS; Net Static only if it actually exists in the source). Use kN/m, one active BridgeObj, all section cuts, and preserve both Before/After and Max/Min where applicable. No repeated confirmation; an invalid replacement retains the prior source. The required ULS/Transfer/Final SLS files are unchanged.
- **5.6:** select actual cases to plot and export. P, V2, M3 and T overlay diagrams use consistent reference colors and exact case labels. A multi-valued case appears as Max solid and Min dashed, not one assumed state. Up to nine normal-length case labels per group; larger selections split into additional readable groups. Selection and source round-trip in project JSON. No factors, combination reconstruction, extrapolation or sign flips.
- **5.2:** the Summary shows four separate full-width ULS diagrams. All imported ULS cases is the default; choose any actual OutputCase for a narrower source view. It shows blue Min/Max bounds, cyan fill, zero reference, actual station range and signed extrema. The component subpages retain their source tables and follow the selected case. Only display data changes; design source and checks remain independent.
- **Word:** Chapter 5 exports all selected load-case overlays and four standalone overall ULS diagrams; if an individual ULS OutputCase is chosen, its four diagrams are additional, never replacing the overall envelope. Other stages retain compact charts. Each chart has a caption, source labels, units and trace; actual raw rows drive both app and Word. Reports may be longer than before. No new dependencies.
- The historical JSON has ULS/Transfer/SLS but no separate basic-load source. Import this optional workbook to obtain those lines. A true additive Net Static combination should be exported from CSiBridge if required; do not derive it from independent envelopes. AASHTO LRFD 2020, previous calculations, current-result integrity gates and original stage source fingerprint are unchanged.
- QA: 651 automated tests passed, followed by 51 focused final presentation tests and rendered Word visual checks. See QA_BG40_LOADFIGURES2.md. No real Windows/CSiBridge installation or reanalysis tested.

---

# Segmental Box Girder Pro — COMMERCIAL.BG40.FIGURES.1

## Analysis and design graphs — BG40 R10 figure standard

- The user-supplied `BG40_Final_Complete_R10.docx` Chapters 5–9 is the visual reference. Dark-blue bounds, translucent cyan Min–Max envelopes, orange dashed resistance/criterion lines, black zero and governing markers, engineering axis units, full cut ordering and shared Plotly figure cards are applied to the reviewed analysis/design charts.
- 5: P, V2, T, M3 source result diagrams with signed independent scalar envelopes. 6.3: the default signed Both view shows actual selected-case M3 Min/Max transformed by the confirmed compression-face sign convention and the previously evaluated directional Mr bounds; directional magnitude views remain. D/C limit 1.0 and cut-level status remain explicit.
- 7: shear/torsion limited checks, required transverse steel and extra longitudinal Al, local joint force and contact bounds. 8: separately plotted top and bottom fiber normal stress at transfer and final service, available case-specific limits, and the existing principal tension upper-bound calculation. 9: signed sampled displacement envelopes and actual adopted stage/live-load limits. Section 4's main prestress-loss curve uses the same theme.
- Word figures use the same source-backed traces and colors in compact layouts, with a separate Al graph. The report can gain space/pages from the added plot. Shared Interactive review, Report preview and PNG download are retained.
- AASHTO LRFD 2020 remains governing; the reference report's different project numbers, 2014 criteria and proprietary application window are not reused. No engineering calculation, project schema, import contract, or original data change. Missing/unevaluated data, differing load-case criteria and contextual scope remain explicit. Separate basic incremental load effects are not invented from an envelope-only import.
- Keep existing JSON backup. Reopen in the new version and use actual verified source and design inputs. See QA_BG40_FIGURES1.md for verification and limitations.

---

# Segmental Box Girder Pro — COMMERCIAL.FLEXURE.UI.1

## Section 6 — Commercial engineering figures and directional results

- 6.3 opens with the governing strength case (unresolved cases first) and Both (signed); Top compression is plotted positive and Bottom negative by display convention, not the imported CSiBridge M3 sign. Top and Bottom separately use magnitudes.
- Full span x-axis, common engineering canvas, blue demand, red dashed reviewed resistance bound, 1.0 D/C limit, governing demand and highest evaluated D/C markers, exact cut/side hover, aligned report-style title and legend, shared Interactive review / Report preview configuration, 1440 × 560 PNG.
- A direction with no demand is N/A, not zero resistance or zero utilization. Open circles at the moment baseline identify N/A cuts; missing data are not joined across gaps. Unresolved resistance is distinguished from N/A; review interval and exact cut identities remain explicit, including Before/After at the same station.
- Cut coverage, selected view status and governing trace are available on the results page. 6.1, 6.2 and QA retain the existing reviewed scope and numerical audit, with styled summary cards and a section resistance canvas. The CSV retains the solver's original result values.
- This is a read-only presentation change. The restricted PT-only P–M3 review, AASHTO LRFD 2020 design basis, source imports, project schema, loss workflow and Word report calculation content are unchanged. The old source-only project JSON has no M2; the original ULS workbook with M2 is required for a valid current review. See QA_FLEXURE_UI1.md for verification and limitations.

---

# Segmental Box Girder Pro — COMMERCIAL.SMARTWORKFLOW.3

## Section 4 — One calculation action and final SLS handoff

- 4.1 General now leads with **CSI FINAL SLS TRIAL FACTOR** (current recorded trial or automatically computed app proxy), final age, net loss and separate Pe/Pj; a missing/stale loss ledger cannot expose a numerical factor. The app proxy is not an actual CSiBridge calibration.
- At first calculation choose the actual linked or manual strand schedule and stressing arrangement, review the linked physical inputs and construction dates, then press **Calculate all prestress losses** once. No separate Section 4 schedule save or review checkbox. Previously saved current schedules/configurations are reused; advanced overrides still require their engineering reference. Source/geometry/extent and numerical audit gates remain.
- Where all imported tendon areas reconcile at the parser-inferred nominal area, the user may explicitly select that area as the actual supplier basis; the schedule and material correction are adopted only after a successful audited calculation. No automatic material correction, source area or Pj rewrite. Manual/mixed sizes and editable individual stages remain available.
- The compact CSiBridge handoff example shows the isolated initial PT case scaled in a final PT-only Linear Add combination (e.g. PS_Box Total_at 27000) and applied once at 1.0 in Final SLS, with separate DEAD/SDL. Use actual case names and applicable permanent load factors. Keep original Pj; do not apply the factor to transfer, ULS or native/manual duplicated time-dependent losses. Verify actual initial losses and reanalysed response.
- No changes to engineering equations, result schema, source import contracts or project persistence format. Optional actual CSI evidence/recording remains available in 4.6 / QA. See QA_SMARTWORKFLOW3.md.

---

# Segmental Box Girder Pro — COMMERCIAL.SMARTWORKFLOW.2.HF1

## Section 4 — Prestress loss navigation hotfix

- Each Section 4 tab now displays its own inputs, review context and, when available, results from the same verified loss ledger. Missing data and stale results are indicated explicitly; the detailed common setup is available in 4.1 and optionally from component tabs.
- Both sidebar and in-page selectors follow the same active route, including after project reload. Component navigation does not trigger a numerical calculation.
- The supplied B2_SPAN1 JSON retains its original strand material area (139 mm²), all 16 imported tendon areas (3,360 mm² each) and normalized FEA force records. The linked schedule mismatch is explained and must be resolved using the actual strand specification; no automatic source correction or numerical result is claimed.
- No loss equation, design calculation, JSON schema or source import contract has changed. See QA_SMARTWORKFLOW2_HF1.md for verification and limitations.

---

# Segmental Box Girder Pro — COMMERCIAL.SMARTWORKFLOW.2

## Decision dashboard — read-only current-project review

- Baseline: COMMERCIAL.SMARTWORKFLOW.1 (27 Dec 2026). No engineering equations, loss solvers, ULS/SLS resistance methods, project schema, or source import contracts changed.
- Project Dashboard now groups six local review routes (P–M3, member shear/torsion, typical dry joint, SLS normal/principal tension, automatic transfer, sampled displacement) with direct analysis links, highest displayed local D/C, explicit source/criterion gaps, individual exceedances, input QA and a required-action list. Reference BG40 numbers are no longer mixed into the decision dashboard. This is not a complete design acceptance or global D/C.
- Dashboard pages do not run design solvers. The previously stored member/joint records use their existing integrity checks. For the other four routes, the same source/config fingerprint checks are used without evaluating the configuration. A visit to the corresponding analysis page retains only detached display rows for the current session; no solver-result cache and no new persisted JSON fields are introduced.
- After loading JSON, a saved current configuration without session display rows is shown as CONFIRMED BASIS — OPEN REVIEW. Open its analysis workspace to recover the results using the existing confirmed inputs. A source, material, geometry or configuration change invalidates affected display rows; JSON load epoch clears the entire display register. No stale D/C or approval is displayed. Review modes, report trace and existing calculation/report behavior remain intact.
- Report / QA retains its existing source-verified regeneration behavior in this milestone; it is not converted to a session-only report or new persistence scheme. Full design verification, actual CSiBridge reanalysis and project-specific criteria remain required.
- Version is a development QA checkpoint; do not use for construction without engineering validation. See QA_SMARTWORKFLOW2.md for tests and limitations.

---

# Segmental Box Girder Pro — COMMERCIAL.SMARTWORKFLOW.1

## Enter once, calculate from the current project

- Use **Project Dashboard → Calculation workflow → Open / Calculate** to open the seven review entry points. Once a calculation basis has been confirmed and remains current, **Calculate** reuses it without repeated input or confirmation. Use **Edit calculation inputs / scope** only to revise an actual assumption. If a source changes, restore prior inputs as proposals, reconfirm applicability and recalculate. Missing actual source data, scope, code applicability and project-specific criteria remain explicit.
- Section 2.4 and Section 4 share the same actual tendon schedule. Infer integral strand counts from the locked CSI areas and current nominal strand area/diameter in 1.2. Exact area mismatch blocks a linked schedule. A 140 mm² parser-inferred nominal basis may be offered as an explicit material correction only when every imported area and inferred count reconcile; it is never assumed to be supplier data. No CSI source Aps or Pj is changed. Complete L/R name pairs (also L1/R1, etc.) are proposed as simultaneous stages and must be confirmed for actual jacking AND lock-off. Confirmed legacy schedules and mixed sizes remain supported.
- **Sections 4.1–4.6 and QA:** all seven views read one reconciled incremental loss ledger. Calculate all prestress losses from any tab. Friction, anchorage, net elastic response (with separate grouped jacking ES), creep, shrinkage, relaxation, final Pe/fpe and release ledger use the same jacking-force denominator. Source edits and actual stage dates are centralized; old diagnostic component models are not used as independent design results. The existing 80/100 and 160/200 discretization and independent audit gates are retained; failed runs do not replace the last saved result.
- Section 4.6 displays the saved current CSI trial SLS factor or unverified app proxy separately from Pe/Pj. The existing detailed handoff / section-force reconciliation remain available below; use an isolated final SLS linear PT case only, not a Pj reduction or a second application of native initial losses.
- Section 6 reuses imported strength cases, adopted actual section/tendon geometry and current minimum local final fpe. Sections 7–9 reuse saved review inputs, source references, common station extents and current geometry proposals where applicable. Gross polygon candidates for web/path bounds must be checked against actual effective net geometry and B-regions; no automatic reinforcement credit. SLS limits remain tied to actual stage/case, blank criteria = demand only. Saved concrete-only ULS and displacement sources are not re-requested. The dry-joint benchmark/contact/resistance basis and approved railway limits still require actual evidence.
- Numerical equations and Word report templates/modes are unchanged. The app does not automatically approve the engineering basis, reanalyse the CSI model, complete missing construction data or provide full ULS/code acceptance.

### QA and historical project migration

- 617 automated tests passed (612 prior + 5 new; one existing dependency deprecation warning). Streamlit AppTest exercised all Section 4 tabs, current loss recalculation, initial linked loss calculation, Section 6, member shear/torsion, joint envelope, SLS, automatic transfer and displacement quick recalculation, edit screens, dashboard navigation and saved JSON. No Windows installation test.
- Historical BG45 B2_SPAN2 source-only JSON: all 16 tendon records, 49,280 mm² and 3,696 normalized FEA rows round-trip exactly. Detected prior Section 1.2 nominal area of 139 mm² versus 3,080 mm² per tendon / inferred 22 strands = 140 mm². Tested explicit source correction and grouped 8-stage schedule, then successful Section 4 calculation on a temporary QA copy using the proposed dates/model assumptions. No numerical BG45 design loss or final design approval is asserted; actual user project/inputs, CSiBridge reanalysis and project-specific acceptance still require review. The historic JSON was not modified or bundled.
- Keep your existing JSON backup; open it in the new app, confirm genuine missing source items, calculate and save the project again. Current reviewed data is reused; source or model changes invalidate affected results rather than silently using old results.

---

# Segmental Box Girder Pro — COMMERCIAL.AUTODESIGNINPUTS.1

## Compact, source-linked design inputs

- Section 6.1 proposes all available factored strength cases, the active cut/tendon extent, adopted section geometry, imported FEA source identity and current reconciled Section 4 effective tendon stress. A matching recorded model-run reference is reused if available; otherwise workbook identity is shown, not a fabricated model-run attestation. It uses a single scoped confirmation and clearly lists genuine blockers before enabling Calculate. Advanced scope, force conventions, manual inputs and source references are expandable.
- A single enclosed void permits a conservative **geometry-only candidate** for maximum clear wall length / minimum ligament thickness, computed from the adopted polygon. It is not a code-specific slenderness calculation: confirm that it bounds actual wall clear lengths and effective net thickness. Reduced effective flange width, unmodelled local geometry, variable-wall and unsupported slenderness cases are not silently accepted. Full-width use, simply supported span, tendon projection, actual sign conventions, load-case roles and PT-only scope remain reviewed assumptions.
- Section 8.1 reuses source references, extent and section proposal for the compact service-stress form. Stress criteria remain explicitly selected by the engineer; blank criteria yield demand only. Source changes invalidate affected results. Previously saved projects retain their tendon data and force records; legacy input configurations remain supported.
- On historical BG45 source-only JSON, the 18 actual strength cases are proposed, 16 tendons and 3,696 normalized force rows retained, and the geometry-only wall ratio candidate is 17.681. A missing current effective-stress ledger remains a visible blocker rather than a guessed result. Legacy support labels conflicting with the actual analysis extent are flagged. No BG45 ULS capacity or design acceptance is inferred.
- No change to prestress-loss numerical equations, flexure resistance equations, shear/torsion or joint calculations. The existing restricted uniaxial PT-only review is not a full ULS design, and the new compact workflow is not a bypass of engineering validation.
- QA: focused tests, Streamlit AppTest with source-complete synthetic and historical BG45 data, and synthetic Word exports in all three modes (26 / 30 / 34 pages; no text boxes outside page bounds). Actual Windows installation and actual project design acceptance remain outstanding.

---

# Segmental Box Girder Pro — COMMERCIAL.AUTOTRANSFER.1

## Automatic transfer-stage web principal tension

- Section 8.2 adds a separate automatic release screen: use the adopted actual tendon profile extent, gross concrete geometry, self-weight from density and area, material data, and the current reconciled immediate-loss ledger. Compute concrete axial force, vertical shear and longitudinal bending from spatial tendon forces after friction, seating and elastic shortening, before SDL and time-dependent losses. Account for the signed vertical prestress component once. No additional transfer-result workbook is required; an existing matching concrete-only CSiBridge case may optionally be compared at actual cut stations and sides, for diagnostics only.
- Restricted to a reviewed symmetric single-cell prismatic simply supported release model with profile ends coinciding with support axes, centred uniform self-weight and no additional loading or restraint. The one-end stressing paths must be centreline or mirrored and have matching forces and stressing stages. Actual release assumptions, B-region intervals, minimum effective web thickness, and supplemental transverse/shear bounds require engineering confirmation. Exclude unmodelled local, anchorage, diaphragm, deviator and joint regions. Unsupported cases are blocked, not assigned arbitrary zero forces or losses.
- Compute conservative interval bounds using spatial post-lock-off tendon forces and gravity extrema, gross longitudinal stress and maximum first moment Q. Check the principal stress eigenvalue and SI arithmetic independently; the resulting interval bound is not a pointwise stress distribution through each web or a full staged-construction analysis. The normal-weight early-age fci criterion remains a screening option; manual approved limit or demand-only remains available.
- Saved results are separate from imported transfer/service results and become stale when their sources change. No alteration to the existing final loss solver, CSiBridge handoff, imported resultants or project schema. Optional comparison is not a substitute for stage applicability review. The common report snapshot, Word (all three modes), Markdown and CSV include the separate automatic result, governing interval and calculation trace.
- QA: 605 tests passed (588 prior + 17 new), one dependency deprecation warning. AppTest exercised the automatic calculation without FEA, generated all three report modes, and verified stale-result handling. Synthetic Word reports rendered in Compact/Standard/Detailed, 16/20/24 pages respectively; all 60 pages checked for out-of-page text and representative calculation pages visually reviewed. These are not actual complete BG45 reports.
- Historical BG45 source-only JSON roundtrip retains the original 16 tendons, 49,280 mm² and 3,696 normalized force rows; no current reconciled release-loss ledger is present in that historical source-only file, so calculation is blocked until current project data are validated. No numerical BG45 design result inferred. Other project and Windows acceptance gates remain outstanding. Intermediate development checkpoint, not construction-ready approval.

---

# Segmental Box Girder Pro — COMMERCIAL.CLOSEOUTCHECKS.1

## Engineering closeout checks and paired CSiBridge source audit

- Section 7.7: add optional independent **transfer-stage dry-joint contact screening** alongside ULS and final service. Use actual matching Section 5 transfer force records, reviewed gross net concrete section and centroidal moment signs, interval endpoints on imported cuts, stage-specific positive minimum and maximum compression limits, and documented allowance for between-cut/local effects. This is a restricted gross-elastic contact screen, not a joint opening/contact redistribution solver or an erection history. If any enabled contact screen fails, do not compare shear-key resistance. Transfer compression is not substituted into ULS capacity. Missing optional stages explicitly remain unassessed; require actual stage properties and approved project criteria before engineering acceptance. Dry-joint benchmark remains based on the legacy segmental guide, not approval under LRFD 2020.
- Section 8: per actual transfer/service case, select manual limit/demand-only or the explicitly confirmed normal-weight AASHTO LRFD 2020 Art. 5.9.2.3.3 principal web tensile stress limit (0.110 lambda sqrt(fc in ksi), ksi). Convert to MPa with an independent SI check, require lambda = 1 confirmation and a valid strength range. Use actual reviewed fci for a conservative early-age transfer-screen substitution; final service uses fc. This transfer substitution is a screening assumption, not a claim to have checked all erection stages. Actual applicability, age and case mapping must be confirmed; there is no automatic mapping by load-case name. Stricter project-specific limits remain available manually. The underlying restricted B-region stress bound and its limitations remain unchanged. Source cross-check: ASBI Design Manual for Concrete Segmental Bridges (2025), §4.4.2.1, and published engineering discussion of LRFD 9th Ed. principal tensile limits. Verify the governing adopted standard and amendments before design use.
- Section 5/7/Report QA: audit paired tendon-inclusive (flexure) and dedicated concrete-only (member/joint shear/torsion) ULS files read-only. Compare actual case names/types, cut identity, station (rounded to 1 nm), Before/After, step type and source state; show matched and unmatched counts plus examples by case. No silent case aliases or force subtraction. Different scope requires explanation; matched row identities alone never prove force roles, model/run provenance or combinations. Missing/invalid sources and identical force-role conflict remain explicit. No local design proof is promoted to full-bridge acceptance.
- All three Word modes maintain spreadsheet-style formulas/substitutions, stage-specific contact and derived criterion trace, source coverage table, common QA summary and consistent source status in Markdown/CSV. Previously saved JSON remains compatible; no project schema change, no recalculation of historical unverified BG45 resistance or loss factors. BG45 source-only roundtrip retains 16 tendons, 49,280 mm² and 3,696 exact normalized force rows. BG45 paired ULS source remains missing in the historical source-only project.
- AppTest exercised principal preset and transfer-contact calculation buttons using separate synthetic projects. Generated Word in Compact/Standard/Detailed (19/24/25 pages for synthetic principal-only project, not an actual complete BG45 report) and a Standard joint report (23 pages). All 91 rendered pages checked for out-of-page text blocks; representative new calculation and source-audit pages inspected visually. No approval or design values inferred for BG45.
- Full regression: 588 passed (570 prior + 18 new); focused subset 82 passed. One dependency deprecation warning and existing Streamlit legacy width notices only. Development checkpoint; do not install every intermediate version.
- Next validation gates: actual BG45 reinforcement and drawing revision reconciliation, documented project-approved dry-joint resistance/contact criteria and applicable effective key areas, separately exported concrete-only ULS + provenance of all load/stage sources, final CSiBridge prestress rerun and full project serviceability/displacement criteria; independent validation of local transverse/biaxial/diaphragm/deviator/anchorage checks or explicit exclusion with separate calculation. Windows installation and real project acceptance tests outstanding. No construction-ready claim.

---

# Segmental Box Girder Pro — COMMERCIAL.MAINCHECKS.1

## Major-check coverage: web principal tension and stage displacement

- Section 8 now optionally evaluates web principal tension for a **confirmed symmetric single-cell, prismatic, gross-section B-region** using the current concrete-only transfer/service review. Compute maximum net first moment Q above the centroidal neutral axis automatically from the adopted outer and void geometry, independently reconcile clipping vs. width integration, then combine conservative absolute V2/T shear-flow bounds and reviewed transverse/additional shear-stress bounds with the existing full-perimeter longitudinal stress bound. Use consistent kN/m-to-N/mm conversion and the larger plane-stress principal eigenvalue (tension positive). Preserve actual case, cut, station, side and original source rows. Independent SI-unit calculations and matrix eigenvalue arithmetic are checked at every case/cut. Independent component maxima are not simultaneous stresses.
- Method context: ASBI Design Manual for Concrete Segmental Bridges (2025), section 4.4.2.1, discusses service principal tension, combined vertical shear/torsion and effective web thickness (including applicable duct reductions). This implementation deliberately bounds rather than calculates the exact stress at every web height. The minimum effective thickness and median flow area, transverse and additional shear-stress bounds (including V3), case-specific approved limit and applicable project/code clause must be entered/reviewed; no assumed AASHTO 2020 acceptance or default limit. Nonzero V3 without a reviewed positive additional shear bound is blocked. Excludes local/distortional/diaphragm/deviator/joint effects, unless applicable bounded components are independently established within the confirmed region; no separate local capacity check. Missing criterion is demand only, never pass.
- Section 9 keeps incremental LL+impact deflection separate. Optional positive upward and downward maximum displacement criteria for each actual transfer, final sustained, and total service case use the same confirmed sampled datum as the reviewed displacements. Unchecked directions remain explicit; final sustained may not be inferred from total service. No additional deflection or time-dependent solver and no automatic railway limit.
- Common QA Summary, Word, Markdown and CSV now explicitly display the 1.33 Mu strict flexural resistance screen (Mcr alternative and applicability unverified), lateral V3 demand without capacity, principal tension comparisons, and optional stage displacement criteria. Word includes governing-case principal tension plots and spreadsheet-style calculation traces plus stage displacement substitutions in all three modes. Legacy current normal-stress and LL records remain readable with added scope marked unassessed. No project schema revision; no change to tendon import, loss model, ULS resistance equations, or existing force sources.
- BG45 old source JSON roundtrip: same 16 adopted tendons and 3,696 normalized force rows. Previously adopted polygon Qmax = 3.077999524 m³ from two consistent integration methods; geometry/source preservation QA ONLY, not a reconciled as-built geometry or actual BG45 principal-stress result. No actual project limits, capacity, or design acceptance invented. Actual DXF-vs-polygon depth, reinforcement, independent dry-joint resistance basis, final reanalysis and complete railway displacement sources remain to be verified.
- Full regression: 570 tests passed (547 previous + 23 new), one pre-existing dependency deprecation warning. Streamlit AppTest exercised SLS source calculation, transfer/service result pages, QA, displacement calculation and all three report export modes with a synthetic box and displacement fixture. Material revision invalidated prepared files. Final-format synthetic-only Word reports generated and rendered for Compact/Standard/Detailed (22/27/28 pages for this intentionally partial synthetic project, not a final BG45 page estimate). New pages visually reviewed; no block outside page bounds. Existing Streamlit width deprecation warnings may appear.
- Development checkpoint; **not for construction**. Do not install every interim version. Remaining mandatory engineering validation includes actual joint geometry/contact and approved dry-joint criteria, reinforcement, biaxial and local/transverse resistance, project-specific serviceability requirements and actual CSiBridge result reconciliation. Windows installation and real full-project acceptance not yet performed.

---

# Segmental Box Girder Pro — COMMERCIAL.EXPORTVALIDATION.1

## End-to-end report export and revision integrity

- Report / QA > Export now has an explicit **Prepare calculation report** action before download. It produces Word, Markdown summary and an Excel-readable CSV register together, from one current review snapshot. Opening the page or changing a format does not eagerly create Word charts. Prepared bytes are session-local, not saved to project JSON. Any change in project content, selected format, or JSON load epoch clears the old download and requires preparation again. The snapshot fingerprint is included in all three prepared files; it identifies data, not engineering approval.
- The Markdown summary now uses the same report-verified loss ledger, local reviewed criteria and analysis-run reconciliation as Word rather than the former separate legacy/reference summary. CSV retains unrounded numeric values and distinct units, blank unknown metrics, run references and snapshot identity; text fields that could be interpreted as spreadsheet formulae are escaped. No numerical equations, resistance model, source-import logic or project schema changed.
- Original BG45 tendon workbook: 16 tendons, total area 49,280 mm²; reconstructed tendon-model fingerprint reconciles with the saved source. Reparsed original ULS (2,816 rows), transfer (88 rows), final SLS (792 rows) workbooks against the saved source JSON: all 3,696 normalized force records match exactly, 88 cut identities per stage. Actual imported layout extent remains 43.525 m, not nominal span. This verifies data preservation only; the historical source file still lacks current verified loss/actual resistance and service review results.
- AppTest exercises the real pending JSON loader and export UI with the historical BG45 source plus a synthetic fixture with five current Chapter 6–9 reviews; all three report modes generated, mode switch/reload/material edit withholds stale download. Separate synthetic current-loss, recorded trial factor and reanalysis fixture verified across all modes. None of these synthetic cases is an actual BG45 design value.
- Rendered nine QA-only Word documents to PDF (three modes × three datasets). Compared original 51-page BG45 reference page geometry, margins, heading colors/sizes and plot conventions; no historical report figures/result values substituted. Word retains template-derived styling, not identical pagination. Counts Compact/Standard/Detailed: BG45 source-only 15/20/29; synthetic current Chapter 6–9 reviews 29/34/35; separate synthetic loss-only review 16/22/24. Identical spreadsheet-style substitution rows across modes for each dataset (27, 83 and 50 respectively). All 224 rendered pages checked for outside-page content blocks; representative pages visually inspected. Fixed final-stage deflection heading so its missing-camber note, first graph and caption share a page in every synthetic mode. These are partial-project QA page counts; not final complete-project estimates.
- QA: 546 full-regression tests passed (539 prior + 7 new); one additional current-loss/handoff bundle test passed separately (547 distinct tests passed in total). Existing dependency deprecation warning only; Streamlit may show legacy width deprecation notices. Windows installation and actual project-wide design validation are outstanding, including approved dry-joint basis, actual reinforcement, concrete-only/run evidence, deflection source and complete code scope. Not for construction; user need not install this interim build.

---

# Segmental Box Girder Pro — COMMERCIAL.DESIGNINTEGRATION.1

## Design review integration and source reconciliation

- Add a common read-only Design Review Summary to the app QA Summary, Report Preview, CSV and the beginning of the English Word report. Show source readiness and governing local checks in Chapters 6–9, including coverage, case/station/cut/side, missing criteria, unresolved capacity, and separate dry-joint shear-key/contact checks. Do not label missing or stale values as zero or PASS; zero-tension criteria retain MPa rather than an artificial ratio. No global D/C and no construction-ready status.
- All three report modes retain the same source/criteria/result summary. Current module reviews are shared with the chapter detail rather than recomputed independently by report rendering. Calculation and resistance equations remain unchanged.
- Record normalized analysis payload fingerprints in addition to the original workbook hashes for the three-stage CSiBridge handoff. Changed normalized data cannot retain an earlier reanalysis attestation. Legacy attestations require reconfirmation; existing imported tendon, section and FEA data remain intact. Compare run references across current modules; matching reference text is not proof of actual analysis. Dedicated concrete-only and displacement sources require separate evidence. Manual fpe and a saved trial factor are not automatically reconciled to applied CSI prestress.
- Historical BG45 JSON roundtrip preserved adopted tendons and all three force data sources. The historical file has no current report-verified loss, trial factor or Chapter 6–9 review results. No BG40 fallback, no suggested project D/C or BG45 acceptance conclusion. Actual reinforcement, geometry/contact reconciliation, full code scope and actual load/displacement/run evidence remain outstanding.
- QA: 539 automated tests passed (530 previous + 9 integration tests); synthetic current-module fixture produces 14 local-review rows before UI; same summary tables in all three report modes; historical BG45 JSON source preservation verified. Streamlit AppTest exercised QA Summary, Report Preview and Export without exceptions; synthetic Word summary excerpt rendered and inspected as two pages. One dependency deprecation warning and existing Streamlit width deprecation notices.
- Development checkpoint only. No installation requested; Windows installation and actual end-to-end project validation are not yet performed. Not for construction.

---

# Segmental Box Girder Pro — COMMERCIAL.SERVICEABILITYAUDIT.1

## Chapters 8–9 — independent SLS stress and sampled displacement arithmetic audit

- Existing concrete-only gross-section elastic normal stress model unchanged. Each reviewed transfer/service case/cut is independently checked by a closed-form centroidal inertia inverse and enumeration of all component-box corners at the outer vertices. Reconcile full perimeter and top/bottom extreme-elevation bounds, coefficients, component source rows and numerical substitution. A disagreement withholds the review.
- Ranking now separates compression D/C, positive-allowable tension D/C, and zero-tension positive stress excess in MPa. Never divide by zero or treat an unchecked case as passing. Use case-specific limits; maximum absolute stress need not control utilization.
- Plot selected case and full outer perimeter / top extreme elevation / bottom extreme elevation, maintaining original station and Before/After order. Global extreme-y vertices are not the entirety of a sloped slab. Word retains both extreme elevation charts and full-perimeter charts, governing stress and case-specific criterion calculation sheets, source trace and limitations in all three report modes.
- Deflection keeps the source-gated transfer / final service / incremental live + impact roles and optional final sustained camber. Verify support-relative bounds by independent enumeration of ordinate combinations, exact support self-subtraction, extrema and LL D/C; retain the original raw bound overlay (toggle in legend), support values and Excel source row ledger. No extra time-dependent deflection solver, no fabricated L/N or live displacement. If the checked direction has zero demand, report zero without an invented governing nonzero ordinate.
- New numerical policy requires reconfirmation and recalculation of saved Chapter 8–9 review results; existing valid displacement workbook mappings and original project / tendon / FEA JSON data remain in place. This upgrade does not alter any engineering equations or automatic design-code criteria.
- Historical BG45 file tested only as unverified QA geometry/force data with arbitrary review inputs: 54/88 cuts, 8 cases, 432 groups, 29,700 vertex/corner calculations, maximum stress discrepancy 7.11e-15 MPa. No BG45 acceptance result; exact material and source applicability still require project confirmation. Synthetic-only displacement fixture: 12 samples, 26 corner combinations, 0 mm discrepancy; the hypothetical 30/25 = 1.2 LL D/C is a test, NOT a project result. Actual displacement export not supplied.
- CSiBridge transfer and service forces and displacement role/line/units/run must be confirmed from actual source. Independent arithmetic checks are not code validation, staged analysis, joint/contact/plate stress or railway serviceability approval. No design certification.
- QA: final full regression 530 automated tests passed (515 prior + 15 new); 59 focused tests passed; Streamlit AppTest verified Chapter 8/9 result and QA pages and Report Export. All three report modes generated; final 9-page Chapter 8/9 QA excerpt rendered and inspected, no clipping seen. One dependency deprecation warning and existing Streamlit width deprecation notices.
- Installation not requested yet.

---

# Segmental Box Girder Pro — COMMERCIAL.SHEARTORSIONAUDIT.1

## Chapter 7 — independent member and dry-joint arithmetic audit

- Retain existing restricted, symmetric single-cell B-region alternative AASHTO LRFD 2020 member screen and separate typical-joint benchmark. No change to underlying resistance equations, design factors, prestress losses, imported project data or acceptance scope.
- Reconcile every reviewed member case/cut with independent US customary arithmetic, enumerating signed component corners and converting to SI; verify minimum steel, shear cap, dimension interaction, Av/s, At/s, additional Al, provided reinforcement, governing source row and Before/After identity. Numeric discrepancies, inverted envelopes or incorrect source states prevent a saved result.
- Verify joint global independent-maxima sum against all case/cut corner bounds; plot local diagnostic values against the unchanged global bound. No reduced demand adopted; no global slab-key shear credit. Independently check elastic gross-section normal stress at all vertices/load corners and both key resistance arithmetic/area ledgers. No nonlinear contact or code validation.
- CAD bounding depth and width compared with adopted section values. A difference greater than 1 mm is a review trigger (not a design tolerance); require specific reconciliation evidence before comparing key resistance. Demand-only still available. Actual BG45 CAD recognizes 16 type-C candidates per web at drawing fc=50 MPa, CAD width 11200 mm/depth 3151.6 mm vs saved polygon 11200/3050 mm. Datum/geometry difference is unresolved, not an automatic correction. Example reinforcement drawing is not BG45.
- Historical BG45 source exercised in a QA-only copy, with hypothetical geometry/input and force role, not verified concrete-only ULS. Member 58/88 cuts, 18 cases, 1,044 case/cut groups and 6,728 independent corners; joint 88 cuts, 18 cases, 1,584 groups and 10,208 corners. No BG45 resistance comparison performed. Synthetic member and dry-joint fixture independently checks both web resistance, combined steel and both ULS/service contact; no design result.
- Streamlit: actual cut-side order, selected-case charts, CSV source rows and independent checks; Section 7.5 shows current member requirements separately from CAD recognition. English report retains spreadsheet-style equations/substitutions and numerical trace in all 3 modes. No automatic actual bar adoption.
- Saved member and joint review versions advanced; recalculate against confirmed current inputs. Existing JSON schema unchanged. Separate externally established/project-approved dry joint resistance still required; the legacy Guide comparison is not LRFD 2020 approval. Full code applicability, lateral shear, transverse bending, D-regions, nonlinear contact and actual available reinforcement remain outside this limited screen.
- Public cross-check: FHWA HIF-22-025 §4.4.2 and ASBI Design Manual (2025) §4.4.2.2 describe the alternative segmental member procedure; they do not establish the actual project inputs or independently validate every code equation. No wholesale code change.
- QA: 515 automated tests passed (500 prior + 15 additional tests); 68 focused member/joint tests passed; Streamlit AppTest exercised 7.1–7.5, 7.7 and QA preview; synthetic seven-page Chapter 7 Word output rendered and inspected. One dependency deprecation warning. No final design acceptance.
- Installation not requested yet.

---

# Segmental Box Girder Pro — COMMERCIAL.FLEXUREAUDIT.1

## Chapter 6 — independent numeric audit and governing section visualization

- Preserve the existing restricted PT-only major-axis P–M3 resistance model, signed component envelope policy, chosen screening factors and source confirmation requirements. No new engineering equation or blanket AASHTO compliance claim.
- Independently clip the actual normalized outer polygon and voids at each axial endpoint compression-block depth, compute signed shoelace area and first moment, reproduce concrete/tendon equilibrium and endpoint moment, then reconcile the existing lower bound using independent interval product extrema. Numeric discrepancies or missed bracketed roots withhold the whole review; a physically unresolved endpoint remains unresolved, not zero or PASS.
- Strengthened linked minimum fpe check: reconcile per-tendon inventory, adopted area, mean final stress and final force; reject nonpositive or greater-than-mean sampled minimum. Still a saved sampled minimum, not an independently validated local minimum or accepted design value.
- Excel/CSV trace, governing case table, per-selected-case Mu vs Mr graph and D/C plot; Before/After section-cut identities and missing/unresolved ordinates retained (no fabricated zero or interpolation). Word Chapter 6 adds the governing case demand/resistance and net-section figure with a, c, d0 and equivalent dp; compression block figures represent axial endpoints, not actual tendon locations or concurrent force states. All three Word modes retain the same governing calculation sheets, audit counts and limitations.
- Prior saved ULS flexure review policy is now stale and requires explicit recalculation. Other workflows and project JSON schema unchanged.
- Numerical tests use exact rectangular equilibrium roots (incl. steel cap), inclined/concave/void clipping, deliberately corrupted solver, missing roots, source ledger and mode-invariance checks. Historical BG45 source snapshot exercised in a QA-only copy with hypothetical review settings (50 MPa and 1100 MPa representative fpe, 54 of 88 cuts, 18 selected cases, 972 calculation rows, 1,620 distinct solved endpoints, 918 checked bounds). No actual BG45 strength conclusion, no adopted changes to project JSON. Actual CSI output semantics and prestress state have not been confirmed. Biaxial, bonded rebar, joint flexure, ultimate tendon geometry and code applicability remain outstanding.
- QA: 500 automated tests passed (486 prior + 14 focused new cases); 31 focused flexure tests passed; Streamlit QA exercised Sections 6.1–6.3 and report preview; actual Word generator exercised and four-page Chapter 6 QA output rendered/visually inspected. Numerical model checks only; no design certification.
- Installation not requested yet.

---

# Segmental Box Girder Pro — COMMERCIAL.REPORTMODES.1

## Word export format selector (development checkpoint)

- Export page offers Compact Report, Standard Design Report (default), and Detailed Report. Each mode uses the same saved data, validated calculation-sheet values, strength/service checks and source-gate logic. The selection is presentation-only and does not modify the project JSON.
- Compact uses continuous chapter flow after the contents page, and shows system component means plus final force and loss for each tendon instead of the full individual component ledger. All governing calculation sheets, figures, case review summaries and engineering limitations are preserved.
- Standard retains the existing nine chapter report and complete individual tendon component ledger plus milestone age history.
- Detailed adds every saved time-step history row (when the loss gate passes), and an appendix with exact, independently bounded force extrema by imported output case for each source-integrity-ready stage, with cut/side/step/Excel row. No simultaneous vectors or engineering approval implied.
- Planning ranges for a completed representative report: Compact 25–30, Standard 40–50, Detailed 60–80 pages. These are estimates, not fixed output or clipping rules. Available cases, checks and Word pagination determine length. Current incomplete review may be shorter.
- QA: 486 regression tests passed (481 prior + 5 focused mode tests); 24 focused final-layout tests passed; Streamlit export selector tested in all three modes. Incomplete BG45 snapshot rendered 13/18/27 pages for Compact/Standard/Detailed respectively (not completed design). No calculation engine or design acceptance change. No installation requested yet.

---

# Segmental Box Girder Pro — COMMERCIAL.REPORTRESULTS.1

## Chapters 4–5 — report loss trace and actual force diagrams (development checkpoint)

- Chapter 4 uses the current audited representative external/unbonded PT solver result, with an additional report-only reconciliation of per-tendon imported Pj, Aps, jack group, six signed loss components, release and final forces, area-weighted stresses, force-based percentages, and saved time history. Missing, stale or inconsistent data withhold report loss and factor; no legacy benchmark substituted.
- Separate 4.2 friction/3D chord mean and independent far-end diagnostic, 4.3 seating compatibility, 4.4 simultaneous jack group trace and net elastic/permanent-load decomposition, 4.5 existing material-function equations/substitutions, creep/shrinkage/approximate relaxation mean loss and actual saved time-step history, 4.6 tendon/component ledgers and total loss plus release/final force and internal numerical reconciliation. Derived report quantities do not change solver precision or engine.
- 4.7 records only a current, reconciled linear SLS trial factor, distinguishing app proxy, entered CSI tendon totals, and CSI section-force proxy; section proxy is not a tendon-force match. Original jack force and separately modeled initial losses remain unchanged. No reanalysis certification.
- Chapter 5 directly recomputes signed per-cut scalar bounds from validated saved Bridge Object Forces rows, not cached envelope values. Each available stage (ULS, transfer, final SLS) has a compact 2×2 P/V2/T/M3 figure and extrema table with source case/step/Excel row and Before/After identities. Additional report guards reject wrong bridge/role, missing or reversed case/step, source-row duplicates, inconsistent extent or nonfinite data. Same-station cuts are retained. No cross-stage subtraction, force scaling, interpolation or simultaneous vector inferred from envelopes. Native axes, signs and units remain as exported; stage source integrity does not establish actual tendon inclusion, load composition or model correctness.
- Real saved BG45 source-review candidate exercised: 88 cuts per stage, 43.525 m extent, 18 ULS cases, one single-state transfer case, seven final-service cases; no current confirmed BG45 loss value in this snapshot. Synthetic four-tendon/two-jack-stage loss example generated independently with nonzero friction/anchor/creep/shrinkage/relaxation and permanent load; separate Word previews are not design deliverables or packaged project data.
- QA: all 481 automated tests passed (463 prior + 18 focused report tests); full regression and render/visual review. No change to physical calculation engines, source schema, load values or design acceptance. See docs/REPORT_FORMAT_STANDARD.md. No installation requested yet.

---

# Segmental Box Girder Pro — COMMERCIAL.REPORTINPUTS.1

## Chapters 1–3 — report input and source trace (development checkpoint)

- Chapter 1: saved project code/material registers and unit weights, archived/included SDL schedule with spreadsheet-style totals and explicit difference from entered FEA SDL, existing rail and wind helper results with numerical substitutions, seismic inputs (not a seismic calculation), and actual current import case list grouped by stage and response type. Case names do not establish load-factor definitions or approval; manual/unsupported or invalid helper routes are not represented as verified calculations.
- Chapter 2: nominal span, independent imported cut extents, stored FEA-model descriptions/support schedule and contradiction flags; locked tendon source, actual imported elevation/plan coordinates, area and force register, JackFrom, confirmed strand size and simultaneous stressing order if available, file trace. No fabricated CSI screenshot, inferred geometry, confirmed strand count, bearing station or interpolation of an unrecognized nonlinear profile.
- Chapter 3: stored dimensions and numeric reconciliation of adopted gross polygon properties; true-aspect concrete section with voids and centroid, signed component polygon terms and spreadsheet-style area/centroid/inertia/section-modulus calculation. J and AS2 are stored separately; no inference of effective shear/torsion geometry or local capacity.
- No changes to project schema, underlying loss/strength/FEA engines or saved engineering inputs. The source-review BG45 snapshot exercise flags stored concrete/material basis requiring review (60 MPa in that snapshot versus 50 MPa described for actual BG45), stale right-support label at 40 m, inconsistent internal/external tendon metadata, and scheduled double-track SDL 92.99 vs entered FEA SDL 100 kN/m. Actual source extent 43.525 m is retained independently of the 45 m nominal span. No approval or new design result inferred. Current FEA import source-integrity readiness is not an engineering review.
- QA: all 463 automated tests passed (449 prior + 14 focused chapter-source/presentation tests); private saved BG45 candidate Word rendering and visual review. Sample report is separate, not included in distribution. See docs/REPORT_FORMAT_STANDARD.md. User installation not requested yet.

---

# Segmental Box Girder Pro — COMMERCIAL.REPORTCALCSHEET.1

## Spreadsheet-style report calculation sheets (development checkpoint)

- Native editable Word tables with a consistent five-column calculation / formula / substitution / result / unit format, fixed widths, repeated headers, non-splitting rows and highlighted, right-aligned numeric results. Preserve the BG45 visual profile, Tahoma, nine chapters, chart styling, case/source trace and review disclaimers. This is not a live Excel workbook.
- Applied to the available current-result prestress summary and trial handoff, governing flexure equilibrium and lower resistance bound, member shear/torsion limits and reinforcement requirements, dry-joint action/contact/resistance comparison, SLS stress components and deflection limit/chord/utilization. Code references remain in the corresponding sections. Distinct governing cases and source-gated unavailable checks remain explicit; no unverified engineering formula or capacity added.
- Calculations continue at existing engine precision; printed substitutions and results are rounded for readability. Nothing changed in the calculation engines, project schema, source gates or saved engineering values. The new presentation does not certify design or add missing detailed loss derivations.
- QA: 449 automated tests passed (442 prior + 7 focused new presentation tests); updated deflection assertion checks the structured governing row instead of the former prose. Six synthetic module cases were exported through the actual Word generator, and a three-page independent synthetic sample was rendered and visually inspected. Sample is separate, not a BG45 result and not included in the distribution.
- See docs/REPORT_FORMAT_STANDARD.md. No installation requested yet.

---

# Segmental Box Girder Pro — COMMERCIAL.DEFLECTIONREVIEW.1

## Section 9 — development checkpoint (not an installation or final design milestone)

- Separate explicit Excel mapping for transfer total, final sustained net camber (optional), final service total, and incremental railway live load + required impact. Support signed single states, wide Min/Max columns and long Min/Max rows; explicit station/response units and sign; original Excel rows and file hash. Multiple cases by role. Reject misleading obvious force/tendon tables, ambiguous duplicates, incomplete/reversed envelopes, duplicate role histories/cases and wrong bridge/run/line. Exact duplicate rows retain provenance. Actual CSiBridge 2017 displacement export not yet received, so native layout compatibility remains unverified.
- Actual common bearing station samples and separately confirmed design span; no automatic use of 45 m nominal or 43.525 m section-cut extent. Confirm datum, actual load compositions (including effective PT and dynamic factor exactly once), case coverage, maximum sample gap, project criterion L/N or mm and applicable direction. No assumed L/800. No interpolation to missing supports. Support-chord adjustment uses mathematically conservative interval bounds over independent extrema and exact endpoint self subtraction; no fictitious simultaneous deflected shapes. The app neither subtracts unrelated envelopes nor adds prestress or unmodeled creep/shrinkage.
- Section 9 UI and Report / QA present sampled signed curves, upward/downward extrema, applicable LL D/C, original source rows and CSV; Chapter 9 mirrors the supplied report's heading structure and includes equations, substitution, limits and source trace. Case/geometry/load or source changes invalidate the saved review; no stale result or legacy BG40 figure is exported. No result when the actual data are absent.
- See docs/DEFLECTION_CSI_IMPORT.md for workflow and CSI reference. Scope excludes a staged-analysis deflection solver, actual construction camber, differential track displacement/twist, rotation, dynamic comfort and between-sample guarantee. Transfer/service camber is descriptive only in this route. Full design acceptance remains outstanding.
- QA: 442 automated tests passed, including 32 additional focused cases, including independent interval corner checks, unit and sign conversion, incomplete/ambiguous source guards, criteria/staleness and JSON/Word. Actual BG45 project context with solely synthetic five-station displacement workbooks was exercised through Streamlit upload, mapping, calculation, navigation, JSON reload and Chapter 9 Word rendering. No actual BG45 displacement, bearing stations, criterion, or result adopted. Private workbooks/project/QA report excluded. Prior PT, joint and member calculation engines unchanged.

---

# Segmental Box Girder Pro — COMMERCIAL.JOINTCONTACT_MEMBER.1

## Development checkpoint — not a final design or installation milestone

- 7.7 Dry Joint review: gross-section normal-compression bounds at actual before/after section cuts, across each selected ULS case and separately confirmed final-service cases. Verify both moment signs, net polygon, actual resultants, approved compression limits and between-cut coverage. Positive compression only; if the lower/upper bound does not meet the approved screen, joint resistance is withheld. Independent Min/Max component bounds are not concurrent states. No local nonlinear opening/contact solver; D-regions, special joints, and geometry transitions require separate assessment.
- The key-only legacy dry-joint resistance route is a restricted benchmark requiring separately approved project basis, effective failure-plane areas, positive contact and confirmed group/resistance factors; no unapproved AASHTO 2020 dry-joint resistance claim or smooth-face friction credit. Demand-only and externally approved resistance routes remain separate. DXF recognition alone is not a resistance check.
- Dedicated ULS concrete-only source (Include Tendon Forces OFF), with explicit source/axis/load-factor confirmation, is shared by 7.1–7.7. Section 5 flexure source is separate (Include Tendon Forces ON). Duplicate file SHA or identical force records block both 7 member/joint calculation routes; filename changes do not bypass this safeguard. The prior BG45 ULS workbook triggered the conflict; its actual tendon inclusion is not verified. Obtain the dedicated ULS concrete-only source later; do not assume its force basis from its filename.
- 7.1–7.4 adds restricted member shear–torsion requirements per AASHTO LRFD 2020 Art. 5.12.5.3.8c–e, 5.7.2.5–6 (normal-weight symmetric, closed single-cell B-regions only). No assumed positive fpc or beneficial Vp; confirm conservative lower/upper geometry bounds including ducts/openings, effective PT included once at factor 1, and approved phi. Uses actual V2/T at each cut/case with conservative independent extrema, concrete shear cap, combined dimensional screen, minimum shear steel, required transverse Av/s and At/s and additional perimeter Al, strict spacing screen. V3 is reported, not checked. Actual effective available steel may be compared only after review of anchorage, continuity and concurrent demands. No PT reinforcement credit or additional longitudinal steel credit across dry joints without continuity. No automatic assignment from the 60 MPa reference drawing to BG45 (50 MPa).
- Word report Chapter 7 includes engineering source trace, explicit calculation scope and assumptions, member formulae, demand/limit diagrams and numerical substitution, key geometry, joint contact bounds, and resistance-withholding explanation. JSON preserves recorded configurations and fingerprints; source changes invalidate prior calculations. Existing prestress loss and approved handoff policies unchanged.
- QA: 410 automated tests passed, including 53 focused joint and member tests; independent US customary conversion, invalid input and stale-result tests, duplicate source guard, separate actual-file Streamlit/JSON/Word QA using hypothetical confirmations. Real BG45 DXF geometry and historical ULS data exercised, but input source role and actual material/stage/geometry/steel assumptions were NOT certified. No actual BG45 joint capacity or member D/C adopted. No private DXF/Excel/JSON input or QA report included in the distributable.
- Still pending: complete deflection review and report integration, required real data, additional local and lateral shear checks, joint contact and resistance/design-basis verification, full code detailing, and end-to-end engineering validation. Do not use the checkpoint to release structural designs.

---

# Segmental Box Girder Pro — COMMERCIAL.REPORTFORMAT.1

- Initial Word formatting checkpoint: A4, asymmetric margins, Tahoma, blue chapter/section headings, compact neutral tables, reference-style header and nine original chapter titles.
- Four full-width signed SLS fiber diagrams using blue outlines, pale cyan fill, neutral grid and zero baseline. Orange signed limits when all case limits are common; no fabricated CSI controls or screenshots.
- The reference DOCX is not bundled; no sample numeric values, old FEA images or stored PASS claims copied. Remaining report sections/engineering checks are marked pending.
- Format checkpoint only; not a complete design report or installation milestone.

# Segmental Box Girder Pro — COMMERCIAL.JOINTENVELOPE.1

## New in JOINTENVELOPE.1
- 7.7 Typical joint demand envelope: independent absolute V2, V3 and T maxima; reviewed conservative per-web bounds; no manual list of typical joints.
- Dedicated concrete-only ULS workbook without replacing the flexure source. Existing source maxima remain preview-only until explicitly verified.
- Dry joint: legacy 1999 Guide key-only benchmark, only with separately approved project-specific basis, confirmed positive contact, group and resistance factors. No smooth-surface friction credit; no LRFD 2020 dry-joint compliance claim. Optional external factored resistance or demand-only mode.
- Word and JSON retain source, bounds, reference and D/C review. Any source/project change invalidates the saved result. Member shear/torsion, local and construction joint checks remain pending.
- QA: 375 automated tests passed (19 new tests); private BG45 DXF and ULS workbook exercised through Streamlit, dedicated import, JSON roundtrip and Word generation with explicitly hypothetical QA confirmations. No actual final joint D/C was adopted.

## Previous release: Section 7 drawing geometry review (historical notes)

- Install/update dependencies using `python -m pip install -r requirements.txt`, including ezdxf. Run the existing Streamlit app as before.
- Section 7.5 Reinforcement: upload a DXF, select actual coordinate units against a known dimension, and use the CAD symbol block name (default st50). Recognizes one named TYPICAL CROSS SECTION and its S-Section L4 outline. Counts unique graphical inserts within that view; coincident points deduplicated with source handles preserved. Removes unrelated views. Zone suggestions are geometric, not adopted functional reinforcement classifications. DB/RB callouts are shown as unassigned annotation candidates; bar size, spacing, effective legs, development and continuity are not inferred or fed into strength.
- Section 7.6 Segmental Joints / Shear Keys: upload the layout and detail DXFs, explicitly choose drawing coordinate unit. Recognizes one TYPICAL SHEAR KEY LAYOUT and titled Detail A/B/C/D and Section A-A through D-D. Parses rectangular tip/base pairs, stepped key projection, nested/mirrored blocks in world coordinates, and web count-dimension annotations. Distinguishes slab keys by elevation; this is a drawing-convention adapter, not universal CAD interpretation. Unsupported or ambiguous patterns require separate mapping/review. Some base contours in the layout are split into line/polyline entities: report the missing complete base contours; base dimensions come from the detail file. Visual confirmation and revision required.
- Actual BG45 drawing tests: KN-CS-3001 / 3002 identify TYPE BG45 and fc=50 MPa; A 4, B 8, C 32, D 4 = 48 keys per joint face, the two independent web dimension labels specify 16 at 150 mm each. Key C base 359.813 × 100 mm, tip 334.852 × 49.993 mm, projection 35 mm; web base footprint 1.1514 m². This is not a resistance area; no slab-key global vertical shear credit. Overall outline bbox height is 3151.6 mm including transverse surface shape, not a replacement for nominal section depth. Six tips lack matching complete base polylines in layout.
- Separate 60 MPa reinforcement sample: 202 inserts, 201 distinct positions, distinct drawing from BG45. Both sets have INSUNITS=4 (mm) but coordinate and dimension magnitudes consistent with metres; explicit scale confirmation required. Never treat an arbitrary bar count as As or Av/s.
- Save reviewed drawing evidence to Project JSON with role (actual/reference), filename/SHA-256, source handles, scale, outline/point data, reviewed scope/revision and fingerprint. Actual shear-key geometry adoption is blocked if drawing fc/type does not match the active project or recognition warnings are unresolved. Reference data remains separate; no actual reinforcement adoption. Project or section basis changes invalidate actual geometry review. Import does not modify the existing tendons, losses, materials, section properties or FEA. Word review report includes actual reviewed key geometry and trace; reference examples are excluded from design quantities. CSV position trace provided.
- The historical BG45 QA JSON still has fc=60 MPa, fci=60 MPa. The user confirmed actual BG45 fc=50 MPa: update 1.2 Materials and independently confirm actual stressing strength/modulus and dependent inputs, then re-evaluate losses, CSI model/factor, section actions and previous reviews as appropriate. The 60 MPa sample does not authorize changing BG45. No automatic correction, new loss factor or new CSiBridge analysis in this release.
- Next engineering steps: approved BG45 reinforcement schedule, segment joint stations/type and compression/contact information, applicable joint resistance basis and coincident force combinations, member shear/torsion checks, deflection and full report. AASHTO 2020 Art. 5.12.5.4.2 detailing (user-provided code); no dry-joint equation applied to epoxy joints, no joint or member capacity / DCR claimed.
- QA: 356 automated tests passed (11 additional focused tests). Three private source DXFs were independently parsed; actual Streamlit upload / recognition / save, JSON reload, Word generation and prestress-data invariance passed. Private source drawings and project inputs are excluded from distributable ZIP.

---

# Segmental Box Girder Pro — COMMERCIAL.ULSFLEXREVIEW.1

## Section 6 — restricted ULS major-axis P–M3 resistance review

- Prestress calculation, loss factor and CSI handoff modules are frozen byte-for-byte from COMMERCIAL.SLSREPORT.1. The Section 8 calculation engine is also unchanged.
- Use Section 6.1 with actual ULS strength combinations exported as entire bridge section with Include Tendon Forces ON and Model Tendons as Elements. Verify that the resultants represent external and secondary actions without primary prestress counted again, tension-positive P, centroidal M3 convention, actual analysis revision, selected factored combinations, geometry applicability, effective flange width and exclusions. Section 8 has a different concrete-only result basis (Include Tendon Forces OFF). The app does not infer these facts from a workbook name.
- Restricted to normal-weight symmetric sections and mirror-symmetric full-span external/unbonded tendon profiles in simple spans (Ns=0). Actual imported tendon and cut extent must agree. Adopted tendon areas, projected local slopes and depths come from locked 2.4 profiles, with actual 3D anchor-to-anchor length; maximum length is the representative le. fpe is either a reviewed manual value or the current Section 4.6 model minimum local final stress when available, with explicit engineer reference and adoption; never use a legacy or guessed fpe.
- AASHTO LRFD 2020 Arts. 5.6.2.2 / 5.6.3.1.2: solve the concrete block and projected tendon force equilibrium, including Pu. Integrate the actual outer polygon minus voids, and calculate fps from the unbonded equation up to fpy. Use conditional tension-controlled flexure trial phi=0.90; tensile strain classification has not been verified. The hollow-column factor 5.6.4.7.2c is not applied to this girder trial. No bonded reinforcing steel resistance credit. Restrict the solver to 0<c<dp. Invalid or nonpositive capacity remains explicitly unresolved. For component envelopes, a lower bound on the force-lever-arm terms covers the entire P range independently of M3; this is not a coincident force vector. M2 is shown for further review only. 1.33 Mu is a strict minimum-reinforcement moment screen, not a substitute for the Mcr alternative or joint applicability verification.
- Section 6.2 and 6.3 provide selected-case review summaries, actual cut and source row traces, positive/negative bending capacity and demand charts, and CSV. The Word export includes Section 6 method, case summaries, span diagram, actual numerical equilibrium substitution, assumptions and pending checks. The scope remains REVIEW ONLY — not full design certification. The saved configuration is invalidated by source/material/tendon/section/load changes; stale results are withheld.
- QA: 345 automated tests passed (17 new focused test cases: exact rectangular and hollow compression blocks, equilibrium and fps cap, independent capacity bound checked over sampled axial states, slope side, single-state and envelope identities, source and scope gates, JSON roundtrip and Word). Streamlit AppTest used historical BG45 source (18 ULS cases, 88 cuts, 16 tendons, actual cut extent 43.525 m, max 3D tendon length 43.7245 m). Illustrative interval 8.705–34.820 m: 54 cuts per case, 972 review rows. Assumed 1100 MPa fpe, Xu/t=20 and M3 sign for QA ONLY; actual source basis, updated model, stress and geometry not verified. No design recommendation; no private project/workbooks included in release. Word draft rendered and inspected. Next: Section 7 shear/torsion, local web principal stresses, outstanding full flexure and deflection, then integrated final report.

## Previous milestone — COMMERCIAL.SLSREPORT.1

## Section 8 normal-stress review + editable Word calculation review

- Freeze the entire prestress-loss calculation and CSI handoff policy at COMMERCIAL.PSLOSS.SPATIALQA.1. No adopted Pj, fpe, TD or loss-factor change. Section 8 consumes imported concrete-only transfer and final-service bridge resultants; it does not add Pe again.
- Review requires reconciled original-stage source data with P, M2 and M3, same actual bridge object and Before/After section-cut identities, adopted gross section polygon properties and explicit engineer-confirmed CSI moment signs, centroid reference, actual run/PT/combinations and prismatic applicability interval. Extent is read from the section cuts, not nominal span. Uses full centroidal inertia matrix including Ixy, evaluates all exterior vertices and reports top/bottom extreme-fiber ranges. Single-state cases preserve their force vectors; independent component Min/Max rows are used only to bound stress, not treated as simultaneous. Keep source Excel rows and actual cut IDs. No local joint contact, web principal tension, shell plate stress, warping, shear-lag or creep redistribution assessment.
- Section 8.1 Basis: manual project-specific per-case limits or explicitly mapped conservative AASHTO 2020 presets. User confirms normal-weight concrete and reviewed maximum Xu/t; phi_w is computed per 5.6.4.7.2c for 0 < Xu/t ≤ 35. Temporary compression 0.65 fci (5.9.2.3.1a); effective PT + permanent 0.45 fc or Service I including transient 0.60 phi_w fc (Table 5.9.2.3.2a-1). A strict screening variant uses the lesser coefficient; it is not an AASHTO load combination. Use zero longitudinal tension throughout the section as a conservative screen, not automatic verification of joint category, reinforcement or Service III. Cases never inferred from their names. Leave unchecked cases as LIMIT NOT SET. WITHIN ENTERED LIMITS is a review result, not code compliance. An exceeded independent bound requires review, not automatic failure. Geometry, sources and actual input changes invalidate a saved review; deterministic display-only derived cache refreshes do not.
- Section 8.2 Transfer / 8.3 Final: case extrema, top/bottom fiber ranges, cut-by-cut normal stress graph, calculation substitution, Excel row trace and CSV. Report / QA > Export builds an English editable .docx engineering review draft with project/material values, FEA provenance, explicitly pending sections, equation/assumptions, extrema, stress diagrams and numerical substitution. Stale/unavailable results are omitted. DRAFT — NOT FOR CONSTRUCTION footer. Existing Markdown is preserved. Word and graph generation require python-docx and matplotlib; run pip install -r requirements.txt in the installed app folder.
- The previous BG40 cosmetic formula for unbonded fps is replaced with the correctly identified AASHTO 2020 Art. 5.6.3.1.2 equation in the reference-only UI; no capacity calculation or automatic use of fpe. Next stages: current-project ULS flexure (actual external tendon effective length and depth, reinforcement/joint applicability, resistance and force conventions), shear/torsion, principal web tension, deflection using actual displacement imports, then complete report. The full design workflow remains INCOMPLETE; no stale reference PASS from a real-project route.
- Engineering references: user-provided AASHTO LRFD Bridge Design Specifications, 9th edition (2020) Section 5, Arts. 5.9.2.3.1, 5.9.2.3.2, 5.9.2.3.3, 5.6.4.7.1–2, 5.6.3.1.2. CSI [Bridge Forces/Stresses](https://docs.csiamerica.com/help-files/csibridge/Home_tab/Display_panel/Show_Bridge_Forces_Stresses.htm), [Frame Force Conventions](https://docs.csiamerica.com/help-files/csibridge/Output_Conventions/Frame_Element_Internal_Forces_Output_Conventions.htm). The project-specific railway combination and geometry assumptions must be verified by the engineer.
- QA: 328 automated tests passed, including 11 additional SLS review tests; rectangle analytical checks, unsymmetric section independent bound checks, source/limit/invalid input/stale gates, save/load and document creation. Prior private BG45 export extent 43.525 m, demonstration interval 8.705–34.820 m (54/88 cuts per case); previous SLS force results tested without claiming current accepted PT factor or actual geometry applicability. Transfer min/max -25.9966/-1.3397 MPa; final across cases min/max -14.7108/-2.3665 MPa under the explicit QA axis convention. Not a design recommendation, not a new CSI analysis. Both manual and preset mode exercised via Streamlit AppTest, including save/reload and Word graph generation. In the illustrative preset fixture only, Xu/t=20 yields phi_w=0.875; fci=60 MPa gives temporary 39 MPa and the strict final screening limit is 27 MPa for fc=60 MPa. These are not verified actual design inputs. The user's private project geometry/forces are excluded from this distributable ZIP. Frozen prestress and CSI handoff engine modules were compared byte-for-byte with the previous package.

---

# Segmental Box Girder Pro — COMMERCIAL.PSLOSS.SPATIALQA.1

## Same-station initial PT response and discontinuity diagnostic (Section 4.6)

- Use the existing Multi-tendon CSI force verification ZIP (four cases per directly measured tendon), then reuse the original concrete-only Bridge Object Forces Excel export. New explicit same-run, isolated PT, Entire Bridge Section, Include Tendon Forces OFF, compression-negative local P and straight aligned station-reference confirmation. All previous filename, Pj, Aps, source and L/R symmetry gates remain. No new CSI export is necessary for BG45.
- Computes physical chord cumulative arc from the adopted vertical/horizontal profiles, maps exported force stations without stretching, retains original repeated-distance rows and maps Before/After cuts independently. Interpolates only between the right value of the previous station and left value of the next. Resolves tangent cosines separately and reports projected tension against signed concrete P. Endpoint tolerance and nearest-node rounding are explicit. Reports original sum of individual arc means, station-weighted full-span and 0–20%, 20–80%, 80–100% averages, same-station plot, signed residual, midpoint and cut CSVs, and tendon jump table. Screening intervals are not code limits. No extrapolation across an unvalidated extent.
- The signed comparison P_concrete + sum(T_i cos α_i) is NOT a full equilibrium proof: section-cut discretization, other structural members/reactions/constraints, true shell/deviator connectivity, axial reference, and actual bilateral symmetry remain unverified. Nearest inferred bend association (0.02 m) is geometric, not confirmed physical deviator location. The section cut and tendon response mesh may place jumps at different stations; retain those differences rather than shift data to force agreement.
- Actual BG45 private evidence: adopted L=43.525 m, 8 direct exports + 8 inferred mirrors, maximum arc-length difference 0.01446 mm. Sum of full-arc individual solved PT means 54,757.744 kN. Full-span station mean projected tension 54,558.805 kN; concrete compression 55,134.974 kN (signed comparison -576.170 kN). Interior 20–80% projected tension 57,935.496 kN; concrete compression 58,843.195 kN (-907.699 kN, -1.543%). Actual midspan 21.7625 m: projected tension 58,400.411 kN and concrete compression 59,398.283/59,398.242 kN Before/After (-997.872/-997.831 kN). End-zone changes substantially influence arc averages; unlike averages and local forces cannot be treated as lost prestress. The 4,547 kN earlier difference between whole-span means of different models is NOT proven to be explained entirely by this observation. At inferred bend x=40.72 m, direct T6-L solved PT changes from 3296.760 to 1355.974 kN (drop 1940.785 kN), with zero jump in nominal after-other-loss curve at the repeated response distance. This is a model-response observation, not a measured extra material loss. Investigate connectivity, end diaphragms, discretization and restraint before any factor approval.
- No change to physical loss calculation, material data, jacking order, prior standalone or section action trial values. No automatic design acceptance or downstream connection. Existing BG45 computed net/gross loss and trial factors remain numerical model estimates. Spatial QA is transient; user can download CSV. Native CSI staged solution and model connectivity were not independently run.
- QA: 317 automated tests passed (7 new spatial tests); actual 32-workbook tendon ZIP and section workbook, Streamlit upload and full review, result and factor invariance passed. Private input workbooks and JSON excluded from release.
- CSI documentation: [Tendon Response Form](https://docs.csiamerica.com/help-files/csibridge/Bridge_tab/Bridge_Object/Tendon/Tendon_Response_Form.htm), [external tendon modeling](https://web.wiki.csiamerica.com/wiki/spaces/kb/pages/1999718), [element connectivity](https://docs.csiamerica.com/manuals/sap2000/CSiRefer.pdf#page=334).

---

# Segmental Box Girder Pro — COMMERCIAL.PSLOSS.ENGAUDIT.1

## Engineering loss calculation cross-check (Section 4.6)

- Keeps the representative external/unbonded one-end PT time-step engine, with ordered simultaneous groups, independent wedge seating, simply supported prismatic gross section, one stressing age, self-weight release and one sustained SDL event. There is no automatic change to μ, K, Pj, assumed ages, relaxation data or final scale factor. Existing results must be recalculated once; the tendon/schedule source is retained.
- Added an independent numerical implementation using original physical chord directions, Gauss quadrature (20 points per union interval), a separate seating root solve, projected stress influence matrices and a 600-step time-history integration. It does not call the production path, material functions or solver. The new current-result gate requires discretization convergence AND a persisted, fingerprint-bound independent calculation check. Screens: 0.25 percentage points total, 1 MPa component mean, 3 MPa individual tendon (including jacking ES and final stress), draw-in residual < 1e-6 mm. These are internal NUMERICAL screens, not code criteria or proof of real construction conditions.
- AASHTO LRFD 9th ed. 2020 provisions reviewed against user's Section 5: 5.4.2.3.1–3 (consistent material model, fci in ksi, V/S inches, age at loading and drying duration, 5-day curing rule), 5.9.3.1–2 (hardware reference, physical deviators, friction, seating and ES), 5.9.3.4.1 (actual construction stages and time-step method). Additional relaxation law remains a supplier-data-based approximation, not an AASHTO-prescribed segmental law. No creep/stress history from actual FEA, cracked section, nonuniform segment ages, additional staged supports, restraint or product-test calibration. The 2020 edition is the user-selected project basis, not a claim that it is the newest edition.
- 3.8 now offers outer-only, outer + 50% inner (poor ventilation) and outer + full inner exposure; all traces/derived V/S use the same fraction. Retain previous choice until explicitly reviewed. The simplified size factor floor explains why changing this exposure may not change the final loss of a thick section.
- 4.6 now displays material factors, pre/post-jacking free shrinkage, final creep coefficients, per-tendon exact chord/elongation and draw-in check, numerical component comparison and sensitivity scenarios. Sensitivity is read-only, one variable at a time; it cannot modify an adopted result or transfer a multiplier to a CSI case with different input assumptions.
- New linear-strain diagnostic: solve all tendon prestrain loads simultaneously with gross prismatic compatibility. This is NOT the actual maintained-jack paired sequence. Report also the same diagnostic with zero added deviator angle for comparison to native CSI load-pattern friction only; actual project μ, K and seating stay fixed. No diagnostic feeds the physical loss result or trial multiplier.
- Existing CSI tendon ZIP review now distinguishes (i) nominal load-pattern friction, (ii) wedge seating, (iii) prescribed other losses, (iv) remaining difference between the load pattern and solved tendon-element response. Never label (iv) as measured pure ES or TD. The actual external tendon connection to surrounding elements, shell bounding geometry, restraints, mesh, and strain load case require verification. See CSI [External tendon](https://wikicsiamerica.atlassian.net/wiki/spaces/kb/pages/2006498/External%2Btendon) and [Analysis Reference, Tendon Object](https://docs.csiamerica.com/manuals/etabs/Analysis%20Reference.pdf#page=334). [WSDOT — time-step method](https://www.wsdot.wa.gov/eesc/bridge/software/Documentation/PGSplice/9.0/tg_prestress_losses_time_step.html) and [FHWA PT installation manual](https://www.fhwa.dot.gov/bridge/construction/pubs/hif13026.pdf) corroborate stage and hardware review needs. Not a validation of CSI 2017's actual mesh or connectivity.
- Actual private BG45 B2_SPAN2 fixture: 43.525 m, 16 × 22T15.2, eight pairs, 27,000 days; retained project settings μ=.15, K=0, 6 mm anchor set; RH75%, 30 d jacking, 7 d drying, 90 d SDL, adopted SDL 100 kN/m (schedule 92.99; confirm actual sustained value), Eci nominal code estimate 35523 MPa. Solver vs independent net loss 15.997125% vs 15.994453%; gross 18.461133% vs 18.458468%; max component difference 0.030944 MPa, max per-tendon difference 0.042721 MPa. Creep coefficient at 27000 d from jacking 0.628612; 234.75965 microstrain final free shrinkage minus 107.54915 before jacking = 127.21050 post-jacking. Sensitivity μ=.25 with all else unchanged: gross 20.9127%, net 18.4486%; RH65% net 16.4370%; RH85% net 15.5489%; 60-day jacking (fixed Eci) net 15.2083%. None are adopted values or probabilities. 
- Actual private eight direct tendon exports + eight confirmed mirrors: app nominal friction 3474.19 kN vs CSI 2403.89; seating 1333.78 vs 1330.66; other CSI curve losses zero; app paired-jacking ES 2514.04 vs CSI pattern-to-solved gap 10259.70 (not equivalent). With extra angle zero and simultaneous prestrain idealization, independent nominal seated force 65014.63 kN vs CSI 65017.45, predicted solved PT-only mean 59305.02 vs actual CSI tendon mean 54757.74. Thus ordinary seating and the extra angle explain nominal curve agreement, but the remaining 4547.27 kN cannot be attributed to time-dependent loss without checking actual model. Section-force trial from previous release remains .90897 (M3 .90968); no automatic acceptance. Do not conflate concrete section P and tendon tension.
- QA: 310 tests (12 additional) plus actual project calculation, independent check, sensitivity UI, half-interior perimeter and stale-result gate, initial section factor, actual 32-file CSI tendon batch upload and JSON roundtrip. No native CSiBridge application run; only supplied exports checked. No physical staged approval or connection to Sections 6–9. Private workbooks and project JSON not packaged.

---

# Segmental Box Girder Pro — COMMERCIAL.PSLOSS.SECTIONFACTOR.1

## Section 4.6: equivalent linear SLS prestress action, initial CSI cases only

- Keep the existing independent time-step loss result and original jacking forces. Gross loss = jacking-only initial loss + calculated time-dependent loss (TD); net loss additionally accounts for signed elastic change due to the separately modeled permanent loads. Neither percentage is itself a CSI combination reduction.
- Import one original CSI **Bridge Object Forces** Excel workbook, with Include Tendon Forces OFF, active bridge object, kN/m, and three distinct linear static cases at scale 1: isolated prestress, DEAD, SDL. An existing scaled PT-only combination is optional for arithmetic QA only, never an input to the estimated factor. Only the tested 2017-style worksheet layout is supported. Confirm local axes, force reference, model identity, independent cases, and no native/manual TD losses. Use the imported geometry extent, not nominal bearing span. Preserve Before/After cut identities and validate stations, units, cases, bridge object and reference coordinates.
- The section **trial** factor is K_N = 1 - integral(sum(Aps_i × TD_i × cos(alpha_i)/1000)) / integral(abs(P_PT_CSI)); independently compare K_M3 using eccentricity and the PT-only M3 response. Default 0.20–0.80 of actual span (selectable) is a screening choice, not an AASHTO requirement. All cuts, including ends/deviators, are kept for visual and CSV QA. This approximates incremental change of primary concrete section actions, not measured tendon tension or a new time-step analysis with the CSI stresses. It does NOT model actual secondary effects, construction history or redistribute local stresses. DEAD and SDL are not scaled; their preview factors do not change the fixed TD numerator. Re-run loss calculations if actual load histories change. Do not change tendon Pj or apply the factor at transfer or ULS. CSI native/manual TD loss and this equivalent reduction must not both be applied. Sections 6–9 remain disconnected.
- Source SHA, case mapping, selected interval, integrals, initial agreement, optional scale arithmetic, warnings and engineer review are persisted when explicitly recording a trial; raw workbook remains transient. Previous standalone and batch/tendon review routes remain available. No automatic factor or design approval. A 5% initial discrepancy, 0.01 scalar spread or 10% of the TD reduction residual are screening flags, NOT code acceptance limits.
- Private actual BG45 B2_SPAN2: 16 tendons, 8 paired stages, 43.525 m, 27,000 days. Pj 68,752 kN; initial PT-only proxy 61,429.984 kN; TD 5,370.383 kN; gross 18.4611%; signed permanent elastic increment +1,694.055 kN; net 15.9971%; standalone trial 0.91258; initial CSI sectional N trial 0.90897, M3 cross-check 0.90968 (54 cuts, 8.90284–34.62216 m). The older actual 0.91258 combination passes arithmetic QA across all six components. Initial primary-versus-CSI differences up to 7.75% N / 6.71% M3 are flagged, so the new number remains an unapproved trial. No independent staged FEA, material or loss-monitoring calibration; these numerical observations are not code validation.
- QA: 298 tests passed (10 new section-route tests), actual BG45 workbook initial-only invariance, optional final verification, Streamlit upload, explicit review record and JSON roundtrip passed. Private project/workbooks excluded from distribution.
- CSI documentation: [Prestress Loss Parameters](https://docs.csiamerica.com/help-files/csibridge/Bridge_tab/Bridge_Object/Tendon/Prestress_Loss_Parameters_Form.htm), [Tendon Modeling](https://docs.csiamerica.com/help-files/csibridge/Bridge_tab/Bridge_Object/Tendon/Bridge_Tendon_Data_Form.htm), [Load Combinations](https://docs.csiamerica.com/help-files/csibridge/Design_Rating_tab/Load_Combinations_panel.htm).

---

# Segmental Box Girder Pro — COMMERCIAL.PSLOSS.CSIBATCH.1

## Multi-tendon batch CSI force verification (Section 4.6)
- Read-only ZIP importer for four original response workbooks per direct tendon, named <case prefix>_<adopted tendon>.xlsx; configurable case prefixes. Complete coverage required, with optional explicitly confirmed L/R mirror mapping after geometry, bridge, material, Pj, Aps, stressing direction and simultaneous-stage checks. Inferred rows are visibly labelled separately. No partial pairs or ambiguous filenames. Model/run, units, actual case mapping and symmetry of load/FEA connectivity remain engineer-confirmed, not proved by geometry.
- Reports aggregate force, fpe and loss; per-tendon unscaled/scaled forces, targets, observed scale residuals, largest local same-distance PT jump and ratio. Ratio >1 or <=0 is NOT a valid loss reduction; never auto-adopt, increase Pj or change the recorded trial factor. Report CSV and direct-source hashes; batch imports are transient. No change to physical loss solver, transfer case, design sections or handoff policy.


## CSI Tendon Response verification (Section 4.6)
- New read-only single-tendon review of four original CSI Tendon Losses Excel exports: PT, DEAD, SDL, scaled PT. User confirms force units, exact case/tendon mapping and model revision because export omits these. Arc-length integration preserves repeated-distance force discontinuities and response-only rows. Checks adopted arc length/Pj, matching stations/initial curves, and scale residual; compares individual app target, plots response and provides CSV. Inputs are transient and never change adopted losses or SLS factor. One tendon cannot establish a system factor. Review CSI Bonding Type and actual external tendon connectivity separately.


## Model Tendons as Elements — linear static SLS approximation
- Adds Section 4.6 Final SLS prestress-case factor for an isolated linear static prestress case solved with the original imported jacking force and native initial losses. No staged construction or native/manual time-dependent loss additions in this route. Do not replace Pj, scale a combined PT+DC load case, or apply the final SLS factor at transfer or ULS. Applicable design load factors remain a separate check.
- For compatible linear case results, the target mean tendon tension is K times the PT-only case mean force at scale 1 plus the signed separately solved DC/sustained SDL mean tendon-force contribution at intended factors. K = (target Pe − permanent contribution) / PT-only force. Each total is a sum of arc-length-weighted mean tendon forces over the adopted tendons, tension positive. Do not substitute Bridge Object Forces axial P or midspan/maximum tendon forces. This matches an aggregate force target, not construction history, local stresses or redistribution; verify actual tendon-force profiles and structural effects.
- Automatic APP PROXY (not CSI verified) derives the PT-only reference from Pj less friction, anchor set and grouped **jacking-only** elastic shortening. The unscaled permanent-load increment is the signed net elastic change from modeled self-weight release and sustained SDL; combined elastic loss minus jacking ES is used with the opposite sign. An aggregate factor only is provided. Individual app-proxy factor sensitivities and target deviations are shown in the per-tendon CSV, not direct model inputs.
- Optional actual CSI tendon force totals replace the proxy. In CSiBridge: display tendon-force diagrams after analysis, right-click tendon > Tendon Response, select the corresponding Load Case/Combo, export to Excel; compute the weighted mean values. Use a separate PT case at factor 1 and actual separately solved permanent contributions. The app supports signed contributions and rejects invalid/nonfinite, nonpositive baseline, negative/zero factors and factors > 1 instead of silently clipping. The actual force totals are entered with a model/case/source reference and user confirmation; the app does not independently verify the CSI result.
- Record the trial factor in 4.6 and select the new 'Tendons as elements — linear static' handoff route. Changing the factor or source basis invalidates that route's existing handoff; save Project JSON for persistence. For older routes the prior Handoff behavior is unchanged. Existing HANDOFF.1 convergence-reviewed numerical loss results remain usable if inputs are current. Sections 6–9 remain disconnected; no design acceptance.
- QA: 276 tests passed, 15 new factor cases (including signed permanent effects, convergence/current result scope, invalid values, no silent multiplier clipping, record binding, original Pj preservation). Private BG45 fixture with eight paired stages and previously assumed inputs (43.525 m) gives app PT-only proxy 61429.984 kN, signed permanent increment +1694.055 kN, target Pe 57753.657 kN, trial factor 0.91257718, versus raw Pe/Pj 0.84002875. The previously discussed release/final ratio 0.92483193 is not this PT-only case multiplier. Actual CSI calibration and two-stage response checks still required. Streamlit regression uses private saved project and synthetic replacement case totals/force workbook identities; no CSI run is represented as verified.
- CSI reference: [Linear Add load combinations](https://docs.csiamerica.com/help-files/csibridge/Design_Rating_tab/Load_Combinations/Load_Combination_Data_Form.htm), [Tendon Response](https://docs.csiamerica.com/help-files/csibridge/Bridge_tab/Bridge_Object/Tendon/Tendon_Response_Form.htm), [Prestress losses KB](https://wikicsiamerica.atlassian.net/wiki/spaces/kb/pages/2006069/Prestress%2Blosses).

---

# Segmental Box Girder Pro — COMMERCIAL.PSLOSS.HANDOFF.1

## CSiBridge prestress handoff and reanalysis provenance
- Based on GROUPED.1. The representative loss formulas and grouped jacking calculation are unchanged. Section 4.6 now exposes mean prestress after jacking and modeled self-weight release, before SDL (including same-day SDL), separately from the final-age average. Each tendon retains its actual imported Pj and Aps; per-tendon review CSV includes release/final mean force, stress and total loss, plus final component stresses. CSV is for human review, not a native CSI import.
- Before using any loss in CSI, select the actual route: tendons as loads, tendon elements (with verified native loss modeling), or separately engineered equivalent prestress actions. CSI's manual other-loss fields are stresses, not percentages. Do not duplicate native losses, use final loss as transfer, or put final Pe into the original jack input while retaining native losses. Compare the applicable tendon response / equivalent actions and actual stage results. The release reference represents the scoped solver's self-weight release event only, and is not guaranteed to match the actual construction sequence.
- Section 4.6 links CSI Help and records the model/revision, confirmed route and stage/verification reference. The preparation captures baseline workbook SHA-256s. Re-run the reviewed CSI model and export the three Bridge Object Forces workbooks (ULS, Transfer, Final Service SLS) from that run. In 5.1 replace all three validated workbooks and record the actual reviewed run reference. The complete cut map and source-package integrity gates must pass; unchanged file contents cannot certify re-export, even with a different filename. New file hashes alone cannot prove an analysis was run; explicit user confirmation is required. No external CSI API is called.
- 4.1, 5.1, 5.5, and Report / QA include separate handoff/reanalysis status. The earlier source package remains visible and never becomes a project design PASS. Preparing a new handoff captures the then-current baseline and supersedes the previous run record. Project/model/criteria/load setup or loss input changes require fresh review; replacement of any recorded source invalidates its run attestation. Rejected imports do not delete existing validated sources.
- FEA output hashes no longer invalidate the physical loss calculation: fresh force workbooks are not solver physics. Correct object and uploaded extent are still checked live. Old GROUPED.1 result revisions require one new calculation; previously imported layout/workbooks and confirmed tendon schedule remain. Save the project JSON after each review milestone to retain the handoff and reanalysis record.
- No automatic project design adoption or Sections 6–9 connection. Modeling route, stages, physical basis, native/manual loss allocation, actual model response and design code compliance remain subject to engineering verification.
- CSI reference: [Prestress Loss Parameters](https://docs.csiamerica.com/help-files/csibridge/Bridge_tab/Bridge_Object/Tendon/Prestress_Loss_Parameters_Form.htm), [Tendon Response](https://docs.csiamerica.com/help-files/csibridge/Bridge_tab/Bridge_Object/Tendon/Tendon_Response_Form.htm), [CSI Prestress losses KB](https://wikicsiamerica.atlassian.net/wiki/spaces/kb/pages/2006069/Prestress%2Blosses).
- QA: 261 automated tests passed, including six new handoff/release tests with synthetic source workbooks. Actual BG45 saved project was used privately for Streamlit regression (existing trial inputs, 43.525 m extent, eight L/R groups). Release mean loss 9.169577%, release force 62,447.73 kN; final mean loss 15.997125%, final effective force 57,753.66 kN and fpe 1171.949 MPa. Final numerical result matches GROUPED.1. Replacement workbook identities in UI QA are simulated, not an actual CSI reanalysis. No private project files or raw Excel sources included.

---

# Segmental Box Girder Pro — COMMERCIAL.PSLOSS.GROUPED.1

Supports actual grouped stressing of multiple external tendons in one representative jacking campaign.

- Jack stage numbers are consecutive from 1, with equal numbers indicating simultaneous stressing and ideal joint lock-off. Single-tendon stages and arbitrary mixed group sizes are supported, including older confirmed unique-order schedules. In 2.4 or 4.6, the L/R suggestion is available for unambiguous complete name pairs and follows imported tendon order. The proposal is not automatically confirmed. Users can edit stage numbers and must confirm the actual sequence.
- Solver applies the combined post-seating target profiles of each group in one increment. Only already locked tendons participate in the elastic compatibility solve for the new group. No fictitious sequence within a simultaneous group is imposed. This is a representative model assuming maintained jack targets, joint lock-off and independent anchor-set profiles; it is not a detailed model of staggered/partial locking, interacting seating, or two-ended stressing of one tendon. AASHTO LRFD 2020 Art. 5.9.3.2.3b and commentary provide elastic-shortening context; this is an explicit group implementation, not a prescribed group formula.
- Section 4.6 reports group stage, total Pj and locked force after stage, per-tendon jacking ES and overall elastic component (including self-weight/SDL elastic changes). 4.4 displays the same current calculated grouped result rather than presenting the legacy sequential approximation as the actual result. Previously saved calculations are stale by solver revision and require recalc. CSI input profiles and Pj are unchanged; downstream remains review-only.
- QA: 255 automated tests, including independent analytic symmetric-group benchmark, permutation invariance within groups, zero jacking-only shortening for one simultaneous stage with nonzero anchorage, contiguous stage checks and backward compatibility. Actual BG45 source JSON UI test of L/R proposal, confirmation of eight groups, loss solve, 4.4 group audit, JSON restore and source guards. Test assumptions only: sequential 16.192981% versus 8 pairs 15.997125%; same Pj 68,752 kN. No private project files or cache are redistributed.

---

# Segmental Box Girder Pro — COMMERCIAL.PSLOSS.AUTOINPUT.HF1

Hotfix for the generic 4.6 Calculate blocker reported after loading a previously saved project. The existing BG45 source-review JSON contains the adopted layout and matching FEA cuts but not a confirmed physical strand/jacking schedule.
- Calculation readiness now separates adopted/working tendon match, actual strand/jacking schedule, and FEA source extent checks. If the schedule is missing or invalid, confirm/correct it directly in 4.6, with the same editor and validation as 2.4. A correct saved schedule is reused without re-entry. Incorrect or unconfirmed submissions do not overwrite an existing validated schedule.
- FEA mismatch diagnostics identify stage, actual/expected object and station limits. The calculation remains blocked for mismatching supplied FEA data; new SLS results are not a prerequisite for loss calculation when no FEA has been imported. No stations are stretched or modified. Imported Aps, Pj, and source snapshots are unchanged.
- Calculation form is not offered until prerequisite checks pass. Numerical solver, linked input policy, source fingerprint, and engineering-review-only result policy are unchanged.
- QA: 251 automated tests passed. Streamlit AppTest with the original BG45 source-review JSON reproduced the missing schedule, rejected unconfirmed and wrong-area submissions, corrected the schedule in place, calculated using trial construction/material inputs, restored JSON and blocked source changes/mismatched FEA. No private project data or cache in release.

---

# Segmental Box Girder Pro — COMMERCIAL.PSLOSS.AUTOINPUT.1

Section 4.6 now reads common values directly from their current project sources rather than storing independent editable copies. Main inputs are actual curing-end and sustained-load application ages (suggested 7/90 days remain unconfirmed until explicit review).

- Stressing age = Section 4.5 transport age + assembly duration; final age from 3.8. No guessed alternative age when the construction source is incompatible.
- Released self-weight = adopted gross concrete area × Materials unit weight, under the existing one-release event scope. Adopted SDL from 3.2 selected track is distinct from the summed schedule; both are shown if different. Full adopted SDL is a proposed sustained load, not an automatically verified stage load. Use a documented override if an actual sustained subset differs.
- Eci estimate uses actual fci and AASHTO LRFD 2020 5.4.2.4-1 with K1=1, explicit unit conversions. If the DL unit weight lies outside the equation's range, the UI identifies the separate provisional 0.145 kcf normal-weight assumption (not an extrapolation); verify or provide measured stage Eci. Existing design Ec and unit weight are not automatically overwritten.
- Exposed V/S comes from matching adopted polygon perimeter and 3.8 exposure basis; inconsistent geometry blocks 4.6. With no polygon, saved entered/report perimeters are labelled for review. Section 3.8 uses matching polygon values when available; legacy diagnostics cannot authorize 4.6 on mismatch.
- 0.04 rad additional angle (5.9.3.2.2b) and unity calibration by default. Relaxation product data is linked from 1.2; saved 1000 h reference values are not validated supplier data or a full relaxation model. Enter certificate/reference once in Materials. Creep/shrinkage calibration, measured Eci, sustained SDL subset and job-specific angle overrides are in Advanced and require a documented basis.
- Old manual result is stale by revision; changes to source geometry, materials, SDL, track, construction age and drying basis invalidate a saved linked result. Prior manual inputs remain visible in review until recalculation. All results remain representative engineering-review estimates, never approved CSiBridge handoff or downstream design.
- Only this workflow is changed; no actual construction dates, supplier data or approved final loss are assumed by the application.
- QA: 249 automated tests passed; Streamlit AppTest checked the supplied BG45 source, linked inputs, loss solver using hypothetical dates and reviewed trial materials, JSON restore, stale result after SDL change, and downstream guards. No private project files are redistributed.

---

# Segmental Box Girder Pro — COMMERCIAL.PSLOSS.TIMESTEP.1

Tendon schedule and incremental final-age prestress loss review (AASHTO LRFD 2020).

- Section 2.4 → Adopted Tendon Data: confirm each actual tendon count, diameter, manufacturer strand area and jacking sequence. Common-size entry is available. Imported CSI areas/forces remain read-only; mismatches block calculation.
- Section 4.6 → Effective Prestress: uses the matching uploaded tendon profile and section-cut extent, not the nominal project span. Section 5.5 uses the same extent where sources agree; imported stations are never stretched. Nominal project span remains unchanged, and actual support position is not inferred.
- AASHTO LRFD 2020 references: 5.9.3.1, 5.9.3.2.1–3, 5.9.3.4.1, 5.4.2.3 and 5.12.5.3.7. Segmental final design requires time-step analysis. This release provides a scoped incremental representative model, not a general construction-stage solver: prismatic elastic gross section, simply supported, single representative age and jacking campaign, sequential one-end jacking, self-weight released after jacking, one subsequent uniform sustained load, freely sliding external tendons. Other stages/restraints require dedicated staged analysis.
- User reviews actual concrete ages/curing, Eci, sustained loads and their timing, friction/seating, deviator tolerance, V/S, material calibration and relaxation data. The 1000 h relaxation data extrapolation with a logarithmic time model is an engineering approximation, not an AASHTO prescribed segmental relaxation law. Trial/default inputs are not approved project values.
- Automatic friction, anchorage set, elastic shortening, incremental creep, shrinkage and relaxation, per-tendon final stress and force, total force-weighted loss = 100 × (1 − sum(Pe)/sum(Pj)), loss reconciliation, history and CSV. Mesh/time refinement check and fingerprint invalidate stale results. No automatic downstream adoption; avoid double-counting losses already modeled by CSiBridge.
- Existing BG40 values are never the new project final-age result. Section 4.1, 4.6 and QA identify the current result as ENGINEER REVIEW REQUIRED; Sections 6–9 remain disconnected until actual stage/material inputs, method and engineering verification are resolved.
- 244 automated tests passed; Streamlit AppTest used the supplied matching source data with hypothetical construction/material inputs, verified tendon schedule, calculation, JSON roundtrip and downstream safety guard. No raw project data or user-specific workbook/JSON is bundled.

---

# Segmental Box Girder Pro — COMMERCIAL.TENDON.SOURCEGUARD.1

Based on COMMERCIAL.FEA.AUDIT.1; unchanged project schema and design formulae.

- Section 1.2 reads Aps and tendon count from the adopted Section 2.4 source; it no longer overwrites adopted area with nominal material strand-area input. The per-tendon area shown is an average, and a uniform strand count is inferred from the parser's nominal 140 mm² basis when available.
- Adoption refreshes the stored uniform inferred strand count. Nominal material properties stay editable; a resulting area discrepancy requires review rather than changing the adopted source. Invalid/mismatched adopted snapshots block area replacement and generate QA issues.
- QA flags missing adopted tendon source for non-reference projects, material/CSI area mismatch, stale saved area and BG40 stage-stress source carried into a different project. This is source readiness only: Sections 6–9 remain unconnected.
- Tested with the supplied BG45 project snapshot and original CSI workbooks. 236 automated tests passed. Streamlit AppTest checked that navigating Materials and changing the nominal strand area preserved the adopted Aps; ULS and QA continued to show DESIGN NOT EVALUATED.
- The project source-review JSON is a separate private deliverable, not included in this clean release. No project-specific raw workbook, JSON, cache, or credentials are bundled.

---

# Segmental Box Girder Pro — COMMERCIAL.FEA.AUDIT.1

Based on COMMERCIAL.FEA.GUIDE.1. Project schema version unchanged.

## Source audit / safe demand preview

- Tested with three original CSiBridge workbooks from a real project (2,816 ULS, 88 transfer, 792 final service rows; 88 common cut identities, 45 distances; 36 existing source QA gates passed). The source Excel files, raw project JSON and license/machine metadata are not bundled.
- Preserve optional V3 (kN) and M2 (kN·m) in raw records, validate their units and numeric values, and retain exact Excel row identities including blank intervening rows. Legacy saved sources remain readable; re-upload the original files to restore optional channels. ULS and SLS require either a single state or a complete Max/Min pair per case.
- Section 5.1 and 5.5 expose the real cut extent, source BridgeCode metadata, and all six signed independent component extrema. Metadata is a review indicator only, not confirmation of load combination factors. Missing extra components are not treated as zero.
- Sections 6–8 expose source demand evidence (review only) after all three sources agree. Sections 6–9, Dashboard, and report summary no longer display BG40 PASS/DCR values as results for a different project or for imported force data. A separate reference preview remains available for the original BG40 identity with no imported force source.
- This is **not** a connected design solver. No interaction, capacity, stress or deflection result is computed from these forces yet. Deflection requires separate displacement data, design/stage basis and acceptance limits. Section-cut distance is not automatically adopted as the design span.
- For the next design milestone, confirm actual ULS/SLS combination factors, load history/PT force accounting, complete section and tendon data, and FEA local-axis conventions. Do not treat component maxima as concomitant forces.
- QA: 234 automated tests passed; Streamlit AppTest used all three original workbooks and checked source review, downstream guards, QA and dashboard. The actual workbooks are not redistributed.

---

# Segmental Box Girder Pro — COMMERCIAL.FEA.GUIDE.1

Based on COMMERCIAL.TENDON.WORKBOOK.1 (GitHub commit `84b197864dc41297f5c7c776d908395da902e857`).
Project JSON schema remains `0.5.17-commercial-ui32c-compact-reversible-sdl-schedule`.

## 5.1 Import / Data Hub — CSiBridge export guide

A visible guide above the existing three-file uploader describes the CSiBridge source path, exact table, unit and stage requirements. The FEA parser, existing validation gates, project schema, load combinations and calculations are unchanged.

- Run the required analysis and set units **kN, m, C**.
- **File / Orb → Export → Excel → ANALYSIS RESULTS → Table: Bridge Object Forces** (expand results branches until the named table is visible). Alternatively use **Home → Display → Show Tables** and the table export option.
- Use **Select Load Cases...** separately for each export: approved ULS combinations; one real transfer/release single-state case/combination; approved final-service SLS combinations. Project case names are not hard-coded.
- Use **Modify/Show Options...** to retain both Max/Min of multi-valued ULS and SLS responses and original single-state rows. Transfer must contain exactly one OutputCase and one simultaneous row per SectCutNum, with StepType absent/blank; do not convert an envelope into a single-state result.
- Export one active BridgeObj with the identical full SectCutNum/Distance/LocType mapping in all three workbooks. Keep Before/After rows as exported.
- Keep sheet name `Bridge Object Forces`, full headers and units. Save each as .xlsx (Excel Save As if the legacy CSI export is .xls). Optional Program Control may remain.
- The app imports and validates results only; it does not generate/approve load combination factors or connect the source package to Sections 6–9 in this release.

CSI references: [Export Excel](https://docs.csiamerica.com/help-files/csibridge/Orb/Export/Export_Excel.htm) and [Choose Tables](https://docs.csiamerica.com/help-files/csibridge/Orb/Settings/Database_Tables/Choose_Tables_For_Form.htm).

---

# Segmental Box Girder Pro — COMMERCIAL.TENDON.WORKBOOK.1

Based on COMMERCIAL.UI.3.2C (commit `ce94b1227292d13e646a3d73b5b1d0fb163fb95c`).
Project JSON schema remains `0.5.17-commercial-ui32c-compact-reversible-sdl-schedule`; no engineering formula or code-basis changes.

## 2.4 Tendon Layout Reference — one-workbook import

1. In CSiBridge, set units to **kN, m, C**. Check object selection before exporting.
2. Open **Orb / File → Export → Excel → Model Definition → Bridge Data → Bridge Object Data**.
3. Select these tables together:
   - Bridge Object Definitions 11 - Prestress 1 - General
   - Bridge Object Definitions 12 - Prestress 2 - Vertical Layout
   - Bridge Object Definitions 13 - Prestress 3 - Horizontal Layout
4. Save one original Excel workbook. In the app, go to **2.4 Tendon Layout Reference → Import / Mapping → Single Excel workbook** and upload it. Review the detected worksheets and click **Import workbook and build tendon model**.
5. The source BridgeObj must match the active project in **2.1 Bridge Description**. Export one bridge object/span per workbook. When replacing an existing adopted source, review the working/adopted differences before re-adoption.

The app recognizes the table headers independently of worksheet order or truncated names, validates the CSI units row and matching tendon identities, rejects incomplete/ambiguous inputs before replacing any records, and ignores unrelated worksheets such as Program Control. Filename, worksheet, row count and workbook SHA-256 are retained in the source trace. Separate-file import remains available as a legacy mode. The `xlrd` dependency enables the existing .xls reader.

The original user-supplied CSiBridge .xlsx workbook was used for in-memory parser and Streamlit UI testing; the workbook and its Program Control data are not included in this release. Verified: 16 General rows, 120 Vertical rows, 120 Horizontal rows, correct active-span gating, successful model creation and normal adoption. Synthetic tests cover table order, missing/duplicate tables, bad source units, incomplete profiles, mismatched spans and locked source provenance. The existing design jacking-force basis (0.75 fpu × Aps) is unchanged.

## Run locally

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

---

# Segmental Box Girder Pro — COMMERCIAL.UI.3.2C

Compact, reversible SDL schedule with project-specific component addition.

## Scope implemented

- Reduces the visible 3.2 SDL schedule to three engineering columns only: `Component`, `Single Track (kN/m)`, and `Double Track (kN/m)`.
- Restores the nine fixed BG40 R10 report components during project migration and removes the zero ballastless placeholder from the SDL schedule.
- Prevents destructive deletion of standard rows; standard component names remain fixed while their single-track and double-track values remain editable.
- Keeps a prominent `＋ Add SDL component` action for project-specific permanent loads.
- Adds reversible custom-row management: custom rows can be archived from the active total and restored later; they are never permanently deleted from the UI.
- Shows the calculated single-track and double-track totals directly at the bottom of the compact schedule.
- Removes the previous Include, Source, Note, delete, and bulk CSV controls from the normal SDL workspace while retaining source/trace metadata internally in Project JSON.
- Preserves the permanent `st.data_editor` ban and the Streamlit Cloud native-crash dependency locks.

Schema:

- `0.5.17-commercial-ui32c-compact-reversible-sdl-schedule`

---

# Segmental Box Girder Pro — COMMERCIAL.FEA.5E1

This milestone closes **COMMERCIAL.FEA.5E1 — QA Wording and Single-State Trace Closeout** on the accepted `COMMERCIAL.FEA.5E` source-package QA baseline.

## Scope implemented

- Renames the integrity-register column from ambiguous `Blocking` / `YES` wording to `Gate severity` with `BLOCKING` or `ADVISORY` values.
- Adds an explicit note that severity describes the consequence only if a gate fails; a `READY` row is not currently blocking the source package.
- Preserves all 36 recomputed source-integrity gates and does not change engineering calculations, imported forces, fingerprints, or downstream connection status.
- Adds regression coverage for both simultaneous-vector trace paths: Transfer Stage and Final Service `SINGLE STATE` rows.
- Confirms that `COMPONENT ENVELOPE` rows remain labelled `NOT A SIMULTANEOUS FORCE VECTOR` and cannot be used as synthetic P–M3 or V2–T pairs.
- Retains `pandas==2.3.3`, `plotly==5.24.1`, and `pd.options.future.infer_string = False` to avoid the verified pandas/PyArrow native string crash on Streamlit Cloud.

Schema:

- `0.5.14-commercial-fea5e1a-arrow-free-editable-inputs-hotfix`

## COMMERCIAL.FEA.5E1A — Arrow-Free Editable Inputs Hotfix

- Removes every `st.data_editor` call from the application. Streamlit 1.59.1 serializes that widget through PyArrow; the production Python 3.14.6 / PyArrow 25.0.0 stack crashed natively in `pyarrow.pandas_compat.convert_column`.
- Replaces section-coordinate and SDL editable tables with validated CSV text editors that use pandas parsing only, not Arrow serialization.
- Replaces the wind parameter data editor with native Streamlit number inputs while keeping recommendation/source fields read-only.
- Preserves `pandas==2.3.3`, `plotly==5.24.1`, and `pd.options.future.infer_string = False`.
- Adds a source-code invariant and regression tests preventing `st.data_editor` from being reintroduced.


---

# Segmental Box Girder Pro — COMMERCIAL.FEA.5D1A

This milestone adds **COMMERCIAL.FEA.5D1A — Legacy Project Load Single-Pass Migration and Memory-Safe Save Hotfix** on the accepted `COMMERCIAL.FEA.5D1` source-review baseline.

## Scope implemented

- Stores only raw immutable JSON bytes in the pending Streamlit load state; decoding and schema migration occur once at the top of the next rerun before widget keys exist.
- Removes the second migration from `_apply_pending_project_json_load` and removes unconditional full-project migration/deepcopy from every Streamlit rerun.
- Adds an explicit current-schema fast path using `migration_complete` and `migration_target_schema_version`.
- Uses the file's declared `meta.schema_version` as the source-file schema. Historical `loaded_schema_version` is retained separately as provenance and no longer forces repeated migration from an older origin.
- Keeps the active project unchanged when a legacy load fails and reports the failure in the sidebar.
- Makes Save memory-safer by shallow-copying metadata only for current projects and emitting compact UTF-8 JSON instead of deep-copying and re-migrating the whole project.
- Preserves all section, tendon, ULS, Transfer, and Final Service source records.
- Retains `plotly==5.24.1` for verified Streamlit Cloud compatibility.

Schema:

- `0.5.9-commercial-fea5d1a-legacy-project-load-single-pass-hotfix`

---

# Segmental Box Girder Pro — COMMERCIAL.FEA.5D1

This milestone closes **COMMERCIAL.FEA.5D1 — Final Service Component Review and Schema-Trace Closeout** on the accepted `COMMERCIAL.FEA.5D` source-safe calculation baseline.

## Scope implemented

- Makes `Summary`, `P (Axial)`, `V2 (Vy)`, `T (Torsion)`, and `M3 (Mx)` the only primary Section 5.4 review navigation.
- Keeps full-span component charts, governing cards, source cases, station identity, compact component tables, and raw-source trace as the commercial review path.
- Removes the legacy generic envelope-stage renderer so the wide station-by-station table cannot replace the component chart workspace.
- Retains the wide mixed-source scalar-bound table only inside `Detailed mixed-source scalar-bound audit` on the Summary page.
- Preserves mixed-source semantics: `COMPONENT ENVELOPE` extrema are independent scalar bounds; `SINGLE STATE` is simultaneous only within its original source row.
- Clarifies that Final Service downstream targets are Sections `8 SLS Stress` and `9 Deflection`, both still `NOT YET CONNECTED`.
- Separates active app schema, loaded source schema, and migration status in the Project File panel and load confirmation.
- Retains `plotly==5.24.1` for verified Streamlit Cloud compatibility.

Schema:

- `0.5.8-commercial-fea5d1-final-service-component-review-closeout`

---

# Segmental Box Girder Pro — COMMERCIAL.FEA.5D

This milestone adds **COMMERCIAL.FEA.5D — Final Service SLS Mixed-Source Force Review** on the accepted `COMMERCIAL.FEA.5C1` Transfer-stage review baseline.

## Scope implemented

- Converts Section `5.4 Final Service SLS` from a raw envelope table into a commercial nested review workspace: `Summary`, `P (Axial)`, `V2 (Vy)`, `T (Torsion)`, and `M3 (Mx)`.
- Preserves the imported mixed source semantics: `S1A` and `S1B` are `COMPONENT ENVELOPE` Max/Min sources, while `S1C_01`, `S1C_02`, `S2`, `S3_01`, and `S3_02` are `SINGLE STATE` sources.
- Builds source-traced scalar min/max bounds across all validated Final Service candidates without synthesizing simultaneous `P–M3` or `V2–T` force pairs.
- Adds full-span source-review charts with governing markers, edge-safe annotations, four-decimal station identity, dominant-source captions, compact envelope tables, and detailed/raw QA toggles.
- Adds a Final Service Summary with governing absolute magnitude, signed value, governing station, LocType, and exact source row for `P`, `V2`, `T`, and `M3`.
- States explicitly that an individual `SINGLE STATE` row is simultaneous only within that source row; the global scalar bounds and four governing cards are not one common vector.
- Keeps Sections `8 SLS Stress` and `9 Deflection` explicitly **NOT YET CONNECTED**. No stress, deflection, or downstream design demand is changed.
- Retains `plotly==5.24.1` for Streamlit Cloud compatibility.

Schema:

- `0.5.7-commercial-fea5d-final-service-sls-force-review`

---

# Segmental Box Girder Pro — COMMERCIAL.FEA.5C1

This milestone adds **COMMERCIAL.FEA.5C1 — Transfer Signed-Governing Display Consistency** on the accepted `COMMERCIAL.FEA.5C` Transfer-stage review baseline.

## Scope implemented

- Keeps the governing-station selection rule unchanged: each Transfer component is still selected by maximum absolute magnitude.
- Displays the signed governing source value as the primary value on Transfer Summary and component-review cards.
- Moves the absolute magnitude to secondary supporting text so negative governing values agree visually with the plotted marker and curve.
- Uses Transfer-specific chart legend and annotation labels without absolute-value bars: `Governing P (Axial)`, `Governing V2 (Vy)`, `Governing T (Torsion)`, and `Governing M3 (Mx)`.
- Reorders the Transfer summary table to show `Signed governing value` before `Absolute magnitude`.
- Applies the same signed-display rule to P, V2, T, and M3 while leaving the ULS scalar-envelope `Governing |...|` convention unchanged.
- Retains `plotly==5.24.1` for Streamlit Cloud compatibility and keeps Sections 6–8 explicitly **NOT YET CONNECTED**.

Schema:

- `0.5.6-commercial-fea5c1-transfer-signed-governing-display-consistency`

---

# Segmental Box Girder Pro — COMMERCIAL.FEA.5C

This milestone adds **COMMERCIAL.FEA.5C — Transfer-Stage Simultaneous Force-Vector Review** on the accepted `COMMERCIAL.FEA.5B2` ULS-review baseline.

## Scope implemented

- Converts Section `5.3 Transfer Stage` from a raw table into a commercial nested review workspace: `Summary`, `P (Axial)`, `V2 (Vy)`, `T (Torsion)`, and `M3 (Mx)`.
- Preserves the hard source contract: exactly one OutputCase, one row per SectCutNum, blank StepType, and `SINGLE STATE` semantics.
- Adds source-traced full-span component charts with four-decimal station identity, governing markers, edge-safe annotations, and Concrete Section Pro figure styling.
- Exposes the complete simultaneous `P–V2–T–M3` companion vector in chart hover and in a governing-station vector table.
- Distinguishes two valid statements: each source row is one simultaneous vector, while the four global governing components may occur at different section cuts and are not one common vector.
- Keeps Sections 6–8 explicitly **NOT YET CONNECTED**; no design demand or result changes in this milestone.
- Pins `plotly==5.24.1`, matching the Streamlit Cloud-compatible figure runtime verified against Concrete Section Pro; Plotly 6 remains blocked pending a separate compatibility audit.

Schema:

- `0.5.5-commercial-fea5c-transfer-stage-simultaneous-force-review`

---

# Segmental Box Girder Pro — COMMERCIAL.FEA.5B2

This milestone adds **COMMERCIAL.FEA.5B2 — Governing Annotation and Station Precision Polish** on the accepted `COMMERCIAL.FEA.5B1` axis-convention ULS-review baseline.

## Scope implemented

- Retains the original imported CSiBridge field names for audit traceability while displaying the active app-axis meaning consistently as `P (Axial)`, `V2 (Vy)`, `T (Torsion)`, and `M3 (Mx)`.
- Updates ULS subpage labels, chart titles/subtitles, y-axis labels, governing cards, summary tables, compact envelope tables, Transfer-stage tables, and source-policy text to the same convention.
- Adds a visible Axis / Force Convention note: `P → Axial`, `V2 → Vy`, `T → Torsion`, and `M3 → Mx`.
- States explicitly that non-CSiBridge imports require source-axis mapping confirmation; V2/V3 and M2/M3 directions must not be inferred from names alone.
- Shortens the nested ULS selector to `Summary`, `P (Axial)`, `V2 (Vy)`, `T (Torsion)`, and `M3 (Mx)` while preserving section numbering in the active-review caption.
- Uses neutral review cards for scalar values and locations; green remains reserved for source/readiness state and amber for provenance/connection warnings.
- Adds dominant Max/Min source-case insight across section cuts, useful for explaining nearly uniform force-envelope shapes such as torsion.
- Makes the default scalar-envelope table compact and moves candidate counts plus full min/max source trace behind a detailed QA toggle.
- Shortens repeated chart captions while preserving the non-simultaneous component-envelope warning.
- Keeps Sections 6–8 explicitly **NOT YET CONNECTED**; no ULS design demand is changed by this milestone.

## Axis convention

| Imported source field | App display | Active app meaning |
|---|---|---|
| `P` | `P (Axial)` | axial force along the member axis |
| `V2` | `V2 (Vy)` | vertical shear in the app y direction |
| `T` | `T (Torsion)` | torsional moment about the member longitudinal axis |
| `M3` | `M3 (Mx)` | bending moment about the app x axis |

Schema:

- `0.5.4-commercial-fea5b2-governing-annotation-station-precision-polish`

# Segmental Box Girder Pro — COMMERCIAL.FEA.5A

This milestone adds **COMMERCIAL.FEA.5A — Source-Safe Three-Stage CSiBridge Force Import Hub** on the accepted `TENDON.2.4Q` baseline.

## Scope implemented

- Adds separate `.xlsx` sources for ULS, Transfer Stage, and Final Service SLS Bridge Object Forces.
- Imports only the actions required by this app: `P`, `V2`, `T`, and `M3`, while preserving `BridgeObj`, `SectCutNum`, `Distance`, `LocType`, `OutputCase`, `CaseType`, `StepType`, and source row.
- Classifies every source row as either `SINGLE STATE` or `COMPONENT ENVELOPE`. Max/Min component-envelope rows are never described as simultaneous force vectors.
- Builds one compact scalar-envelope row per `SectCutNum`, with separate source trace for every component minimum and maximum.
- Enforces the Transfer Stage contract as a hard gate: exactly one OutputCase, one row per `SectCutNum`, blank StepType, and `SINGLE STATE` semantics.
- Requires the three stages to match the active `BridgeObj` and the same `SectCutNum` / `Distance` / `LocType` station map.
- Preserves the previously validated source if a replacement workbook is rejected and labels the failed attempt explicitly.
- Persists only engineering-use Program Control metadata (`ProgramName`, `Version`, `CurrUnits`, `BridgeCode`, `ConcCode`); license and machine metadata are excluded.
- Adds Project Validation / Report QA issue codes for missing sources, span mismatch, station mismatch, downstream-not-connected state, and stale connected results.
- Keeps Sections 6–8 explicitly **NOT YET CONNECTED**. Their existing BG40/keyed demand values are not silently replaced by the imported source package.
- Adds a read-only Section 5 source snapshot to Report / QA.

## Verified project fixtures

- ULS: 2,560 raw rows, 80 section cuts, 18 output cases, 32 rows per cut.
- Transfer Stage: 80 raw rows, 80 section cuts, one single-state row per cut.
- Final Service SLS: 720 raw rows, 80 section cuts, 7 output cases, 9 rows per cut.
- Cross-stage station map: 80 matching section-cut identities for `B2_SPAN1`.

## Important limitation

`COMPONENT ENVELOPE` Max/Min output may not preserve simultaneous `P-M3` or `V2-T` pairs. This milestone validates and stores the FEA source package only. A later, separately reviewed milestone must define the conservative/non-envelope downstream design route before Sections 6–8 consume these results.

Schema:

- `0.5.1-commercial-fea5a-source-safe-three-stage-import-hub`

# Segmental Box Girder Pro — COMMERCIAL.TENDON.2.4Q

This milestone adds **COMMERCIAL.TENDON.2.4Q — Source Provenance and Save Label Clarity**:

- Separates adopted calculation-payload readiness from original upload-file provenance.
- Source rows with complete filename and SHA-256 metadata remain `READY`.
- Complete saved-project tendon rows without original upload metadata are labelled `RESTORED FROM PROJECT SNAPSHOT` rather than being over-certified.
- Partly retained filename/SHA metadata is labelled `SOURCE METADATA PARTIAL`.
- Detailed QA now reports `Source trace rows` and `Source metadata provenance` as separate checks.
- A complete calculation snapshot with partial provenance displays `DETAILED PAYLOAD READY — SOURCE METADATA PARTIAL` and remains usable without hiding the audit limitation.
- Project-load migration refreshes the adopted source trace using the new provenance rules.
- The sidebar save panel distinguishes section rows, computed section, adopted section properties, tendon-source adoption, and project snapshot availability.
- Prestress-loss values and the CSiBridge final-stage handoff remain unchanged.

Schema:

- 0.4.111-commercial-tendon24q-source-provenance-save-label-clarity

# Segmental Box Girder Pro — COMMERCIAL.TENDON.2.4P

This milestone adds **COMMERCIAL.TENDON.2.4P — Print Text-Layer Cleanup and Detailed QA Integrity**:

- Keeps the accepted B2_SPAN1 fresh-project default and compact Adopted Tendon Data workflow from TENDON.2.4O.
- Tightens browser-print CSS around the Streamlit sidebar scroll container so Edge/Chromium scrollbar arrow controls do not leak as Segoe Fluent private-use glyphs in PDF text extraction.
- Hides Streamlit Material Symbols control glyphs, including file-uploader icons, from browser-print output while keeping their on-screen behavior unchanged.
- Adds an explicit **Detailed QA integrity** table when `Detailed adopted tendon tables / QA` is opened. It verifies tendon rows, merged profile rows, group summary rows, downstream summary, and source trace before rendering the detailed tables.
- Adds automated integrity tests for the detailed QA payload and static print selectors.
- Prestress-loss calculations and the CSiBridge final-stage handoff remain unchanged: 21.36% total loss, 298.03 MPa total stress loss, fpe,avg = 1096.97 MPa, and Pe,total = 58,973 kN.

Schema:

- 0.4.110-commercial-tendon24p-print-text-layer-detailed-qa-integrity

# Segmental Box Girder Pro — COMMERCIAL.TENDON.2.4O

This milestone adds **COMMERCIAL.TENDON.2.4O — Default Span, Compact Adopted Data, and Print Glyph Polish**:

- Fresh projects now default to active span / BridgeObj **B2_SPAN1** in both project context and tendon-layout mapping. Loaded projects retain their saved span.
- Fresh sessions with no tendon files still open at **Import / Mapping**; valid locked sources still default to **Adopted Tendon Data**.
- The main Adopted Tendon Data view is compact: source status, stressing basis, and the four-row tendon group summary remain visible.
- Tendon-by-tendon rows, merged station profiles, downstream full summary, and source trace move behind **Detailed adopted tendon tables / QA**.
- Browser-print CSS additionally suppresses Streamlit sidebar open/close controls that can appear as private-use glyphs in PDF text extraction.
- Prestress-loss calculation values and the CSiBridge final-stage handoff remain unchanged.

# Segmental Box Girder Pro — COMMERCIAL.TENDON.2.4N

This milestone adds **COMMERCIAL.TENDON.2.4N — Fresh Import State Polish and Disabled Build Gate**:

- Fresh app sessions with no imported tendon tables remain correctly on **Import / Mapping**.
- Invalid placeholder tendon models no longer show a deterministic working-model hash; the card now reads **NO WORKING MODEL** until the General / Vertical / Horizontal tables exist.
- The **Build / refresh imported tendon layout model** action is disabled until all three required tendon tables are uploaded.
- A clear missing-table message tells the user exactly which tendon source files are required before building.
- Locked/adopted-source workflow from TENDON.2.4M is preserved: when a valid working model matches the adopted source, 2.4 defaults to **Adopted Tendon Data** and upload/refresh controls remain collapsed.
- Prestress-loss values are unchanged: CSiBridge final loss = **21.36%**, total stress loss = **298.03 MPa**, `fpe,avg = 1096.97 MPa`, and `Pe,total = 58,973 kN`.

# Segmental Box Girder Pro — COMMERCIAL.TENDON.2.4M

This milestone adds **COMMERCIAL.TENDON.2.4M — Locked Source Entry Default and Print Polish**:

- When the tendon source is locked and the working model matches the adopted downstream source, entering **2.4 Tendon Layout Reference** now resets the internal tab to **Adopted Tendon Data**.
- Users can still intentionally switch to **Import / Mapping**, but navigating away and back returns to the locked adopted source view.
- The 4.1 and 4.6 milestone labels are updated from TENDON.2.4K to TENDON.2.4M.
- Print/PDF CSS is tightened to hide more Streamlit control icons that can leak as glyphs in browser-generated PDFs.
- Prestress-loss values are unchanged: CSiBridge final loss = **21.36%**, total stress loss = **298.03 MPa**, `fpe,avg = 1096.97 MPa`, and `Pe,total = 58,973 kN`.

# Segmental Box Girder Pro — COMMERCIAL.TENDON.2.4L

This milestone adds **COMMERCIAL.TENDON.2.4L — Locked Source Default Adopted Tab and Update Controls Collapse**:

- When the working tendon model already matches the adopted downstream source, the 2.4 internal tab defaults once to **Adopted Tendon Data** instead of **Import / Mapping**.
- Upload, mapping, and refresh controls are hidden under **Update / replace tendon source** for locked sources.
- The Import / Mapping page now shows a locked-source summary and source trace without suggesting the user must upload or rebuild anything.
- Refresh remains available as a secondary QA action only after explicitly opening the update controls.
- Adds print CSS to suppress common Streamlit toolbar/status glyph artifacts during browser PDF export.
- Downstream prestress-loss values are unchanged: CSiBridge final loss = **21.36%**, total stress loss = **298.03 MPa**, fpe,avg = **1096.97 MPa**, Pe,total = **58,973 kN**.

# Segmental Box Girder Pro — COMMERCIAL.TENDON.2.4K

This milestone adds **COMMERCIAL.TENDON.2.4K — Locked Source Button and Print Glyph Polish**:

- Keeps the 2.4 tendon source locked workflow from TENDON.2.4J.
- Hides the prominent Build / refresh action when the working tendon model already matches the adopted downstream source.
- Moves working-model refresh to a small QA toggle and uses a secondary button, not a red/primary action.
- Converts raw import data and tendon-location QA details from Streamlit expanders to print-safe toggles.
- Keeps CSiBridge final-stage loss handoff unchanged at 21.36% when using the current BG40 example basis.

# Segmental Box Girder Pro — COMMERCIAL.TENDON.2.4J

This milestone adds **COMMERCIAL.TENDON.2.4J — Downstream Span Source Propagation Fix**:

- Propagates active-span BridgeObj mapping into the locked adopted tendon snapshot whenever downstream pages read the tendon source.
- Directly opening Section 4 pages no longer depends on first visiting 2.4 to run the B2_SPAN1 → B2_SPAN2 migration.
- Updates adopted tendon model fingerprint, downstream summary, source trace, and prestress handoff fields after span-label migration.
- Keeps 2.4, 4.1, and 4.6 on the same adopted tendon source state for active-span consistency checks.
- Preserves the CSiBridge final-stage average total loss handoff: 21.36% for the current BG40 dataset.

# Segmental Box Girder Pro — COMMERCIAL.PSLOSS.26J


This milestone adds COMMERCIAL.PSLOSS.26J — Clean 4.1 General and PDF Export Polish:

- Reworks 4.1 General into a compact design-source summary for Section 4 rather than a developer-style readiness page.
- Keeps source-gate registers, blocked-input checks, tendon readiness, CR&SH handoff, and formula readiness in a collapsed Source trace / QA toggle.
- Renders engineering tables as static HTML tables to avoid Streamlit dataframe toolbar/scroll glyphs in browser PDF exports.
- Converts key 2.4 tendon-source expanders to trace toggles so `keyboard_arrow_right` artifacts are reduced in printed/PDF output.
- Preserves the active-span tendon source consistency gate and the locked CSiBridge final-stage loss handoff from TENDON.2.4I / PSLOSS.26I.

This milestone adds COMMERCIAL.TENDON.2.4I — Active Span Source Consistency Polish:
- Syncs the adopted tendon source to the active project span when BridgeObj mapping is enabled.
- Migrates legacy adopted source labels such as B2_SPAN1 to active B2_SPAN2 when the working mapped model is otherwise unchanged and valid.
- Marks JackFrom/stressing basis as ADOPTED / ACTIVE when the working model matches the locked downstream source.
- Updates 2.4 source notes so physical bend/deviator geometry is explicitly the 4.2 friction α source.
- Adds active-span tendon-source status into the 4.6 CSiBridge handoff gate.

This baseline carries forward the accepted commercial milestones and standards:
- COMMERCIAL.PSLOSS.26A
- COMMERCIAL.PSLOSS.26
- COMMERCIAL.UI.SIDEBAR.2
- COMMERCIAL.UI.SIDEBAR.1
- COMMERCIAL.UI.HEADER.1
- COMMERCIAL.M3H.8
- COMMERCIAL.M3H.9
- COMMERCIAL.M3H.10
- COMMERCIAL.M3H.11
- COMMERCIAL.UI.1
- COMMERCIAL.UI.2
- COMMERCIAL.M4.1A
- COMMERCIAL.M4.1B
- COMMERCIAL.M4.1C
- COMMERCIAL.M4.1D
- COMMERCIAL.M4.1E
- COMMERCIAL.CODE.1
- COMMERCIAL.LOADS.1
- COMMERCIAL.LOADS.2
- COMMERCIAL.LOADS.3
- COMMERCIAL.LOADS.4
- COMMERCIAL.LOADS.5
- COMMERCIAL.LOADS.6
- COMMERCIAL.LOADS.7
- COMMERCIAL.LOADS.8
- COMMERCIAL.LOADS.9
- COMMERCIAL.LOADS.10
- COMMERCIAL.LOADS.11
- COMMERCIAL.LOADS.12
- COMMERCIAL.LOADS.13
- COMMERCIAL.LOADS.14
- COMMERCIAL.LOADS.15
- COMMERCIAL.LOADS.16
- COMMERCIAL.LOADS.17
- COMMERCIAL.LOADS.24
- COMMERCIAL.LOADS.25
- COMMERCIAL.LOADS.26
- COMMERCIAL.LOADS.27
- COMMERCIAL.LOADS.28
- COMMERCIAL.LOADS.29
- COMMERCIAL.LOADS.30
- COMMERCIAL.LOADS.31
- COMMERCIAL.LOADS.32
- COMMERCIAL.LOADS.33
- COMMERCIAL.LOADS.34
- COMMERCIAL.LOADS.35
- COMMERCIAL.LOADS.36
- COMMERCIAL.LOADS.37
- COMMERCIAL.LOADS.38

Display formatting rules
- Retain the commercial engineering figure system and canvas-card presentation.
- Shared figure helpers remain under `visualization/figure_system.py`.
- New figures must follow the existing UI.1 / UI.2 standards.
- Screen figures default to Interactive review; Report / QA and export workflows force Report preview figure configuration internally.
- Shared figure helpers remain the backend source for Plotly toolbar/export behavior; the global Figure System sidebar control is intentionally hidden.

Retained basis / reference notes
- 1.3.7 Wind Load
- EN 1991-1-4
- Table 2.5
- DPT seismic database
- Bangkok Basin Zone 1–10
- AASHTO LRFD 2020 Table 3.10.7.1-1
- Full station-by-station FEA import remains pending
- Coordinate-driven section properties
- AASHTO LRFD Bridge Design Specifications, 9th Edition, 2020
- Structural Polygon 1
- Opening Polygon 1
- Orthographic Isometric

Current milestone focus
- Remove the global Figure System control from the sidebar so the sidebar remains focused on navigation and project controls.
- Keep the backend engineering figure system intact.
- Default on-screen figures to Interactive review.
- Force Report preview figure configuration for Report / QA and future export workflows without requiring a user toggle.
- Preserve all engineering calculations, save/load behavior, report data, and figure-generation logic.

Clean release rule
- ZIP packages must not include `__pycache__/`, `.pytest_cache/`, `*.pyc`, `*.pyo`, `.streamlit/`, or `.DS_Store`.


Current milestone focus:
- Replace the grayscale/contrast-enhanced DPT wind map card asset with the user-approved clean color reference map.
- Keep province lookup as the authoritative adopted wind-group source.

- Replace the simplified lower z_e schematic in the wind factor C reference card with the user-provided four-pier bridge SVG reference.

- Split the wind factor C / z_e mixed reference into a compact Table 2.5 card plus a separate z_e bridge-profile card so the figure fits comfortably in the UI.

- Compact the separate z_e bridge-profile card using an embedded SVG image constrained to a fixed card height so the editable wind parameter table remains close to the input assistant.

- Remove duplicate right-side report images from the EN Factors tab; the tab now shows only the formula, Table 2.5 data, interpolation results, and a note that figures remain in Input Assistant cards.

- Polish the Wind Calculations tab with result cards, explicit q = 0.5ρvb² velocity pressure, and Pa→N→kN unit trace using Fw = q·C·Aref/1000.

- Replace the WS/WL wind application model card image with the user-provided refined bridge/train figure and enlarge the display height for better readability.

- Replace the bridge wind-direction reference card image with the user-provided refined EN Figure 8.2 style sketch and enlarge the display height for readability.

- Clarify the WS/WL wind application figure note so V is explicitly identified as an associated vertical reference effect, not wind velocity.

- Upgrade the 3.6 CF page from a factor-only calculator to a code-assisted input assistant with curvature condition, f/C result cards, explicit EN unit trace, project threshold, and FEA adoption status.

- Simplify CF track alignment condition to two modes: straight track/no horizontal curve and curved track/finite radius; large-radius cases are treated as finite-radius curved track with small-result assessment.

- Simplify CF alignment UI to two meaningful modes: Straight track / no horizontal curve and Curved track / finite radius, migrating old large-radius values into the finite-radius curved-track calculation.

- Split CF engineering assessment from FEA adoption status so threshold compliance remains visible even when CF is reported as factor-only/not adopted.

- COMMERCIAL.LOADS.32: Polished straight-track CF mode by hiding finite-radius inputs, threshold, FEA adoption checkbox, and Adopt span as Lf controls when straight track is selected; result cards and zero-force FEA trace remain visible.

- COMMERCIAL.LOADS.33: Upgraded 3.8 CR&SH to a minimal-input assistant with RH/age/drying-basis inputs, geometry-derived u_total, V/S and h0 trace, AASHTO unit conversion preview, and Prestress Losses handoff panel.

- COMMERCIAL.LOADS.34: Added CR&SH drying perimeter basis guidance for outer-only versus outer-plus-inner-void drying surfaces and displayed final design age in years while preserving existing derived-geometry and Prestress Losses handoff logic.

- COMMERCIAL.LOADS.35: Added EQ result summary cards, one-source trace, and FEA adoption panel for Cs/EQX/EQY coefficient export while updating bridge R-factor wording to AASHTO LRFD 9th Edition (2020).

- COMMERCIAL.LOADS.36: Polished EQ schema/status display, clarified coefficient-trace FEA adoption and numeric-force ownership, and wrapped the DPT response spectrum in a report-ready canvas figure without changing EQ formulas.

- COMMERCIAL.LOADS.37: Renamed 3.10 to FEA Load Input Summary and upgraded the page into a source-of-truth load handoff table for DL, SDL, LL+IM, LF/HF, CF, Wind, EQ coefficient trace, and CR&SH parameters.


- COMMERCIAL.LOADS.38: Polished 3.10 FEA Load Input Summary as a wrapped commercial handoff sheet with HANDOFF READY status, compact adopted value/basis wording, explicit quantity types, and row-level required FEA actions without changing load formulas.


- COMMERCIAL.LOADS.39: Added a FEA handoff status legend, transfer-control checklist, and print-safe handoff styling for 3.10 FEA Load Input Summary without changing load formulas.

- COMMERCIAL.LOADS.40: Closed the Loads workspace for the current load-source scope by adding a Loads closeout and Report/QA handoff panel to 3.10 FEA Load Input Summary, surfacing the same read-only Loads handoff snapshot in Report / QA, and preserving all load formulas.


- COMMERCIAL.PSLOSS.1: Added a source-gated Prestress Losses input handoff that reads locked adopted tendon data, adopted section properties, CR&SH parameters, and span/stage basis before detailed loss calculation; clarified that jacking force is tendon axial force and must not be doubled for two-end stressing.

- COMMERCIAL.PSLOSS.2: Added a tendon-adoption action panel, blocked prestress-input checklist, and explicit JackFrom / stressing-basis gate so future friction and anchor-set losses can distinguish one-end, two-end, mixed, or missing stressing traces without doubling total jacking force.


- COMMERCIAL.PSLOSS.3: Added an adopted-tendon readiness register, loss-component calculation-readiness register, and Report/QA readiness snapshot so future friction, anchor-set, elastic-shortening, creep/shrinkage, relaxation, and effective-prestress formulas remain source-gated before calculation.

- COMMERCIAL.PSLOSS.4: Reworked 4.2 Friction into a source-gated friction source model that reads only the adopted tendon profile and JackFrom/stressing trace, adds μ/K input trace and tendon-by-tendon preview gating, and keeps preview results out of final effective-prestress adoption.

- COMMERCIAL.TENDON.1: Polish 2.4 Tendon Layout Reference with JackFrom/stressing-basis auto-detection, force-policy trace, QA/adoption readiness rows, and a numeric section-overlay station control to avoid slider dynamic-import instability, without changing tendon geometry or force calculations.
- COMMERCIAL.TENDON.2: Add an explicit visible source note that the stressing basis is auto-detected from the General tendon table · JackFrom field, keeping it as a traced tendon-source value rather than a duplicate Prestress Losses input.

- COMMERCIAL.PSLOSS.5: Add friction formula trace and report-style calculation summary to 4.2 Friction, including variable definitions, governing-tendon walkthrough, tendon-by-tendon Kx/μα/exponent/ΔfpF/fpx trace, and Report/QA snapshot without adopting friction into effective prestress.
- COMMERCIAL.PSLOSS.6: Standardized 4.2 Friction with report-grade equation blocks using `st.latex`, a reusable loss-type result-summary card pattern at the top of the page, and source-gated substitution/result display without changing friction values or effective-prestress adoption.

- COMMERCIAL.PSLOSS.7: Polishes 4.2 Friction report trace by showing governing-tendon ties (for mirrored tendons with equal loss), adding full-tendon row-count notes and display height for tendon-by-tendon report tables, and keeping the PSLOSS.6 equation/summary pattern unchanged for future loss pages.


- COMMERCIAL.PSLOSS.9: Adds a position-dependent 4.3 Anchor Set distribution trace and friction-coupling preview while preserving equivalent anchor-set quick check and keeping final effective-prestress adoption blocked.


- COMMERCIAL.PSLOSS.10: Polishes 4.3 Anchor Set distribution wording and variable trace by separating the equivalent quick check from the position-dependent friction-coupled preview, documenting 2ΔfpF(s), ΔfpA,0, s_a, fpx,F+A(s), and the 1000 m-to-mm compatibility conversion without changing anchor-set results or effective-prestress adoption.

- COMMERCIAL.PSLOSS.11: Adds a source-gated 4.4 Elastic Shortening stage preview using adopted tendon count, Ep/Eci material source, engineer-reviewed f_cgp stage input, report-grade equation blocks, loss-summary cards, variable trace, and tendon-by-tendon sequence audit without adopting elastic shortening into final effective prestress.

- COMMERCIAL.PSLOSS.12: Polishes 4.4 Elastic Shortening summary consistency by separating average ES loss, fpx after average ES, maximum sequence ES loss, and minimum sequence stress; adds sequence-basis review wording while keeping formulas and effective-prestress adoption unchanged.
- COMMERCIAL.PSLOSS.13: Standardizes loss-percent interpretation across 4.2 Friction, 4.3 Anchor Set, and 4.4 Elastic Shortening by adding a shared component-loss / fpj basis note, non-cumulative warning, and report-summary rows without changing formulas or results.

- COMMERCIAL.PSLOSS.14: Cleans up active Prestress Losses headers and 4.1 next-step wording so the closed Friction, Anchor Set, and Elastic Shortening preview pages reflect the shared loss-percent basis standard and the workflow points to 4.5 Time-Dependent Losses next, without changing formulas or results.

- COMMERCIAL.PSLOSS.16–18: Completes the 4.5 Time-Dependent Losses source-gated preview package with a calculation-route selector, refined/time-step factor trace, approximate quick-check comparison, result-summary cards, effective-prestress handoff, editable segment age at transport defaulting to 30 days, editable span assembly duration before stressing, computed representative t_jack, and 3.8 ti reconciliation without adopting final time-dependent losses.
- COMMERCIAL.PSLOSS.20: Polishes 4.5 Time-Dependent Losses selected-age symbol consistency by using t_start for the selected time-step start age in equations, variable traces, and report rows, while retaining computed t_jack only in the construction-stage reconciliation and preserving all creep/shrinkage results.
- COMMERCIAL.PSLOSS.21: Adds a source-gated relaxation preview to 4.5 with method/stress-basis/steel-class selectors, AASHTO R1/R2 equation trace, low-relaxation quick-check comparison, and route-dependent 4.6 handoff while keeping final effective-prestress adoption blocked.

- COMMERCIAL.PSLOSS.22: Renames 4.5 to Time-Dependent Losses and splits the workflow into internal Overview, Creep, Shrinkage, Relaxation, and Handoff to 4.6 tabs while preserving creep, shrinkage, relaxation, route-selection, t_start, and handoff results.

- COMMERCIAL.PSLOSS.23: Polishes the Time-Dependent Losses handoff summary and relaxation wording so relaxation, total time-dependent preview subtotal, and fpx after time-dependent preview are reported consistently before 4.6 without changing formulas or preview values.


- COMMERCIAL.PSLOSS.24: Fixes 4.1 General Prestress Losses source-gate CR&SH handoff compatibility by avoiding direct `state["factors"]` access when the page receives a general/migrated source-gate state; displays SOURCE PARTIAL / REVIEW-compatible CR&SH handoff rows instead of crashing, without changing prestress-loss formulas or preview values.

- COMMERCIAL.UI.PSLOSS.1: Standardizes the 4 Prestress Losses in-page subpage navigation with the horizontal radio pattern used by 3 Loads, keeping sidebar synchronization, component preview source gates, and all prestress-loss formulas/results unchanged.


## COMMERCIAL.UI.PSLOSS.1

- Standardizes the 4 Prestress Losses subpage navigation with an in-page horizontal radio bar matching the 3 Loads workspace pattern.
- Keeps sidebar navigation synchronized with the in-page selector.
- Preserves all Friction, Anchor Set, Elastic Shortening, Time-Dependent Losses, and 4.6 Effective Prestress logic/results.


Previous milestone retained: COMMERCIAL.PSLOSS.25 polished 4.1 General readiness wording and pointed the workflow to 4.6 Effective Prestress.


## COMMERCIAL.UI.BRIDGE.1

- Standardizes the 2 Bridge Geometry / Section Properties subpage navigation with an in-page horizontal radio bar matching the 3 Loads and 4 Prestress Losses workspace pattern.
- Keeps sidebar navigation synchronized with the in-page selector.
- Preserves bridge description, geometry/model assumptions, section-property engine, tendon-layout reference, consistency checks, and QA/report preview logic/results.
- Carries forward COMMERCIAL.UI.PSLOSS.1 and all completed Prestress Losses component preview milestones unchanged.

## COMMERCIAL.UI.BRIDGE.2

- Standardizes the internal 2.3 Section Properties review tabs with the same in-page horizontal radio navigation pattern used by 3 Loads, 4 Prestress Losses, and 2 Bridge Geometry / Section Properties.
- Standardizes the internal 2.4 Tendon Layout Reference review tabs with the same horizontal radio pattern.
- Preserves coordinate import, section preview, adopted section properties, QA/comparison, tendon import/mapping, elevation/plan/3D views, section overlay, adopted tendon data, and tendon QA logic/results unchanged.


Previous milestone retained: COMMERCIAL.UI.HEADER.1 removed the global project/context banner card below the main app header while preserving structured context cards and all app logic/results.

Current milestone focus — COMMERCIAL.UI.SIDEBAR.1
- Remove the PROJECT STATUS diagnostic block from the sidebar so the sidebar focuses on navigation, figure mode, active context, and project JSON loading.
- Remove always-visible QA/DCR/schema cards from the sidebar; those diagnostics remain available from Project Dashboard and Report / QA.
- Preserve the horizontal subpage navigation standardized for Loads, Prestress Losses, and Bridge Geometry.
- Preserve all geometry, tendon-reference, loads, prestress-loss, QA/report, schema migration, and save/load logic/results.

Schema
- 0.4.90-commercial-ui-sidebar1-clean-project-status

## COMMERCIAL.PSLOSS.26A

- Adds a 4.6 Effective Prestress loss audit against the calculation report while keeping the PSLOSS.26 source map and total-loss %fpi preview.
- Flags the representative total loss when it exceeds the internal high-preview threshold and identifies ES + creep as the first f_cgp-driven audit target.
- Adds optional report comparison inputs for immediate F+A, elastic shortening, creep, shrinkage, relaxation, time-dependent subtotal, and total loss as % of fpi.
- Adds app-vs-report comparison rows with App − report delta and MATCH / REVIEW / DIFFERENCE / INPUT PENDING status.
- Adds an f_cgp sensitivity diagnostic that estimates the f_cgp implied by a report total-loss benchmark without changing any design result.
- Replaces fragile LaTeX formula rendering in 4.6 with a print-safe plain formula trace and relabels total loss/fpe cards as representative preview values.
- Adds explicit review gates for station/tendon effective-prestress basis and relaxation-source confirmation.
- Preserves all friction, anchor-set, elastic-shortening, creep, shrinkage, relaxation, save/load, and report logic/results; final fpe adoption remains blocked.

Schema
- 0.4.93-commercial-psloss26a-effective-prestress-loss-audit


## COMMERCIAL.PSLOSS.26B

- Adds a focused high-loss root-cause diagnosis to 4.6 Effective Prestress without changing any prestress-loss calculation or adoption logic.
- Explicitly identifies the current high representative loss as driven by elastic shortening + creep and traces both terms back to the f_cgp stage-stress basis.
- Adds a diagnosis table with source owners and next actions for total loss, ES + creep, f_cgp coupling, immediate F+A, shrinkage/relaxation, and calculation-report benchmark status.
- Adds an f_cgp stage-basis sensitivity sweep that holds F+A, shrinkage, and relaxation fixed and scales only the f_cgp-driven ES + creep block for audit triage.
- Keeps calculation-report comparison inputs and f_cgp back-calculation from PSLOSS.26A; report values are still optional audit benchmarks and do not alter the app result.
- Preserves all friction, anchor-set, elastic-shortening, creep, shrinkage, relaxation, save/load, report, and QA behavior; final fpe adoption remains blocked.

Schema
- 0.4.95-commercial-psloss26c-friction-alpha-gate

## COMMERCIAL.PSLOSS.26C

- Adds a friction α gate so the app no longer treats the merged station-polyline α as automatically eligible for global effective-prestress adoption.
- Computes tendon-by-tendon α directly from the adopted 2.4 vertical and horizontal tendon-layout profiles using the component route αtotal = sqrt(αv² + αh²).
- Compares the 2.4 component α values against the calculation-report tendon-group α benchmark while keeping the report values as a benchmark, not an unverified source of truth.
- Keeps the existing station-polyline / 3D profile friction route visible as a local/distribution diagnostic and flags possible over-counting where station interpolation/control points create nonphysical angular changes.
- Updates 4.6 to use the α-audited equivalent friction plus equivalent anchor-set quick-check as the representative immediate-loss preview, while retaining the local station F+A envelope as diagnostic only.
- Preserves final fpe adoption as REVIEW/BLOCKED until the friction α audit, equivalent anchor-set basis, elastic-shortening sequence, time-step age source, and relaxation source are all closed.

Schema
- 0.4.95-commercial-psloss26c-friction-alpha-gate

## COMMERCIAL.PSLOSS.26D

- Adds a creep report-match audit route for 4.5 Time-Dependent Losses: the selected route now uses BG40-style incremental `Δktd = ktd(tf) − ktd(t_start)` by default, while the former direct-elapsed `ktd(tf − t_start)` route is retained as diagnostic only.
- Exposes selected ψ, report-match ψ, direct-elapsed diagnostic ψ, creep loss delta, and a PSLOSS.26D creep-basis audit table so inflated creep can be traced without hard-coding the report result.
- Updates relaxation to use the BG40 low-relaxation interaction expression `0.30[20.0 - 0.4ΔfpES - 0.2(ΔfpSH + ΔfpCR)]` with negative values capped at `0.0 MPa`; the older AASHTO R1/R2 and 2.4 ksi routes remain visible only as diagnostics/quick checks.
- Preloads the 4.6 App-vs-report benchmark table with BG40 report values for friction, anchor set, elastic shortening, creep, shrinkage, relaxation, total loss, and fpe. These are comparison inputs only and do not drive final adoption.
- Keeps 4.6 Effective Prestress as PREVIEW / REVIEW REQUIRED. The app still does not certify final fpe until friction α, equivalent anchor set, ES sequence, creep route, relaxation basis, and final combination gates are closed.

Schema
- 0.4.96-commercial-psloss26d-creep-relaxation-audit

## COMMERCIAL.PSLOSS.26E

- Changes the friction basis from report-equivalent / mismatch-gated comparison to the engineer-confirmed physical cumulative 3D deviator route. Bend point and physical deviator stations in the adopted 2.4 tendon layout are treated as real tendon direction-change/contact points.
- Uses the physical 3D friction average as the selected 4.6 representative friction component, while retaining the 2D component-alpha route and BG40 report-equivalent alpha only as comparison traces.
- Updates 4.2 Friction cards, alpha audit wording, 4.6 source map, component handoff, driver table, and App-vs-report comparison so the lower report friction value is no longer allowed to override physical tendon geometry.
- Keeps 4.6 Effective Prestress in PREVIEW / REVIEW REQUIRED because ES sequence, time-step age source, relaxation/manufacturer basis, and final report adoption still need engineer sign-off.

Schema
- 0.4.97-commercial-psloss26e-physical-alpha-basis

## COMMERCIAL.PSLOSS.26F

- Adds a dedicated 4.6 CSiBridge final-stage loss input block. The recommended CSiBridge percentage is calculated as the area-weighted average total stress loss divided by fpi/fpj, not from the governing local tendon loss.
- Makes each prestress-loss page show the correct average component %loss handoff basis: average physical 3D friction, average equivalent anchor set, average elastic shortening, and average time-dependent losses. Local maximum/govening tendon values remain visible as diagnostics only.
- Keeps tendon-specific/local loss traces available for QA while clearly separating them from the single global fpe / Pe / CSiBridge lump-sum total-loss input.
- Retains 4.6 as PREVIEW / REVIEW REQUIRED until the remaining ES sequence, t_start, relaxation/manufacturer, and final report adoption gates are signed off.

Schema
- 0.4.98-commercial-psloss26f-csibridge-average-loss-handoff


## COMMERCIAL.PSLOSS.26G

Clean Prestress-Loss Workspace and Collapsed Calculation Trace

Schema:

- 0.4.99-commercial-psloss26g-clean-loss-workspace-trace-collapse

Changes:

- Reorganized 4 Prestress Losses as a design-handoff workspace instead of an audit-heavy workspace.
- Kept each loss page focused on the selected average loss, percent of fpi/fpj, downstream feed status, and CSiBridge/design-use value.
- Moved formula blocks, substitution walkthroughs, tendon-by-tendon tables, report benchmark comparisons, source maps, and diagnostics into collapsed Calculation trace / QA expanders.
- Preserved all engineering formulas and traceability while reducing main-page clutter.
- Kept 4.6 focused on the CSiBridge final-stage total loss percent, fpe, Pe, and component average chain.

## COMMERCIAL.PSLOSS.26H

Auto f_cgp Stage-Stress Source

Schema:

- 0.4.100-commercial-psloss26h-auto-fcgp-stage-stress

Changes:

- Removed the main-page editable `f_cgp` number input from 4.4 Elastic Shortening to prevent accidental manual edits from corrupting ES, creep, and CSiBridge total-loss results.
- Added a read-only `f_cgp` stage-stress source card and trace table on the 4.4 main page.
- Added an advanced-only manual override inside the Calculation trace / QA expander; enabling it marks the stage-stress source as `MANUAL OVERRIDE` and keeps final loss adoption in review.
- Synchronized the selected stage-stress source with the legacy `prestress.fcgp_mpa` key so existing ES and creep formulas continue to use one source of truth.
- Preserved the ES formula, average substitution, and tendon-by-tendon sequence trace in the collapsed QA expander.


## COMMERCIAL.PSLOSS.26I

Final loss status polish and stage-source consistency cleanup.

Changes:

- Locked 4.5 prestress-loss start age to the computed construction-map t_jack by default.
- Renamed Time-step age source to Prestress-loss start age for clearer engineering intent.
- Replaced ambiguous PREVIEW ONLY component cards with ACTIVE IN 4.6 / source-blocked status semantics.
- Changed f_cgp wording from auto-calculated to source-derived/read-only unless a future staged-analysis calculation is wired.
- Recolored average component cards that feed 4.6 as green/pass; diagnostic/local maxima remain orange/warn.
- Replaced Section 4 trace expanders with toggles to reduce PDF glyph artifacts while keeping calculation trace available.

Schema:

- 0.4.101-commercial-psloss26i-final-loss-status-polish

## COMMERCIAL.TENDON.2.4H

Auto-adopted tendon source UX simplification.

Changes:

- Auto-adopts the first valid tendon model as the downstream design source when the imported General / Vertical / Horizontal tables pass source checks and no adopted snapshot exists.
- Hides the redundant Adopt / Re-adopt button when the working model fingerprint already matches the adopted design source.
- Shows a compact “No action required” locked-state message for the normal adopted workflow.
- Adds a changed-working-model state with a concise adopted-vs-working comparison before updating the design source.
- Moves re-adoption controls and Clear adopted tendon source into a collapsed Manage adopted source / QA section; the destructive clear action is now the only red/danger-style action.
- Preserves the tendon source gate so downstream prestress-loss and report checks continue to read only the adopted snapshot, not transient imports.

Schema:

- 0.4.103-commercial-tendon24i-span-source-consistency-polish

## FEA.5B2 visual-integrity polish

- Governing annotations now move inward automatically when the governing point is near the left or right chart edge, preventing label clipping at end cuts.
- FEA station identity is displayed to four decimal places in governing cards, summary tables, chart hover text, and compact/detailed scalar-envelope tables.
- The underlying imported forces, envelopes, source semantics, and downstream-disconnection policy are unchanged.

## Streamlit Cloud native-crash guard

- Production pandas is pinned to `2.3.3` (Python 3.14 compatible).
- `pd.options.future.infer_string = False` is set immediately after importing pandas.
- This avoids pandas 3.x automatic Arrow-backed string inference, the exact native path shown in the Streamlit Cloud crash log (`pandas.core.arrays.string_arrow` → `pyarrow.libarrow`).
- Plotly remains pinned to `5.24.1`.


## COMMERCIAL.FEA.5E — QA / Source Trace and Downstream Readiness

- Closes Section 5.5 as a read-only source-package QA workspace with Summary, Integrity Gates, Governing Trace, and Downstream Readiness views.
- Recomputes persisted payload integrity from preserved source rows instead of trusting stored summary values alone.
- Audits stage inventory, finite numeric values, duplicate source identities, cut/station identity, case/step coverage, station bounds, units, semantic counts, compact-envelope source links, SHA trace, Transfer single-state contract, and the common cross-stage station map.
- Traces any P, V2, T, or M3 minimum, maximum, or maximum-absolute value through the compact envelope to the original OutputCase, StepType, SourceState, source row, workbook, and SHA fingerprint.
- Shows companion P–V2–T–M3 values from the original source row while explicitly distinguishing SINGLE STATE simultaneous vectors from COMPONENT ENVELOPE audit-only companion fields.
- Adds a downstream readiness matrix: Sections 6–8 may be source-ready but remain NOT CONNECTED; Section 9 remains SOURCE MISSING until a displacement/deformation export is imported.
- Does not run or certify ULS flexure, ULS shear/torsion, SLS stress, or deflection checks.
- Retains the Streamlit Cloud native-crash guards: `pandas==2.3.3`, `plotly==5.24.1`, and `pd.options.future.infer_string = False`.


## UI.3.2B trace-action polish

- Replaces flat quick-preset buttons with two bordered verification cards.
- Uses prominent primary action buttons with explicit “Run … verification” labels, preset descriptions, and hover help.
- Keeps custom stage/component/extremum selectors directly below the verified actions.

## COMMERCIAL.FLEXRESOLVE1 — signed full-span flexure review

- Section 6.3 defaults to all selected/reviewed ULS cases; individual cases and compression directions remain available. Actual Before/After cut identities and signed source envelopes are retained.
- Both PT-only directional resistance credits are evaluated independently of demand. Orange positive/negative lines plot the minimum credited bound across selected cases. Open square at zero = no established positive PT-only resistance, NOT physical zero full-section capacity. Unknown states remain gaps. D/C is case-correlated, not an arbitrary quotient of independent plotted envelopes.
- Conditional tension-controlled unbonded-girder trial factor is 0.90 under AASHTO 2020 5.5.4.2; no hollow-column factor is applied. The net tensile strain classification (5.6.2.1) remains unverified, so the output is a trial, not full-design acceptance. A same-cut 0.75 sensitivity is provided; it is not a full-span 0.75 design check.
- Original existing confirmed review source fingerprints retain compatibility where unchanged; a changed material/loss/source still invalidates the reviewed basis. Section 6 Word and CSV include both direction results. Section 7–9 mechanisms and material/property values are unchanged.
- See QA_FLEXRESOLVE1.md.

## COMMERCIAL.SHAREDULS1 — reuse Section 5 ULS results for Section 7

- Default Section 7.1 and 7.7 source: existing Section 5 ULS containing external actions + secondary prestress (primary excluded), with signed primary effective PT actions derived from adopted Section 2.4 profiles and current Section 4.1 loss ledger. No second ULS workbook is needed for this route.
- For the alternative segmental member method (AASHTO LRFD 2020 5.12.5.3.8b), add signed local Vp at factor 1.0 to each individual cut's signed Min and Max. The spatial reconstruction preserves the loss solver, jacking direction, friction, seating and time-dependent compatibility shifts, and checks reconciliation to the current per-tendon ledger. Retain Before/After identity. Raw Section 5 and Section 6 flexure, transfer and final SLS calculations are not changed; final SLS already includes total PT for the user's workflow.
- Restricted to verified aligned straight symmetric external PT; residual lateral/torque/moment cancellation tested across solver knots and cuts. Other configurations use the optional previously supported dedicated concrete-only result route. User confirms source role, signs, final Pe and applicable scope once before calculation. No evidence of the CSiBridge source role can be inferred merely from the Excel filename or toggle.
- Section 7.3 shows raw FEA Min/Max, signed primary Vp, corrected design envelope, and symmetric concrete shear cap within the reviewed B-region. Section 7.4 displays unchanged torsion when symmetry is reconciled, with no unsupported standalone torsion resistance. Word and CSV preserve chronology/trace and equations. Joint demand can reuse derived actions; elastic ULS joint contact also requires verified positive M3 top compression, centroid datum and applicable joint geometry. Actual key geometry, net dimensions, reinforcement, D-regions and independent design acceptance remain separate.
- See QA_SHAREDULS1.md. Existing Project JSON schema unchanged; old dedicated reviews remain supported.
