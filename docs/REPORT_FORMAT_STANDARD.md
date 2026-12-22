# Calculation report presentation standard

The owner supplied BG45_Final.docx as the layout reference. Preserve the
nine chapter titles and their order; use its hierarchy, white A4 page,
asymmetric margins, Tahoma 9.5 pt, dark blue chapter titles, lighter blue
subheadings, restrained grey tables, the thin blue rule and the two-line
header. Standard and Detailed chapter headings begin a new page; Compact
uses continuous chapter flow after the contents page. The contents page uses the
reference's chapter list, without invented page numbers.
The draft footer with page field is a deliberate QA addition.

## Graphs and drawings
- CSiBridge-style *data plots*, not simulated software screenshots.
  White plot face, neutral grid, black zero, blue envelope edges and point
  markers, pale cyan fill, orange applicable limit lines. Plot real stations
  with stated units, source/load case, sign convention and stage. Keep
  nominal span separate from actual cut extent. Do not imply reviewed
  intermediate points or coincident extremes. Do not draw a common limit
  across unlike case limits. Compression limit magnitude is plotted negative
  for tension-positive normal stress.
- Future individual load-case response plots should use consistent colors
  across force components and chapters; signed force/moment conventions
  must follow the verified import. Preserve the user's familiar graph style.
- Four independent SLS stress diagrams: top transfer, top final service,
  bottom transfer, bottom final service. Current signed envelope graphs
  show only current reviewed data.
- Section diagrams, tendon layout, shear flow and joint details may be
  redrawn as clean, legible engineering graphics, using actual adopted
  geometry. No historic project image is evidence of a new calculation.
- Other missing figures, including deflections, remain pending until their
  source/calculation is verified.

## Scope and future report sections
Use the original chapter structure. Fill the existing subsections as the
corresponding verified calculation module becomes available; additional
review topics may be added without renumbering preceding chapter titles.
Preserve the friction, anchorage, elastic shortening, time-dependent and
combined loss sections; add CSiBridge handoff. Retain ULS shear/torsion and
reinforcement chapters and add dry-joint verification with its own source,
contact and resistance basis. The current joint subsection follows the app
7.7 review number; full report subsection mapping is still outstanding.
Provide editable equations, tables, governing substitutions, units,
source/code references and clear scope/status.

## Data and release boundary
Only current adopted/reviewed project data may populate the report.
The sample's prior BG40/other geometry, material assumptions, reference
percentages, code editions, screenshots and PASS labels are not transferred.
Do not bundle the user-provided DOCX. The report-format checkpoint does not
complete calculations or constitute a final design report.

## Spreadsheet calculation sheet format (REPORTCALCSHEET.1)

Use native editable five-column Word tables: Calculation, Formula,
Substitution, Result, Unit. Keep full symbolic basis, numerical operations
and displayed result separate; group related steps by current source and
actual governing case, with article reference and trace adjacent. The
shared core/calculation_sheet.py helper fixes widths inside the existing
A4 margins, repeats headers, prevents row splitting and right-aligns bold,
blue-tinted result cells. Retain ordinary schedules and response summaries
as regular tables. No screenshot of a spreadsheet or live Excel formulas.

Inputs/results in the display may be rounded; calculations retain the
original solver precision. Conditional references, scope limitations,
withheld resistance, missing sources and stale checks are never replaced
by a fabricated numeric result or a PASS. New calculation modules should
populate the same format when their actual source and governing trace are
available. The full calculation report is still under development.

## Report input and geometry chapters (REPORTINPUTS.1)

- Chapter 1 records the saved code, material and load basis; distinguish
  entered FEA settings from independently computed schedule totals and
  available helper results. Show only existing helper methods, formula,
  substitution, result, unit and applicable recorded basis. Do not infer
  load combination factors from output case names; group the actual IDs
  by source stage and response type. Seismic inputs are not a seismic check.
- Chapter 2 displays nominal span and independently imported cut/profile
  extent; neither establishes bearing centers. Contradictory stored model
  descriptors and support station labels trigger explicit review warnings.
  Current locked, fingerprint-reconciled tendon geometry is reproduced
  directly; linear paths joined, other paths plotted as points. Strand
  sizes/stressing order are shown only from a reconciled confirmed schedule.
  No fictional finite element model image or unverified bonding inference.
