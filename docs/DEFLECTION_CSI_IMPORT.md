# Section 9 — CSiBridge vertical displacement review

The application reviews sampled results from CSiBridge; it does not run CSiBridge or compute staged-construction deformation. No legacy BG40 displacement or default span/800 criterion is adopted.

## 1. Export the relevant cases

Use the same accepted analysis run, bridge object, station datum and vertical response line. In CSiBridge Home > Display > Show Bridge Superstructure Forces/Stresses/Displacements (wording may vary in 2017), select the bridge object and the appropriate Displacement, Vertical response and location. Select the intended case/combo, choose the available Max/Min envelope for multivalued cases, and Export to Excel. Use actual stations including both bearing center locations, with adequate additional sampling. The source must be measured along the confirmed station axis and direction. CSI's documented bridge result displacement axes follow its layout-line system (including grade and superelevation); verify suitability for the project's vertical criterion or obtain an appropriate global vertical result. Do not infer the component from a force export or from its file name.

CSI help: https://docs.csiamerica.com/help-files/csibridge/Home_tab/Display_panel/Show_Bridge_Forces_Stresses.htm

Upload every relevant case, mapped separately:

- Transfer stage **total** signed displacement, including correct transfer loads, prestress and support configuration for the actual basis.
- Final sustained **total** displacement (recommended for net camber and required if the report must state net camber); not the final total service envelope.
- Final service **total** signed displacement/envelopes including the adopted final prestress and other appropriate service actions.
- Incremental railway **live load + required impact/dynamic effect** only at service level; separately solved/exported. No additional factors applied by the app. Do not subtract independent SLS and sustained envelope results to manufacture live-load displacement.

The original 2017 displacement export workbook has not yet been supplied for BG45. The explicit mapping interface supports .xlsx and .xls with numeric Excel rows; native export compatibility requires testing with the actual file. If its layout is unsupported, retain the original and extend the adapter. Do not alter numeric values to fit the importer.

## 2. Map the workbook in Section 9.1

One exported load case and physical response line per selected worksheet/row range. Preview the original rows, set the actual header row, first/last numeric rows (skip unit/title rows explicitly) and map the distance and signed vertical response. Example table shapes (schematic, not actual project values):

- Single: Distance | Vertical displacement.
- Wide envelope: Distance | Min | Max.
- Long envelope: Distance | Vertical displacement | StepType (explicit Min or Max; one complete pair at each actual station).

Explicitly select station units m or mm; displacement units mm or m; whether positive in the source means upward or downward. Exact duplicate station/step values are deduplicated with all source rows retained. Conflicting duplicate station/step values block import; do not average different locations. A visibly labeled tendon-loss or force table is rejected. The app cannot infer exact CSI settings from generic column names; confirm the load case and data basis. Distinct role/case identity is required; duplicate histories across roles are blocked. Several genuine cases may be adopted for the same role.

Confirm bridge object, run, response line and source reference. Save sources, which persist in Project JSON without changing the prestress, section, geometry or force imports.

## 3. Confirm review basis and limit

- Select both actual bearing-center stations common to all mapped sources; do not substitute the nominal span or physical section-cut extent. Enter the approved effective design span used for the project criterion separately. The example nominal BG45 dimension and actual imported section-cut length do not by themselves establish bearing-to-bearing span.
- Review sampling adequacy and enter the maximum allowed station gap. No extrapolation or interpolated support value. The result is only at actual samples and cannot prove no between-sample peak.
- Select the applicable datum: absolute source, already support-chord relative (bearing values approximately zero), or calculate relative to the actual support chord. For envelopes the latter gives a conservative independent interval bound; it is not a simultaneous deflection curve. Same line and support motion must be physically applicable.
- Enter the approved railway/project live-load criterion as L/N or a direct mm limit, with code/project reference and applicable direction. No implicit highway criterion. For upward/downward extrema, positive is upward internally. If limit means both directions, select maximum absolute value. If criterion is specifically downward, select downward.
- Review exact load composition, prestress state and complete case coverage. Confirm and save. A source, material, loading, section, prestress or project-context change invalidates the review; re-review before exporting.

## 4. Read results

Section 9.2 shows signed transfer, net sustained (if supplied), and final total service data. Section 9.3 shows the incremental live-load result, entered limit and governing D/C. QA / Report Preview shows all reviewed cases, original workbook rows, hash, the signed curves and CSV traces. Chapter 9 of Word contains the criterion, vertical displacement diagrams, case summary, worked governing substitution and limitations.

Within entered limit means only the sampled vertical live-load criterion was satisfied; not full railway serviceability or code compliance. Track twist, transverse and differential displacement, rotation, dynamic comfort, construction camber tolerance and long-term creep/shrinkage effects are separate engineering checks. A linear prestress-case multiplier does not reproduce staged-construction deformation. No real BG45 displacement value was evaluated in this checkpoint.
