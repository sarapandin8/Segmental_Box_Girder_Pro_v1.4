from io import BytesIO
from docx import Document
from docx.shared import Inches
from visualization.csi_flexure_benchmark import comparison_chart
from visualization.report_span_figures import png
from core.report_style import apply_profile, CONTENT_WIDTH
from core.design_review_report import _table
from core.csi_flexure_benchmark import bonded_formula_probe

def build_report(result, sensitivity=None, invert=True):
    d=Document()
    apply_profile(d, {"name":"CSI Flexure Benchmark", "bridge_object":result["bridge"]}, mode="compact")
    d.add_heading("ULS Flexure — CSiBridge Benchmark",0)
    d.add_paragraph(f"{result['bridge']} | {result['request']} | {len(result['rows'])} matched section cuts")
    d.add_paragraph("EXTERNAL REFERENCE ONLY — CSI Design/Rating and raw Bridge Object Forces differ; no design acceptance.")
    d.add_paragraph(f"CSI station offset = {result['offset']:.5f} m; {len(result['cases'])} imported app cases. CSI SHA-256: {result['sha256']}.")
    d.add_picture(png(comparison_chart(result,invert=invert)),width=Inches(CONTENT_WIDTH-0.8))
    d.add_paragraph("Figure 1. Cyan: imported CSI demand envelope; orange: imported signed CSI resistance; teal: raw app M3 envelope; purple: app restricted resistance at the demand-governing case, with gaps retained. No missing capacity is inferred.",style="Caption")
    g=result["csi_governing"]; a=result["app_governing"]
    d.add_heading("Governing results",1)
    dc=max(g["CSI_DC_Pos"] or 0,g["CSI_DC_Neg"] or 0)
    _table(d,["Item","CSI reference","App restricted review"],[
        ("Governing D/C",f"{dc:.4f}",f"{a['D/C']:.4f}" if a else "N/A"),
        ("Cut / local station",f"{g['Cut']} {g['Location']} / {g['x']:.5f} m",f"{a['Cut']} {a['Side']} / {a['Station (m)']:.5f} m" if a else "N/A"),
        ("Concrete f′c (MPa)",f"{g['FcConc']/1000:.2f}",f"{result['app_fc']:.2f}"),
        ("Resistance factor",f"{g['PhiFactor']:.5f}",f"{result['app_phi']:.5f}"),
        ("Effective stress (MPa)","Not in export",f"{result['app_fpe']:.2f}"),
        ("CSI positive fps / app endpoint fps (MPa)",f"{g['EqFpsForPos']/1000:.2f}",f"{min(a['low']['fps'],a['high']['fps']):.2f}–{max(a['low']['fps'],a['high']['fps']):.2f}" if a and a["low"] and a["high"] else "N/A"),
        ("Unresolved CSI demanded cuts",str(result["csi_unresolved"]),"See app review")],[2.4,2.0,2.2])
    if a:
        matched=next((r for r in result["rows"] if r["Cut"]==a["Cut"] and r["Location"]==a["Side"]),None)
        if matched:
            d.add_heading("Same-cut comparison",1)
            _table(d,["Quantity","CSI","App"],[
                ("Positive M3 envelope (kN·m)",f"{matched['DemandMax']:,.2f}",f"{matched['AppDemandMax']:,.2f}"),
                ("Minimum signed M3 envelope (kN·m)",f"{matched['DemandMin']:,.2f}",f"{matched['AppDemandMin']:,.2f}"),
                ("Positive resistance (kN·m)",f"{matched['ResistPos']:,.2f}",f"{matched['AppMrPos']:,.2f}" if matched["AppMrPos"] is not None else "N/A"),
                ("Maximum demand case",matched["ComboMax"],matched["AppComboMax"])],[2.8,1.9,1.9])
            probe=bonded_formula_probe(matched)
            if probe and probe["fps_match"] and probe["mr_match"]:
                d.add_paragraph(f"Reverse-check at this cut: fpu(1 − k c/dp) = {probe['fps_mpa']:.3f} MPa; φ Aps fps (dp − a/2) = {probe['Mr']:,.2f} kN·m, matching the exported positive result. This is the bonded-form equation; it is not evidence that the physical external tendon can be treated as bonded. Verify actual CSI design parameters.")
    if sensitivity and a:
        d.add_paragraph(f"Conditional sensitivity at governing app cut: φ=0.90, no wall multiplier; recalculated Mr={sensitivity['Mr']:,.2f} kN·m; D/C={sensitivity['dc']:.4f}. Not a verified design result. Tension-control and factor applicability require verification under AASHTO 2020 5.5.4.2 / 5.6.2.1.")
    d.add_paragraph("Reconcile material, tendon bonding and primary/secondary prestress force definitions before validation. Never substitute CSI capacities for independent app design.")
    b=BytesIO();d.save(b);return b.getvalue()