- Chapter 3 shows coordinate-reconciled concrete shape with actual voids
  and centroid on equal scales; the signed polygon-derived gross area,
  centroid, inertia and section-modulus equations use the shared
  calculation sheet. J and AS2 remain separately stored properties, not
  validated local capacities. Withhold diagram and derivation if current
  saved geometry and properties fail reconciliation.
- Review candidates preserve original input values and identify uncertainties;
  no old report numbers are copied as design values and no result is promoted
  solely because a file source is integrity-ready. Missing engineering checks
  remain NOT EVALUATED. The release does not change the analysis engines.

## Loss and force result chapters (REPORTRESULTS.1)

- Chapter 4 consumes only current audited, converged representative loss
  output with a separate report-ledger gate. Preserve the exact solver
  precision for reconciliation, round only displayed numbers. Reconcile
  each imported tendon area and jack force, six signed component changes,
  simultaneous stage IDs, release/final effective stress and force, and
  the final time history and system-level force-based percentage.
- Use the existing model's numerical substitutions and mean/total
  relationships. Local end-stress diagnostic is separate from arc-length
  mean friction, draw-in uses compatibility, jacking-only elastic
  shortening is distinct from permanent-load interaction. Include actual
  saved time-step history and existing material-function trace. The
  representative solver and its independent same-model numerical audit
  are not staged FEA, physical verification or design acceptance.
- Show only the recorded current trial factor and its own basis. A
  section-force proxy is not a physical Pe match; an app proxy is not CSI
  evidence. An entered tendon-total factor reports the recorded target
  and arithmetic reconciliation, not independent model verification.
- Chapter 5 plots independent raw-row scalar bounds (P, V2, T and M3)
  for each current integrity-ready stage, preserving source signs, units,
  exact section-cut IDs, Before/After and row trace. Both same-station
  cuts remain visible. No response or concurrence inferred between
  cuts or across cases; no final-loss rescaling or inference of load
  combination coefficients or Include Tendon Forces flag. Reversed
  case Min/Max pairs and untraceable source rows withhold that stage's
  figures. Transfer is a single-state trace when the source satisfies
  its single-case contract. Provide independent signed minimum and
  maximum for each component with its own case, step, cut, station and
  Excel row. Source-ready is not design-ready.


## Selectable report scopes

The export screen defaults to Standard. Compact preserves all governing equations,
source labels, design limitations and statuses but omits the individual signed
component ledger in favor of system means and individual final forces/losses.
Detailed also includes the full saved representative loss step history, and an
appendix of independent per-case P/V2/T/M3 extrema only for integrity-ready
sources. The appendix does not establish coincident forces or approval.
Report mode is stamped on the contents page, Word metadata and filename; it
never modifies project JSON or solver results. Page count targets are indicative.


## Chapter 6 figure and numerical-audit convention

Use same-case Mu vs restricted Mr lower bound for the governing review case,
with separate top and bottom compression and actual Before/After cut order.
Unresolved and absent values remain gaps. The net section figure shows the
actual polygon and voids clipped at each solved axial endpoint, together with
the equivalent projected tendon depth, not an invented tendon arrangement.
Print the independent clipping/equilibrium numerical audit with unresolved
counts and explicit model limitations in every report mode. This verification
does not establish code compliance or a current BG45 design result.


## Chapter 7 member and joint numerical-audit convention

Member B-region ratios and steel requirements remain separate from dry-joint
web demand, gross-section contact and key resistance. The member result
includes independent US customary arithmetic over signed force-domain corners;
provided-steel ratios use explicit substitutions. Preserve actual cut/side order.
Joint local case/cut bounds are diagnostic only: compare the unchanged global
independent-extrema bound to those diagnostics and record its margin.
Use the same adopted demand/resistance in all three report modes. If CAD
bounding dimensions differ from adopted polygon dimensions by more than 1 mm,
print the difference and reconciliation reference or withhold resistance.
This is a documentation trigger, not a structural acceptance tolerance.
The contact numerical trace checks the same elastic model at the exact
vertices/corners; a legacy dry benchmark is not LRFD 2020 acceptance.
