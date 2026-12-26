"""Editable English review report. Never certifies a completed design."""
from io import BytesIO
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from core.sls_stress_review import current_review, wall_reduction
from core.uls_flexure_review import current_review as current_uls_review
from core.fea_results import STAGE_LABELS
from core.dxf_geometry_review import current_record
from core.joint_envelope import current as current_joint
from core.member_shear_torsion import current as current_member, CVC, CAP, DIM, MIN_AV, KSI
from core.deflection_review import current as current_deflection, ROLES as DEFLECTION_ROLES
from core.calculation_sheet import calculation_sheet as _sheet
from core.report_frontmatter import add_criteria, add_model, add_section
from core.report_losses import add_losses, report_handoff_status
from core.report_forces import add_forces, add_case_extrema_appendix
from core.flexure_figures import moment_figure, section_figure, cut_order
from core.shear_torsion_figures import joint_bound_figure
from core.design_summary import snapshot as review_snapshot, display_rows
from core.report_style import (apply_profile, contents_page, chapter, response_axes, CONTENT_WIDTH,
                               ENVELOPE_BLUE, ENVELOPE_FILL, LIMIT_ORANGE, REPORT_MODES)

def _table(doc,headers,rows,widths):
    widths=[CONTENT_WIDTH*w/sum(widths) for w in widths]
    t=doc.add_table(rows=1,cols=len(headers));t.style="Table Grid";t.autofit=False
    borders=OxmlElement("w:tblBorders")
    for edge in ("top","left","bottom","right","insideH","insideV"):
        b=OxmlElement("w:"+edge);b.set(qn("w:val"),"single");b.set(qn("w:sz"),"4");b.set(qn("w:color"),"BFBFBF");borders.append(b)
    t._tbl.tblPr.append(borders)
    for col,w in zip(t.columns,widths):col.width=Inches(w)
    for i,(cell,v) in enumerate(zip(t.rows[0].cells,headers)):
        cell.width=Inches(widths[i]);cell.text=str(v)
        p=cell.paragraphs[0];p.paragraph_format.keep_with_next=True
        for r in p.runs:r.bold=True;r.font.color.rgb=RGBColor.from_string("1F4E79")
        sh=OxmlElement("w:shd");sh.set(qn("w:fill"),"F2F2F2");cell._tc.get_or_add_tcPr().append(sh)
    trpr=t.rows[0]._tr.get_or_add_trPr();trpr.append(OxmlElement("w:tblHeader"))
    for values in rows:
        row=t.add_row()
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for i,(cell,v) in enumerate(zip(row.cells,values)):
            cell.width=Inches(widths[i]);cell.text=str(v)
    for row in t.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.space_after=Pt(1.5);p.paragraph_format.space_before=Pt(1.5)
                for run in p.runs:run.font.size=Pt(9)
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
    return t

def _n(v,nd=3):return "Not set" if v is None else f"{float(v):,.{nd}f}"

def _stress_sheet(doc, trace, reserve=None, tag=None):
    """Present the same stored governing vector and coefficients in separate rows."""
    v=trace["components"];co=trace["coefficients_mpa"]
    terms={k:v[k]*co[k] for k in ("P","M2","M3")}
    sig=sum(terms.values())
    rows=[(label,formula,f"{v[k]:,.3f} × {co[k]:.9g}",_n(terms[k],4),"MPa")
          for label,formula,k in (("Axial stress","P × kP","P"),("Bending M2","M2 × k2","M2"),("Bending M3","M3 × k3","M3"))]
    rows.append(("Signed stress σ","σP + σ2 + σ3"," + ".join(f"({terms[k]:.4f})" for k in terms),_n(sig,4),"MPa"))
    if reserve is not None:
        sign=-1 if tag=="min" else 1
        rows.append((tag.title()+" compression","−σ "+("−" if sign==-1 else "+")+" reserve",
                     f"−({sig:.4f}) "+("−" if sign==-1 else "+")+f" {reserve:.4f}",_n(-sig+sign*reserve,4),"MPa"))
    _sheet(doc,rows)
    doc.add_paragraph(f"Excel rows P/M2/M3: {trace['source_rows']['P']}/{trace['source_rows']['M2']}/{trace['source_rows']['M3']}. Coefficients kP, k2 and k3 include the reviewed section properties, signs and unit conversion.",style="Caption")


def _prestress_sheet(doc, loss, *, include_components=True):
    area=sum(t["Aps (mm²)"] for t in loss["tendons"])
    pj,pe=loss["pj_kn"],loss["pe_kn"]
    _sheet(doc,[
        ("Jacking force Pj","Σ Pj,i","Sum of adopted tendon jacking forces",_n(pj,2),"kN"),
        ("Final effective Pe","Σ Pe,i","Sum of solved mean tendon forces",_n(pe,2),"kN"),
        ("Mean final fpe","1000 Pe / Aps,total",f"1000 × {_n(pe,3)} / {_n(area,2)}",_n(loss["fpe_mpa"],2),"MPa"),
        ("Final net loss","100 (1 − Pe/Pj)",f"100 × (1 − {_n(pe,3)} / {_n(pj,3)})",_n(loss["loss_pct"],3),"%")
    ])
    if include_components:
        _table(doc,["Component","Area-weighted mean (MPa)"],[
            (k,_n(loss["components"][k],3)) for k in ("friction","anchorage","elastic","creep","shrinkage","relaxation")
        ],[3.6,3.0])
    doc.add_paragraph("Elastic component is the signed net elastic change in the solver, including its permanent-load interaction; not a separate CSI case deduction. Component values are solver outputs, not a substitute for the combined force-based net loss.",style="Caption")


def _factor_sheet(doc, factor):
    if factor["basis"]=="section_proxy":
        a=factor["section_evidence"]
        rows=[("Axial trial factor","1 − ∫ΔN/∫Npt",f"1 − {a['td_N_integral']:.6g} / {a['pt_N_integral']:.6g}",_n(factor["factor"],5),"—"),
              ("Moment diagnostic","1 − ∫ΔM3/∫M3pt",f"1 − {a['td_M3_integral']:.6g} / {a['pt_M3_integral']:.6g}",_n(a["moment_factor"],5),"—")]
    else:
        rows=[("Prestress-case factor","(Pe − Pperm) / Ppt",f"({_n(factor['target_pe_kn'],3)} − ({_n(factor['permanent_case_kn'],3)})) / {_n(factor['pt_case_kn'],3)}",_n(factor["factor"],5),"—")]
    _sheet(doc,rows)


def _stress_figure(review, stage, face):
    """Separate signed top/bottom envelopes from actual cut values."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from collections import defaultdict
    fig=Figure(figsize=(7.0,2.75),layout="constrained",dpi=220)
    FigureCanvasAgg(fig)
    ax=fig.subplots()
    bycut=defaultdict(list)
    for row in review["rows"]:
        if row["Stage"]==stage:bycut[(row["Station (m)"],row["Cut"],row["Side"])].append(row)
    cuts=sorted(bycut,key=cut_order)
    xx=[k[0] for k in cuts]
    lo=[min(v[f"{face} min (MPa)"] for v in bycut[k]) for k in cuts]
    hi=[max(v[f"{face} max (MPa)"] for v in bycut[k]) for k in cuts]
    response_axes(ax,"Stress (MPa)")
    ax.axhline(0,color="#303030",linewidth=1.0)
    if xx:
        ax.fill_between(xx,lo,hi,color=ENVELOPE_FILL,alpha=.8)
        ax.plot(xx,lo,"o-",color=ENVELOPE_BLUE,markersize=2,linewidth=.95,label="Minimum")
        ax.plot(xx,hi,"s-",color=ENVELOPE_BLUE,markersize=2,linewidth=.95,label="Maximum")
        limits={(v["Compression limit (MPa)"],v["Tension limit (MPa)"]) for v in review["summaries"] if v["Stage"]==stage}
        if len(limits)==1:
            comp,tens=next(iter(limits))
            for value,label in ((-comp if comp is not None else None,"Compression limit"),(tens,"Tension limit")):
                if value is not None:ax.axhline(value,color=LIMIT_ORANGE,linestyle="--",linewidth=1,label=label)
        ax.legend(fontsize=7.5,loc="best",frameon=False,ncol=2)
    else:
        ax.text(.5,.5,"No reviewed results",ha="center",va="center",transform=ax.transAxes)
    ax.set_title(f"{'Transfer' if stage=='transfer' else 'Final service'} — {'full outer perimeter' if face=='Stress' else face.lower()+' extreme elevation'}",fontsize=10)
    out=BytesIO();fig.savefig(out,format="png",dpi=220);out.seek(0);fig.clear();return out

def _flexure_figure(r):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from collections import defaultdict
    fig=Figure(figsize=(7,3.7),layout="constrained",dpi=190);FigureCanvasAgg(fig)
    axes=fig.subplots(1,2,sharey=True,sharex=True)
    for ax,face in zip(axes,("Top","Bottom")):
        groups=defaultdict(list)
        for row in r["rows"]:
            if row["Compression face"]==face:groups[(row["Station (m)"],row["Cut"],row["Side"])].append(row)
        keys=sorted({(row["Station (m)"],row["Cut"],row["Side"]) for row in r["rows"]},key=cut_order);xs=[k[0] for k in keys]
        ys=[max(x["D/C"] for x in groups[k]) if groups[k] and all(x["D/C"] is not None for x in groups[k]) else float("nan") for k in keys]
        if groups and any(v==v for v in ys):ax.plot(xs,ys,"o-",markersize=2.5,linewidth=1,color=ENVELOPE_BLUE)
        else:ax.text(.5,.5,"No finite reviewed D/C",ha="center",va="center",transform=ax.transAxes,fontsize=9)
        ax.set_xlim(r["config"]["start_m"],r["config"]["end_m"])
        ax.axhline(1,color=LIMIT_ORANGE,linestyle="--",linewidth=1)
        ax.set_title(face+" compression",fontsize=10);response_axes(ax,"Maximum reviewed D/C" if face=="Top" else "")
    axes[0].set_ylabel("Maximum reviewed D/C",fontsize=9)
    b=BytesIO();fig.savefig(b,format="png");b.seek(0);return b

def _add_flexure(doc,r,state):
    chapter(doc,6)
    doc.add_heading("6.1 Major-axis flexure review",2)
    if not r:
        doc.add_paragraph(state+". Complete the Section 6 basis; no legacy resistance or D/C is reported.")
        return
    c=r["config"]
    doc.add_paragraph("RESTRICTED PT-ONLY P–M3 REVIEW — not biaxial or complete code acceptance.")
    for name,k in (("Analysis run","run_reference"),("Strength and PT basis","pt_basis"),("Geometry applicability","geometry_reference"),("Effective stress reference","fpe_reference")):
        doc.add_paragraph(f"{name}: {c[k]}")
    doc.add_paragraph(f"Imported extent {r['span_m']:.3f} m; interval {c['start_m']:.3f}–{c['end_m']:.3f} m; {r['included_cuts']}/{r['total_cuts']} cuts per case. Excluded cases: {', '.join(r['excluded_cases']) or 'none'}. P tension positive; positive M3 compresses {'top' if c['m3_sign']==1 else 'bottom'}. Confirmed entire-section tendon-inclusive external + secondary demands.")
    _table(doc,["Parameter","Review basis"],[
        ("Tendons / total Aps",f"{r['tendon_count']} / {r['area_mm2']:,.1f} mm²"),
        ("fpe / fpy / fc",f"{r['fpe']:.2f} / {r['fpy']:.2f} / {r['fc']:.2f} MPa ({c['fpe_mode']})"),
        ("Effective length le",f"{r['le_mm']/1000:.4f} m (maximum actual 3D anchor-to-anchor length; Ns = 0)"),
        ("Stress-block coefficients",f"alpha1 = {r['alpha']:.4f}; beta1 = {r['beta']:.4f}"),
        ("Review reduction",f"phi = {r['phi']:.3f} (screening choice); Xu/t = {c['wall_slenderness']:.3f}; phi_w = {r['phi_w']:.3f}")
    ],[2,4.6])
    if c.get("auto_basis"):
        ab=c["auto_basis"]
        doc.add_paragraph("Input provenance: "+ab.get("run_mode","—")+"; "+ab.get("wall_trace","—"))
    doc.add_heading("6.2 Resistance method",2)
    doc.add_paragraph("AASHTO LRFD 2020 Articles 5.6.2.2 and 5.6.3.1.2. Projected tendon area and dp are derived at the actual cut; net block area Ac and centroid zc are integrated over the outer polygon less internal voids. For independent envelopes, use a lower bound on both force-lever-arm products over the complete axial range; M3 demand is bounded separately. The following governing trace uses mm and MPa.")
    doc.add_heading("6.3 Case governing results",2)
    _table(doc,["Case","x (m)","D/C","Unsolved / exceeds","Max |M2| kN·m","Review"],[
        (s["Case"],_n(s["Governing station (m)"]),_n(s["D/C"]),f"{s['No solution']} / {s['Exceeds']}",_n(s["Max |M2| (kN·m)"],1),s["Status"])
        for s in r["summaries"]],[1.0,.70,.60,1.0,1.0,2.3])
    doc.add_paragraph("M2 is reported as outstanding demand, not included in the resistance or D/C. No solution in scope is not a zero resistance assignment.")
    doc.add_heading("6.4 Span review",2)
    doc.add_picture(_flexure_figure(r),width=Inches(CONTENT_WIDTH))
    doc.paragraphs[-1].paragraph_format.keep_with_next=True
    doc.add_paragraph("Figure 6.1. Maximum reviewed uniaxial D/C by actual cut and compression direction across selected cases. Gaps include unresolved capacity or absent direction. Connecting lines are not interpolated calculations.",style="Caption")
    row=max(r["rows"],key=lambda x:float("inf") if x["D/C"] is None else x["D/C"])
    doc.add_picture(moment_figure(r,row["Case"]),width=Inches(CONTENT_WIDTH))
    doc.paragraphs[-1].paragraph_format.keep_with_next=True
    doc.add_paragraph(f"Figure 6.2. Governing review case {row['Case']}: Mu and Mr lower bound at actual cut identities. Unresolved capacity is not plotted as zero. No coincident envelope vector inferred.",style="Caption")
    doc.add_heading("6.5 Governing calculation trace",2)
    doc.add_paragraph(f"{row['Case']} — cut {row['Cut']} {row['Side']}, x={row['Station (m)']:.4f} m, {row['Compression face']} compression; {row['Source mode']}.")
    _table(doc,["Parameter","Value"],[
        ("Projected Aps / dp / d0",f"{row['Aps projected (mm²)']:,.2f} mm² / {row['dp (mm)']:.2f} / {row['d0 (mm)']:.2f} mm"),
        ("Pu range (compression positive)",f"{row['Pu min (kN)']:,.3f} to {row['Pu max (kN)']:,.3f} kN"),
        ("Mu / Mr bound",f"{_n(row['Mu (kN·m)'],2)} / {_n(row['Mr bound (kN·m)'],2)} kN·m"),
        ("D/C / strict 1.33 Mu screen",f"{_n(row['D/C'])} / {row['1.33 Mu screen']}"),
        ("Excel rows Pu min / max / Mu",f"{row['P min Excel row']} / {row['P max Excel row']} / {row['M3 Excel row']}")
    ],[2.3,4.3])
    doc.add_picture(section_figure(r,row),width=Inches(CONTENT_WIDTH))
    doc.paragraphs[-1].paragraph_format.keep_with_next=True
    doc.add_paragraph(f"Figure 6.3. Current net section, {row['Case']} — cut {row['Cut']} {row['Side']}, x={row['Station (m)']:.4f} m; endpoint block depth(s), neutral axis and equivalent projected tendon depth. The dp line is a representative depth, not actual tendon locations.",style="Caption")
    if row["low"] and row["high"]:
        _table(doc,["Equilibrium parameter","Pu minimum","Pu maximum"],[(name,_n(row["low"][k]),_n(row["high"][k])) for name,k in (
            ("Neutral axis c (mm)","c"),("Block a (mm)","a"),("fps (MPa)","fps"),("Ac (mm²)","Ac"),("zc (mm)","zc"),("C (kN)","C"),("T (kN)","T"),("Equilibrium residual (kN)","residual"),("Endpoint Mr (kN·m)","Mr"))],[2.4,2.1,2.1])
        low,high=row["low"],row["high"]
        dp,d0,ap=row["dp (mm)"],row["d0 (mm)"],row["Aps projected (mm²)"]
        phi=r["phi"]*r["phi_w"]
        # Detail the minimum-Pu endpoint; both endpoint values are listed above.
        doc.add_heading("Minimum-Pu endpoint substitution",3)
        _sheet(doc,[
            ("Block depth a","β1 c",f"{r['beta']:.5f} × {low['c']:.4f}",_n(low["a"],3),"mm"),
            ("Tendon stress fps","min(fpy, fpe + 6205.28 (dp − c)/le)",f"min({r['fpy']:.3f}, {r['fpe']:.3f} + 6205.28 × ({dp:.3f} − {low['c']:.3f}) / {r['le_mm']:.3f})",_n(low["fps"],3),"MPa"),
            ("Concrete force C","α1 fc Ac / 1000",f"{r['alpha']:.5f} × {r['fc']:.3f} × {low['Ac']:.3f} / 1000",_n(low["C"],3),"kN"),
            ("Tendon force T","Aps,proj fps / 1000",f"{ap:.3f} × {low['fps']:.3f} / 1000",_n(low["T"],3),"kN"),
            ("Equilibrium residual","C − T − Pu/(φ φw)",f"{low['C']:.4f} − {low['T']:.4f} − ({row['Pu min (kN)']:.4f}) / {phi:.6f}",_n(low["residual"],6),"kN")
        ])
        # Independent rectangle lower bound: never pair endpoint extrema as one state.
        tv=[a["T"]*(dp-d0) for a in (low,high)]
        cv=[a["C"]*(d0-z["zc"]) for a in (low,high) for z in (low,high)]
        doc.add_heading("Conservative resistance and utilization",3)
        _sheet(doc,[
            ("Tendon lever bound","BT = min[T(dp − d0)]",f"min({tv[0]:.3f}, {tv[1]:.3f})",_n(min(tv),1),"kN·mm"),
            ("Concrete lever bound","BC = min[C(d0 − zc)]","min("+", ".join(f"{v:.1f}" for v in cv)+")",_n(min(cv),1),"kN·mm"),
            ("Resistance Mr bound","φ φw (BT + BC)/1000",f"{phi:.6f} × ({min(tv):.3f} + {min(cv):.3f}) / 1000",_n(row["Mr bound (kN·m)"],3),"kN·m"),
            ("Utilization D/C","Mu / Mr bound",f"{row['Mu (kN·m)']:.3f} / {row['Mr bound (kN·m)']:.3f}" if row["D/C"] is not None else "No positive resistance",_n(row["D/C"],4),"—")
        ])
    else:doc.add_paragraph("At least one axial endpoint has no valid equilibrium in 0 < c < dp. No capacity is reported.")
    doc.add_heading("6.6 Independent numerical verification",2)
    audit=r["numerical_audit"]
    doc.add_paragraph("Independent horizontal polygon clipping and signed shoelace area/first moments were checked at every distinct solved axial endpoint, against the production width integration, equilibrium, and interval bound. The counts refer to distinct cached evaluations, not all load-case rows. This is numerical verification of the same restricted model, not code/design acceptance.")
    _table(doc,["Audit item","Value"],[
        ("Endpoints checked / solved / unresolved",f"{audit['endpoint_checks']} / {audit['solved_endpoints']} / {audit['unresolved_endpoints']}"),
        ("Interval bounds checked",str(audit["bound_checks"])),
        ("Maximum area difference (mm²)",f"{audit['max_area_mm2']:.3e}"),
        ("Maximum centroid difference (mm)",f"{audit['max_centroid_mm']:.3e}"),
        ("Maximum equilibrium residual (kN)",f"{audit['max_residual_kn']:.3e}"),
        ("Maximum endpoint moment difference (kN·m)",f"{audit['max_moment_knm']:.3e}")],[4.4,2.2])
    for note in r["limitations"]:doc.add_paragraph(note)
    doc.add_paragraph("Source fingerprint: "+r["source_fingerprint"])

def _add_dxf_geometry(doc,project):
    if not project.get("dxf_geometry_reviews"):return
    doc.add_heading("7.6 Drawing geometry review",2)
    doc.add_paragraph("Drawing source recognition only. See the separate member and joint reviews for any current calculations; drawing recognition itself does not establish resistance or effective reinforcement.")
    for kind,title in (("reinforcement","Reinforcement drawing"),("shear_keys","Segmental joint geometry")):
        rec,status=current_record(project,kind)
        doc.add_heading(title,3)
        doc.add_paragraph(status)
        if not rec:continue
        r=rec["review"]
        if rec["role"]=="reference":
            doc.add_paragraph("Reference/example drawing only; geometry and material are excluded from project design.")
            continue
        doc.add_paragraph("Drawing reference: "+rec["reference"])
        doc.add_paragraph(f"Drawing fc: {r['drawing_fc_mpa']} MPa; project fc: {project['materials']['fc_mpa']} MPa. Selected view {r['title']}; bounding width {r['width_mm']:.1f} mm and height {r['depth_mm']:.1f} mm.")
        _table(doc,["Drawing","SHA-256 prefix","mm / drawing unit"],[(x["filename"],x["sha256"][:12],x["mm_per_unit"]) for x in r["sources"]],[3.8,1.5,1.3])
        if kind=="reinforcement":
            doc.add_paragraph(f"{r['raw_symbols']} graphical inserts, {len(r['points'])} distinct positions. Diameters, spacing, effective legs and continuity have not been adopted.")
            continue
        if not rec["adopted_geometry"]:
            doc.add_paragraph("Unadopted geometry; no project key schedule is reported.");continue
        _table(doc,["Type","Left","Right","Base W × H (mm)","Tip W × H (mm)","Depth (mm)"],[
            (v["type"],v["left"],v["right"],f"{v['base_width_mm']:.2f} × {v['base_height_mm']:.2f}",f"{v['tip_width_mm']:.2f} × {v['tip_height_mm']:.2f}",f"{v['depth_mm']:.2f}") for v in r["summary"]],[.55,.55,.55,1.9,1.9,1.15])
        web=next(v for v in r["summary"] if v["type"]=="C")
        doc.add_paragraph(f"{len(r['keys'])} recognized keys per joint face; {web['total']} web keys with {web['base_area_mm2']/1e6:.4f} m² geometric base footprint. This is not the effective shear area or nominal resistance. No slab-key global vertical shear credit.")
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.patches import Polygon
        fig=Figure(figsize=(6.5,2.5),layout="constrained",dpi=180);FigureCanvasAgg(fig);ax=fig.subplots()
        for key in ("outer","void"):
            p=r[key]
            if p:
                p=p+[p[0]];ax.plot([v[0] for v in p],[v[1] for v in p],color="#344d62",lw=1)
        colors={"A":"#c78b32","B":"#3479b9","C":"#17876c","D":"#8057ba"}
        for v in r["keys"]:ax.add_patch(Polygon(v["tip_polygon"],facecolor=colors[v["type"]],edgecolor=colors[v["type"]]))
        ax.autoscale_view();ax.set_aspect("equal");ax.set_xlabel("Transverse coordinate (mm)");ax.set_ylabel("Elevation (mm)");ax.tick_params(labelsize=8)
        out=BytesIO();fig.savefig(out,format="png");out.seek(0);doc.add_picture(out,width=Inches(CONTENT_WIDTH));fig.clear()
        doc.add_paragraph("A: orange, B: blue, C: green, D: violet. Recognized key tip geometry and extracted outline; verify against original CAD. AASHTO LRFD 2020 Art. 5.12.5.4.2 joint detailing; not a joint strength check.")
        if any(x["unit_conflict"] for x in r["sources"]):doc.add_paragraph("DXF metadata differs from the reviewed drawing-coordinate unit. The scale and view were explicitly confirmed at save.")
        doc.add_paragraph("Review fingerprint: "+rec["fingerprint"][:24])

def _member_figure(r, requirements=False):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from collections import defaultdict
    fig=Figure(figsize=(7,2.55),layout="constrained",dpi=220);FigureCanvasAgg(fig);ax=fig.subplots()
    by=defaultdict(list)
    for row in r["rows"]:by[(row["x_m"],row["cut"],row["side"])].append(row)
    cuts=sorted(by,key=lambda k:(k[0],0 if k[2]=="Before" else 1,k[1]));x=[k[0] for k in cuts]
    fields=(("av_web_mm2_mm","Shear each web"),("at_mm2_mm","Torsion each wall"),("web_combined_mm2_mm","Combined each web")) if requirements else (("v_cap_dc","Concrete shear cap"),("dimension_dc","Combined dimensions"))
    for j,(field,label) in enumerate(fields):
        ax.plot(x,[max(v[field] for v in by[k]) for k in cuts],marker="o",markersize=2,lw=.9,label=label,color=[ENVELOPE_BLUE,"#168c8f","#7d55ad"][j])
    response_axes(ax,"Required steel (mm²/mm)" if requirements else "Demand / limit")
    if not requirements:ax.axhline(1,color=LIMIT_ORANGE,lw=1,ls="--",label="Screen limit")
    ax.axhline(0,color="#303030",lw=.7)
    ax.legend(fontsize=7,ncol=2,frameon=False)
    ax.set_title("B-region "+("transverse reinforcement demand" if requirements else "section dimension and shear cap"),fontsize=10)
    out=BytesIO();fig.savefig(out,format="png");out.seek(0);fig.clear();return out

def _add_member_review(doc,project,review=None):
    record,status=review if review is not None else current_member(project)
    doc.add_heading("7.1 Member shear–torsion review basis",2)
    if not record:
        doc.add_paragraph(status+". No reviewed member capacity or reinforcement demand shown.")
        return
    r=record["result"];c=record["config"];q=r["requirements"]
    doc.add_paragraph(r["status"]+" — B-region review only; not a dry-joint or complete design acceptance.")
    doc.add_paragraph(f"Source: {r['source']['filename']} / SHA {r['source']['sha256'][:12]}; {r['included_cuts']} actual cuts, {r['source']['cases']} cases, interval {c['start_m']:.3f}–{c['end_m']:.3f} m. Analysis reference: {c['run_reference']}.")
    for label,key in (("Geometry","geometry_reference"),("Resistance","resistance_reference"),("fpc","fpc_reference")):
        doc.add_paragraph(label+" evidence: "+c[key])
    _table(doc,["Parameter","Adopted review value"],[
        ("fc / fy / φ",f"{r['fc_mpa']:.3f} / {r['fy_mpa']:.3f} MPa / {r['phi']:.3f}"),
        ("bv / be / d=0.8h / dv",f"{c['bv_total_mm']:.2f} / {c['be_min_mm']:.2f} / {r['d_mm']:.2f} / {c['dv_min_mm']:.2f} mm"),
        ("Ao / ph",f"{c['ao_min_m2']:.5f} m² / {c['ph_max_m']:.5f} m"),
        ("fpc / K",f"{c['fpc_min_mpa']:.3f} MPa / {r['k']:.4f}"),
        ("Vc / nominal Vn cap",f"{r['vc_kn']:,.2f} / {r['vn_cap_kn']:,.2f} kN"),
        ("Combined dimensional stress limit",f"{r['dimension_limit_mpa']:.3f} MPa")
    ],[2.5,4.1])
    doc.add_heading("7.2 Section dimension and shear resistance limits",2)
    doc.add_paragraph("AASHTO LRFD 2020 Art. 5.12.5.3.8c, SI. Areas in mm², dimensions in mm, forces in kN and moments in kN·m.")
    fc,fpc,bv,d,ao,be,fy,phi=r["fc_mpa"],c["fpc_min_mpa"],c["bv_total_mm"],r["d_mm"],c["ao_min_m2"]*1e6,c["be_min_mm"],r["fy_mpa"],r["phi"]
    gs=r["governing"]["Concrete shear cap"];gd=r["governing"]["Section dimensions"]
    _sheet(doc,[
        ("Prestress factor K",f"min(2, 1 + fpc/({CVC:.6f} √fc))",f"min(2, 1 + {fpc:.3f}/({CVC:.6f} √{fc:.3f}))",_n(r["k"],4),"—"),
        ("Concrete shear Vc",f"{CVC:.6f} K √fc bv d / 1000",f"{CVC:.6f} × {r['k']:.5f} × √{fc:.3f} × {bv:.2f} × {d:.2f} / 1000",_n(r["vc_kn"],2),"kN"),
        ("Nominal cap Vn,max",f"{CAP:.6f} √fc bv d / 1000",f"{CAP:.6f} × √{fc:.3f} × {bv:.2f} × {d:.2f} / 1000",_n(r["vn_cap_kn"],2),"kN"),
        ("Dimension limit",f"{DIM:.6f} √fc",f"{DIM:.6f} × √{fc:.3f}",_n(r["dimension_limit_mpa"],3),"MPa"),
        ("Shear cap D/C","|Vu|/(φ Vn,max)",f"{gs['vu_kn']:.3f} / ({phi:.4f} × {r['vn_cap_kn']:.3f})",_n(gs["v_cap_dc"],4),"—"),
        ("Combined stress","|Vu| × 1000/(bv d)\n+ |Tu| × 10⁶/(2 Ao be)",f"{gd['vu_kn']:.3f} × 1000/({bv:.2f} × {d:.2f})\n+ {gd['tu_knm']:.3f} × 10⁶/(2 × {ao:.2f} × {be:.2f})",_n(gd["dimension_mpa"],3),"MPa"),
        ("Dimension D/C","Combined stress / limit",f"{gd['dimension_mpa']:.4f} / {r['dimension_limit_mpa']:.4f}",_n(gd["dimension_dc"],4),"—")
    ])
    doc.add_paragraph(f"Shear cap governing: {gs['case']}, x={gs['x_m']:.3f} m; dimensional governing: {gd['case']}, x={gd['x_m']:.3f} m. See source rows in 7.4.",style="Caption")
    doc.add_picture(_member_figure(r),width=Inches(CONTENT_WIDTH))
    doc.paragraphs[-1].paragraph_format.keep_with_next=True
    doc.add_paragraph("Figure 7-M1. Governing case at each actual cut. No interpolation or coincident extrema assumed.",style="Caption")
    doc.add_heading("7.3 Shear and torsion reinforcement demand",2)
    doc.add_paragraph("Symmetric vertical shear only; torsion steel is added to web shear steel and required in each exterior wall. Minimum shear steel and strict spacing screen follow 5.7.2.5/6; no torsion threshold waiver or Al reduction.")
    _table(doc,["Reviewed requirement","Governing value"],[
        ("Concrete shear cap / dimension D/C",f"{q['v_cap_dc']:.3f} / {q['dimension_dc']:.3f}"),
        ("Av/s per web / At/s per wall",f"{q['av_web_mm2_mm']:.4f} / {q['at_mm2_mm']:.4f} mm²/mm"),
        ("Combined web requirement",f"{q['web_combined_mm2_mm']:.4f} mm²/mm"),
        ("Additional perimeter Al",f"{q['al_mm2']:,.1f} mm²"),
        ("Strict spacing screen",f"{r['spacing_screen_mm']:.1f} mm"),
        ("Max lateral shear — NOT CHECKED",f"{q['v3_kn']:,.2f} kN")
    ],[3.3,3.3])
    doc.add_picture(_member_figure(r,True),width=Inches(CONTENT_WIDTH))
    doc.paragraphs[-1].paragraph_format.keep_with_next=True
    doc.add_paragraph("Figure 7-M2. Per-cut maximum steel requirements across imported cases.",style="Caption")
    doc.add_heading("7.4 Governing source and reinforcement comparison",2)
    _table(doc,["Check","Case / x (m) / cut","|V2| (kN) / |T| (kN·m)","Excel rows V2 / T"],[
        (k,f"{v['case']} / {v['x_m']:.3f} / {v['cut']} {v['side']}",f"{v['vu_kn']:.2f} / {v['tu_knm']:.2f}",f"{v['v_row']} {v['v_step']} / {v['t_row']} {v['t_step']}") for k,v in r["governing"].items()
    ],[1.75,1.8,1.6,1.45])
    g=r["governing"]["Combined each web"]
    doc.add_paragraph(f"Worked example — governing combined web demand at x = {g['x_m']:.3f} m, {g['case']}.")
    ph=c["ph_max_m"]*1000
    ga=r["governing"]["Additional perimeter Al"]
    _sheet(doc,[
        ("Minimum Av/s per web",f"max({MIN_AV:.6f} √fc bv/(2 fy), 0.4 × 25.4/12 × max(1, 60 ksi/fy))",f"max({MIN_AV:.6f} × √{fc:.3f} × {bv:.2f}/(2 × {fy:.3f}), 0.4 × 25.4/12 × max(1, {60*KSI:.4f}/{fy:.3f}))",_n(r["av_min_web_mm2_mm"],4),"mm²/mm"),
        ("Shear Av/s","max(min Av/s, max(0, |Vu|/φ − Vc) × 1000/(2 fy d))",f"max({r['av_min_web_mm2_mm']:.5f}, max(0, {g['vu_kn']:.3f}/{phi:.4f} − {r['vc_kn']:.3f}) × 1000/(2 × {fy:.3f} × {d:.2f}))",_n(g["av_web_mm2_mm"],4),"mm²/mm"),
        ("Torsion At/s","|Tu| × 10⁶/(2 φ Ao fy)",f"{g['tu_knm']:.3f} × 10⁶/(2 × {phi:.4f} × {ao:.2f} × {fy:.3f})",_n(g["at_mm2_mm"],4),"mm²/mm"),
        ("Combined each web","Av/s + At/s",f"{g['av_web_mm2_mm']:.5f} + {g['at_mm2_mm']:.5f}",_n(g["web_combined_mm2_mm"],4),"mm²/mm"),
        ("Additional Al (own governing case)","|Tu| × 10⁶ ph/(2 φ Ao fy)",f"{ga['tu_knm']:.3f} × 10⁶ × {ph:.2f}/(2 × {phi:.4f} × {ao:.2f} × {fy:.3f})",_n(ga["al_mm2"],2),"mm²"),
        ("Strict spacing","min(0.4 dv, 304.8, 0.5 bshort)",f"min(0.4 × {c['dv_min_mm']:.2f}, 304.8, 0.5 × {c['shortest_dimension_mm']:.2f})",_n(r["spacing_screen_mm"],2),"mm")
    ])
    doc.add_paragraph(f"Al governing: {ga['case']}, x={ga['x_m']:.3f} m (may differ from combined web governing case).",style="Caption")
    if r["provided"]:
        a=r["provided"];doc.add_paragraph("Actual reviewed available reinforcement: "+c["reinforcement_reference"])
        _sheet(doc,[(label,"Required / available",f"{num:.4f} / {den:.4f}",_n(a[key],4),"—")
                    for label,num,den,key in (
                    ("Combined web",q["web_combined_mm2_mm"],a["web_available_mm2_mm"],"web_dc"),
                    ("Flange torsion",q["at_mm2_mm"],a["flange_available_mm2_mm"],"flange_dc"),
                    ("Additional Al",q["al_mm2"],a["al_available_mm2"],"al_dc"))]+[
                    ("Spacing","Provided / limit",f"{a['provided_spacing_mm']:.3f} / {r['spacing_screen_mm']:.3f}",_n(a["spacing_dc"],4),"—")])
    else:doc.add_paragraph("Actual reinforcement not reviewed. Required steel only; no assumed provision from historical drawings.")
    doc.add_heading("Independent member numerical audit",3)
    a=r["numeric_audit"]
    _table(doc,["Audit item","Value"],[
        ("Case/cut groups",str(a["case_cut_checks"])),("Independent load corners",str(a["corner_checks"])),
        ("Maximum D/C difference",f"{a['max_dc_difference']:.3e}"),
        ("Maximum steel-rate difference (mm²/mm)",f"{a['max_steel_rate_difference']:.3e}"),
        ("Maximum Al difference (mm²)",f"{a['max_al_difference_mm2']:.3e}")],[4.1,2.5])
    doc.add_paragraph("Recomputed in US customary units at every independent load-domain corner, converted to SI and checked against the same restricted member model. Numerical agreement does not establish code applicability, actual loads, or reinforcement adequacy.")
    for note in r["limits"]:doc.add_paragraph(note)

def _joint_contact_figure(cr):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    fig=Figure(figsize=(7,2.65),layout="constrained",dpi=220);FigureCanvasAgg(fig)
    ax=fig.subplots();rows=cr["per_cut"]
    x=[a["x_m"] for a in rows];lo=[a["min_mpa"] for a in rows];hi=[a["max_mpa"] for a in rows]
    response_axes(ax,"Compression (MPa)")
    ax.fill_between(x,lo,hi,color=ENVELOPE_FILL,alpha=.85)
    ax.plot(x,lo,"o-",color=ENVELOPE_BLUE,markersize=2,lw=.9,label="Minimum bound")
    ax.plot(x,hi,"s-",color=ENVELOPE_BLUE,markersize=2,lw=.9,label="Maximum bound")
    ax.axhline(0,color="#303030",lw=1)
    ax.axhline(cr["required_min_mpa"],color=LIMIT_ORANGE,ls="--",lw=1,label="Required min")
    ax.axhline(cr["allowed_max_mpa"],color=LIMIT_ORANGE,ls=":",lw=1,label="Approved max")
    ax.legend(fontsize=7,loc="best",ncol=2,frameon=False)
    ax.set_title({"uls":"ULS","transfer":"Transfer","service":"Final service"}[cr["stage"]]+" — typical-joint gross-section stress screen",fontsize=10)
    out=BytesIO();fig.savefig(out,format="png");out.seek(0);fig.clear();return out

def _add_joint_contact(doc,r,c):
    doc.add_heading("7.7.2 Joint contact and compression bounds",3)
    doc.add_paragraph("For the elastic screen, tension-positive σ = (P/A + cx + dy)/1000 MPa with centroidal biaxial inertia matrix; x and y in m, P in kN, moments in kN·m. Compression = −σ. Bounds use actual cut vectors or independent component extrema, not simultaneous envelope states. No separate Pe is added.")
    if r.get("contact_mode")=="external_verified":
        doc.add_paragraph(f"Externally verified contact analysis reference: {c['external_contact_reference']}. The app has not reproduced this contact analysis.")
    elif not r.get("contact"):
        doc.add_paragraph("ULS contact not evaluated in this report.")
    for key,label in (("contact","ULS"),("transfer_contact","Transfer"),("service_contact","Final service")):
        cr=r.get(key)
        if not cr:
            if key!="contact":doc.add_paragraph(f"{label} joint contact screen not evaluated; no stage joint conclusion.")
            continue
        doc.add_paragraph(f"{label}: {cr['filename']} / SHA {cr['sha256'][:12]}; {cr['start_m']:.3f}–{cr['end_m']:.3f} m; {cr['included_cuts']}/{cr['total_cuts']} cuts, {cr['cases']} cases. Compression positive. Reviewed reserve {cr['reserve_mpa']:.3f} MPa deducted from minimum and added to maximum.")
        b=cr["section"]
        doc.add_paragraph(f"A = {b['A_m2']:.4f} m²; I33 = {b['I33_m4']:.4f} m⁴; I22 = {b['I22_m4']:.4f} m⁴; Ixy = {b['Ixy_m4']:.5g} m⁴; signs s2 = {c['contact_m2_sign']:+d}, s3 = {c['contact_m3_sign']:+d}. Evidence: {c['contact_geometry_reference']}.")
        if key!="contact":doc.add_paragraph(f"{label} source/limits: "+c[cr["stage"]+"_reference"])
        _table(doc,["Compression check","Bound (MPa)","Entered limit (MPa)"],[
            ("Minimum",_n(cr["min_mpa"]),_n(cr["required_min_mpa"])),
            ("Maximum",_n(cr["max_mpa"]),_n(cr["allowed_max_mpa"]))],[2.6,2,2])
        doc.add_paragraph("WITHIN ENTERED LIMITS — REVIEW ONLY" if cr["screen_ok"] else "OUTSIDE ENTERED LIMITS — CAPACITY COMPARISON WITHHELD if requested")
        qa=cr["numeric_audit"]
        doc.add_paragraph(f"Independent closed-form stress gradient and load-corner check: {qa['case_cut_checks']:,} case/cut groups, {qa['vertex_corner_checks']:,} vertex/corner evaluations; maximum difference {qa['max_difference_mpa']:.3e} MPa. Not a nonlinear contact solution.")
        doc.add_picture(_joint_contact_figure(cr),width=Inches(CONTENT_WIDTH))
        doc.paragraphs[-1].paragraph_format.keep_with_next=True
        doc.add_paragraph(f"Figure 7-{cr['stage'].upper()}. Signed compression range from actual reviewed cuts. Connecting lines guide the eye only.",style="Caption")
        for tag,trace_key in (("min","min_trace"),("max","max_trace")):
            g=cr[tag+"_governing"];t=g[trace_key];v=t["components"];co=t["coefficients_mpa"];sig=sum(v[k]*co[k] for k in v)
            doc.add_paragraph(f"{label} {tag} compression: {g['case']}, x={g['x_m']:.4f} m, cut {g['cut']} {g['side']}; vertex ({t['x_mm']:.1f}, {t['y_mm']:.1f}) mm; {g['mode']}.")
            _stress_sheet(doc,t,cr["reserve_mpa"],tag)
        _table(doc,["Case","Min compression (MPa)","Max compression (MPa)"],[(row["case"],_n(row["min_mpa"]),_n(row["max_mpa"])) for row in cr["case_summary"]],[3.1,1.75,1.75])
    doc.add_paragraph("The elastic full-section screen is not a nonlinear contact/opening or local key-bearing analysis. Excluded cuts and special joints require separate evaluation.")

def _add_joint_envelope(doc,project,review=None):
    record,status=review if review is not None else current_joint(project)
    doc.add_heading("7.7 Typical joint — shear key verification (review)",2)
    doc.add_paragraph(status)
    if not record:
        doc.add_paragraph("Saved review excluded: recalculate against current project sources.")
        return
    r=record["result"];c=record["config"];x=r["extrema"]
    doc.add_paragraph(f"Joint type: {c['joint_type']}. Analysis run: {c['run_reference']}. Drawing: {r['geometry']['drawing_reference']}.")
    doc.add_paragraph(f"Concrete-only force source (engineer confirmed): {x['filename']} / {x['sha256'][:12]}; {x['cases']} cases, {x['cuts']} cuts, {x['rows']} rows; imported extent {x['extent_m'][0]:.3f}–{x['extent_m'][1]:.3f} m.")
    doc.add_heading("7.7.1 Conservative demand envelope",3)
    _table(doc,["Component","Abs. max / units","Governing source / step","x (m) / cut / Excel row"],[
        (k,f"{v['absolute']:.2f} "+("kN·m" if k=="T" else "kN"),f"{v['case']} / {v['step']}",f"{v['x_m']:.3f} / {v['cut']} / {v['row']} ({v['side']})") for k,v in x["components"].items()],[.85,1.4,2.05,2.3])
    doc.add_paragraph(f"Reviewed bound: Ao,min = {c['ao_min_m2']:.4f} m²; Lweb,max = {c['web_length_max_m']:.4f} m; inclination ≤ {c['theta_max_deg']:.3f}°; g2 = {c['g2']:.3f}; g3 = {c['g3']:.3f}.")
    doc.add_paragraph(c["bound_reference"])
    v=x["components"]
    _sheet(doc,[
        ("Vertical shear F2","g2 |V2|max / cos θ",f"{c['g2']:.4f} × {v['V2']['absolute']:.3f} / cos({c['theta_max_deg']:.3f}°)",_n(r["f2_kn"],2),"kN"),
        ("Torsion FT","|T|max Lweb / (2 Ao)",f"{v['T']['absolute']:.3f} × {c['web_length_max_m']:.4f} / (2 × {c['ao_min_m2']:.4f})",_n(r["ft_kn"],2),"kN"),
        ("Lateral shear F3","g3 |V3|max",f"{c['g3']:.4f} × {v['V3']['absolute']:.3f}",_n(r["f3_kn"],2),"kN"),
        ("Demand per web","F2 + FT + F3",f"{r['f2_kn']:.3f} + {r['ft_kn']:.3f} + {r['f3_kn']:.3f}",_n(r["demand_kn"],2),"kN")
    ])
    doc.add_paragraph(f"Recognized web keys L/R = {r['geometry']['left_keys']}/{r['geometry']['right_keys']}; geometric base footprint = {r['geometry']['web_base_area_m2']:.4f} m² (both webs).")
    a=r["numeric_audit"];g=a["local_governing"]
    recon=r["geometry_reconciliation"]
    if recon["review_required"]:
        doc.add_paragraph(f"CAD bounding width / depth: {recon['cad_width_mm']:.1f} / {recon['cad_depth_mm']:.1f} mm; adopted section: {recon['section_width_mm']:.1f} / {recon['section_depth_mm']:.1f} mm. Dimension/datum difference requires review; no automatic geometry correction.")
        doc.add_paragraph("Reconciliation evidence: "+(c.get("geometry_reconciliation_reference") or "Not supplied — demand only."))
    doc.add_heading("Global envelope arithmetic verification",3)
    doc.add_paragraph(f"Enumerated {a['corner_checks']:,} component corners in {a['case_cut_checks']:,} case/cut groups. The adopted global bound is not reduced to the largest local diagnostic.")
    _sheet(doc,[
        ("Largest local bound","max across cuts/cases",f"{g['case']} / {g['x_m']:.4f} m / cut {g['cut']} {g['side']}",_n(g["bound_kn"],2),"kN"),
        ("Global margin","Global − local",f"{r['demand_kn']:.3f} − {g['bound_kn']:.3f}",_n(a["global_margin_kn"],2),"kN")])
    doc.add_picture(joint_bound_figure(r),width=Inches(CONTENT_WIDTH))
    doc.paragraphs[-1].paragraph_format.keep_with_next=True
    doc.add_paragraph("Figure 7-J. Per-cut diagnostic maxima versus full-span global bound. Any plotted resistance is a separate reviewed benchmark, not member resistance. Independent extrema need not coincide.",style="Caption")
    _add_joint_contact(doc,r,c)
    doc.add_heading("7.7.3 Shear key resistance comparison",3)
    t=r["resistance"]
    if t:
        doc.add_paragraph(f"Minimum reviewed contact compression = {t['min_compression_mpa']:.3f} MPa; evidence: {c['capacity_reference']}")
        if t["legacy"]:
            a=t["legacy"]
            doc.add_paragraph("Legacy dry-joint Guide (1999), Art. 12.2.21, separate project-specific benchmark (not LRFD 2020). Vn = 1000 Ak √fc (0.9961 + 0.2048 σn) kN: Ak in m², fc and σn in MPa. Smooth-contact friction omitted.")
            doc.add_paragraph("Effective failure area basis: "+c["effective_area_reference"])
            doc.add_paragraph(f"Geometric upper area L/R: {a['left_geometric_area_m2']:.6f}/{a['right_geometric_area_m2']:.6f} m²; adopted effective areas below are separately reviewed.")
            fc=r["geometry"]["drawing_fc_mpa"]
            _sheet(doc,[("Key shear stress","√fc (0.9961 + 0.2048 σn)",f"√{fc:.3f} × (0.9961 + 0.2048 × {t['min_compression_mpa']:.3f})",_n(a["key_stress_mpa"],4),"MPa")]+[
                item for side in ("left","right") for item in (
                    (side.title()+" nominal Vn","1000 Ak × key stress",f"1000 × {a[side+'_area_m2']:.6f} × {a['key_stress_mpa']:.5f}",_n(a[side+"_nominal_kn"],2),"kN"),
                    (side.title()+" resistance","φ ηgroup Vn",f"{a['phi_key']:.4f} × {a['eta_group']:.4f} × {a[side+'_nominal_kn']:.3f}",_n(t[side+"_kn"],2),"kN")
                )])
        _sheet(doc,[(side.title()+" D/C","Demand / resistance",f"{r['demand_kn']:.3f} / {t[side+'_kn']:.3f}",_n(t[side+"_dc"],4),"—") for side in ("left","right")])
    else:doc.add_paragraph("Resistance not established. No D/C or acceptance stated.")
    doc.add_paragraph(f"Numerical resistance bookkeeping: {r['numeric_audit']['resistance_web_checks']} web comparisons checked." if not t or not t["legacy"] else "Numerical resistance bookkeeping: 2 web comparisons checked. No independent verification of the effective failure plane or group factor.")
    for note in r["limitations"]:
        if note.startswith("Dry joint: non-LRFD-2020 detail.") and t and t["legacy"]:
            note="Legacy benchmark only: multiple-key group effects and resistance factors require independent justification; capacity may be overestimated. No LRFD 2020 joint acceptance."
        doc.add_paragraph(note)
    doc.add_paragraph("Review fingerprint: "+record["fingerprint"][:24])

def _deflection_figure(z,review):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    fig=Figure(figsize=(7,2.65),layout="constrained",dpi=220);FigureCanvasAgg(fig)
    ax=fig.subplots()
    x=[a["x_m"] for a in z["rows"]]
    lo=[a["review_lo_mm"] for a in z["rows"]];hi=[a["review_hi_mm"] for a in z["rows"]]
    ax.plot(x,lo,marker="o",markersize=2.4,lw=.9,color=ENVELOPE_BLUE,label="Lower bound" if lo!=hi else "Displacement")
    if lo!=hi:
        ax.fill_between(x,lo,hi,color=ENVELOPE_FILL,alpha=.7)
        ax.plot(x,hi,marker="o",markersize=2.4,lw=.9,color=ENVELOPE_BLUE,label="Upper bound")
    ax.axhline(0,color="#303030",lw=.7)
    if z["role"]=="live":
        ax.axhline(-review["limit_mm"],color=LIMIT_ORANGE,lw=1,ls="--",label="Entered limit")
        if review["config"]["direction"]=="absolute":ax.axhline(review["limit_mm"],color=LIMIT_ORANGE,lw=1,ls="--")
    else:
        for a in review.get("stage_comparisons",[]):
            if (a["role"],a["case"])==(z["role"],z["case"]) and a["limit_mm"] is not None:
                ax.axhline(a["limit_mm"]*(1 if a["direction"]=="up" else -1),color=LIMIT_ORANGE,lw=1,ls="--",label=a["direction"].title()+"ward limit")
    response_axes(ax,"Vertical displacement (mm; up +)")
    ax.legend(fontsize=7,frameon=True,facecolor="white",framealpha=.95,ncol=3,loc="best")
    ax.set_title(DEFLECTION_ROLES[z["role"]]+" — "+z["case"],fontsize=9)
    out=BytesIO();fig.savefig(out,format="png");out.seek(0);fig.clear();return out

def _add_deflection(doc,project,review=None):
    chapter(doc,9)
    r,status=review if review is not None else current_deflection(project)
    if not r:
        doc.add_paragraph(status+". No displacement values or acceptance are inferred from the example.")
        return
    c=r["config"]
    doc.add_heading("9.1 Deflection Limit",2)
    doc.add_paragraph("SAMPLED VERTICAL DISPLACEMENT REVIEW — not a staged-construction analysis or full railway serviceability acceptance.")
    _table(doc,["Item","Reviewed basis"],[
        ("Actual support stations",f"{c['start_m']:.4f} to {c['end_m']:.4f} m"),
        ("Effective design span",f"{c['design_span_m']:.4f} m (separately reviewed)"),
        ("Review direction",c["direction"]),
        ("Datum",{"chord":"Relative to actual support chord","already_relative":"Source already support-relative","absolute":"Absolute displacement"}[c["basis"]]),
        ("Maximum approved sample gap",f"{c['max_gap_m']:.3f} m"),
        ("Run / response line",c["run"]+" / "+c["line"])
    ],[2.05,4.55])
    _sheet(doc,[("LL deflection limit","L / N (in mm)",f"{c['design_span_m']:.4f} × 1000 / {c['limit_value']:.4f}",_n(r["limit_mm"],3),"mm")] if c["limit_mode"]=="ratio" else [("LL deflection limit","Approved explicit limit",f"{c['limit_value']:.4f}",_n(r["limit_mm"],3),"mm")])
    for label,key in [("Geometry","geometry_reference"),("Limit","limit_reference"),("Load basis","load_reference"),("Coverage","coverage_reference")]:
        doc.add_paragraph(label+" reference: "+c[key])
    if c["basis"]=="chord":
        doc.add_paragraph("Let t=(x−xL)/(xR−xL). For single-state data, d=u−[(1−t)uL+t uR]. For independent envelopes, dmin=umin−[(1−t)uL,max+t uR,max] and dmax=umax−[(1−t)uL,min+t uR,min]. Endpoints are exactly zero by definition. Bounds are not simultaneous shapes.")
    else:doc.add_paragraph("Signed adopted vertical displacement is used directly, positive upward. No extra support correction applied.")
    n=0
    for heading,roles in [("9.2 Deflection at Transfer Stage",{"transfer"}),("9.3 Final Stage Deflection (SLS Envelope)",{"permanent","service","live"})]:
        doc.add_heading(heading,2)
        if "permanent" in roles and not r["permanent_available"]:
            # Keep the final-stage heading and missing-camber note beside the
            # first service/live plot, rather than at the foot of the prior page.
            note=doc.add_paragraph("Final sustained (net camber) case not imported. Total SLS result is not substituted for net camber.")
            note.paragraph_format.keep_with_next=True
        for role in ("transfer","permanent","service","live"):
            if role not in roles:continue
            zs=[z for z in r["results"] if z["role"]==role]
            if not zs:continue
            doc.add_heading(DEFLECTION_ROLES[role],3)
            for z in zs:
                n+=1
                doc.add_picture(_deflection_figure(z,r),width=Inches(CONTENT_WIDTH))
                doc.paragraphs[-1].paragraph_format.keep_with_next=True
                doc.add_paragraph(f"Figure 9.{n}. {z['case']}: {len(z['rows'])}/{z['raw_stations']} sampled stations; max gap {z['gap_m']:.3f} m. Lines guide the eye, not interpolated checks.",style="Caption")
    doc.add_heading("9.4 Summary of Deflection Check",2)
    a=r["numeric_audit"]
    doc.add_paragraph(f"Arithmetic cross-check: {a['sample_checks']:,} actual samples; {a['corner_checks']:,} enumerated ordinate combinations; maximum difference {a['max_abs_error_mm']:.2e} mm. No independent model verification.")
    summary_table=_table(doc,["Role / case","Down max (mm) / x (m)","Up max (mm) / x (m)","LL D/C"],[
        (DEFLECTION_ROLES[z["role"]]+" / "+z["case"],f"{z['down_mm']:.3f} / {z['governing_down']['x_m']:.3f}" if z["down_mm"]>0 else "0.000 / —",f"{z['up_mm']:.3f} / {z['governing_up']['x_m']:.3f}" if z["up_mm"]>0 else "0.000 / —",_n(z["dc"]) if z["dc"] is not None else "Not checked") for z in r["results"]
    ],[2.4,1.65,1.65,.9])
    if len(r["results"])<=10:
        for row in summary_table.rows[:-1]:
            for cell in row.cells:
                for paragraph in cell.paragraphs:paragraph.paragraph_format.keep_with_next=True
    g=max((z for z in r["results"] if z["role"]=="live"),key=lambda z:z["dc"])
    down=c["direction"]=="downward" or g["down_mm"]>=g["up_mm"]
    tr=g["governing_down" if down else "governing_up"]
    doc.add_paragraph(f"{r['status']}. Governing case {g['case']}.")
    calc_rows=[]
    if g["demand_mm"]<=0:doc.add_paragraph("No displacement demand in the checked direction; no governing nonzero ordinate.")
    else:doc.add_paragraph(f"Governing sampled ordinate x = {tr['x_m']:.4f} m, signed value = {tr['review_lo_mm' if down else 'review_hi_mm']:.4f} mm. Source response row {tr['lo_row' if down else 'hi_row']}.")
    if c["basis"]=="chord" and g["demand_mm"]>0:
        l,rr=g["left"],g["right"];t=tr["t"]
        if tr["x_m"] in (l["x_m"],rr["x_m"]):
            doc.add_paragraph("Governing endpoint ordinate = 0 by exact self subtraction.")
        else:
            raw=tr["lo_mm" if down else "hi_mm"];lv=l["hi_mm" if down else "lo_mm"];rv=rr["hi_mm" if down else "lo_mm"]
            calc_rows.extend([
                ("Station fraction t","(x − xL)/(xR − xL)",f"({tr['x_m']:.4f} − {l['x_m']:.4f}) / ({rr['x_m']:.4f} − {l['x_m']:.4f})",_n(t,6),"—"),
                ("Chord-relative d","u − [(1 − t) uL + t uR]",f"{raw:.4f} − [(1 − {t:.6f}) × ({lv:.4f}) + {t:.6f} × ({rv:.4f})]",_n(tr["review_lo_mm" if down else "review_hi_mm"],4),"mm")])
            doc.add_paragraph(f"Support source rows: {l['hi_row' if down else 'lo_row']} / {rr['hi_row' if down else 'lo_row']}.",style="Caption")
    calc_rows.extend([("Governing LL demand","Selected signed bound magnitude",f"{g['demand_mm']:.4f}",_n(g["demand_mm"],3),"mm"),
                      ("Utilization D/C","Demand / limit",f"{g['demand_mm']:.3f} / {r['limit_mm']:.3f}",_n(g["dc"],4),"—")])
    _sheet(doc,calc_rows)
    checks=r.get("stage_comparisons",[])
    if checks:
        doc.add_heading("Stage displacement and camber criteria",3)
        _table(doc,["Role / case","Direction","Demand / limit mm","D/C","Review"],[
            (DEFLECTION_ROLES[a["role"]]+" / "+a["case"],a["direction"]+"ward",f"{a['demand_mm']:.3f} / "+_n(a["limit_mm"],3),_n(a["dc"],3),a["status"]) for a in checks
        ],[2.0,.9,1.35,.75,1.6])
        for role in ("transfer","permanent","service"):
            for direction in ("up","down"):
                rr=[a for a in checks if a["role"]==role and a["direction"]==direction and a["dc"] is not None]
                if not rr:continue
                a=max(rr,key=lambda u:u["dc"])
                doc.add_paragraph(f"{DEFLECTION_ROLES[role]} / {a['case']}, {direction}ward: criterion {a['reference']}. "+(f"Station {a['x_m']:.3f} m; response Excel row {a['source_row']}." if a["x_m"] is not None else "No nonzero demand in this direction."))
                _sheet(doc,[("Stage displacement D/C","Demand / entered limit",f"{a['demand_mm']:.3f} / {a['limit_mm']:.3f}",_n(a["dc"],4),"—")])
    doc.add_heading("9.5 Displacement source trace and limitations",2)
    if c["basis"]=="chord":
        _table(doc,["Case","Left raw min / max (mm)","Right raw min / max (mm)"],[(z["case"],f"{z['left']['lo_mm']:.3f} / {z['left']['hi_mm']:.3f}",f"{z['right']['lo_mm']:.3f} / {z['right']['hi_mm']:.3f}") for z in r["results"]],[2.4,2.1,2.1])
    for z in r["results"]:
        m=z["mapping"]
        doc.add_paragraph(f"{DEFLECTION_ROLES[z['role']]} / {z['case']}: {z['filename']}, worksheet {z['sheet']}, Excel rows {m['first_row']}–{m['last_row']}; mapped columns {', '.join(z['headers'])}; station {m['station_unit']}, displacement {m['value_unit']}; original positive direction {'up' if m['up_sign']==1 else 'down'}. SHA-256 {z['sha256'][:12]}.")
        doc.add_paragraph("Source evidence: "+z["reference"])
    for note in r["limitations"]:doc.add_paragraph(note)

def _add_design_summary(doc,s):
    h=doc.add_heading("Design Review Summary",2)
    h.paragraph_format.page_break_before=True
    doc.add_paragraph(s["status"],style="Subtitle")
    doc.add_paragraph("Current module results are local numerical reviews only. A missing, stale or unresolved comparison has no numeric utilization; a source check or a ratio within limits does not establish code acceptance. No single global D/C is assigned.")
    doc.add_heading("Input and analysis readiness",3)
    _table(doc,["Ch.","Source / item","Status / value","Evidence"],[
        (a["Chapter"],a["Check"],a["Status"]+(f" / {a['Value']}" if a["Value"]!="—" else ""),a["Coverage"])
        for a in display_rows(s["sources"])],[.42,1.6,1.62,2.96])
    doc.add_heading("Governing reviewed comparisons",3)
    _table(doc,["Ch.","Check","Value / review","Governing location and coverage"],[
        (a["Chapter"],a["Check"],a["Value"]+" / "+a["Status"],(a["Governing"]+"; " if a["Governing"]!="—" else "")+a["Coverage"])
        for a in display_rows(s["checks"])],[.42,1.65,1.55,2.98])
    doc.add_heading("Analysis run reconciliation",3)
    doc.add_paragraph("Recorded force-package model/run: "+(s["recorded_run"] or "Not reconciled")+". References compare exactly after trimming whitespace; matching text does not establish actual case contents. Local reviews remain separate.")
    _table(doc,["Ch.","Source / reference","Connection","Required evidence"],[
        (a["Chapter"],a["Source"]+" / "+a["Reference"],a["Connection"],a["Evidence"]) for a in s["connections"]],[.42,1.75,1.65,2.78])
    doc.add_heading("Outstanding design scope",3)
    for a in s["outstanding"]:doc.add_paragraph(a,style="Caption")

def build_review_docx(project, *, mode="standard"):
    """Select presentation scope without changing calculation/source state."""
    if mode not in REPORT_MODES:raise ValueError("Unknown report mode.")
    return _render_review_docx(project, review_snapshot(project), mode=mode)


def _principal_figure(review, item):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    fig=Figure(figsize=(7,2.65),layout="constrained",dpi=220);FigureCanvasAgg(fig)
    ax=fig.subplots()
    rows=sorted((a for a in review["rows"] if (a["Stage"],a["Case"])==(item["Stage"],item["Case"])),
                key=lambda a:cut_order((a["Station (m)"],a["Cut"],a["Side"])))
    ax.plot([a["Station (m)"] for a in rows],[a["principal_mpa"] for a in rows],"o-",color=ENVELOPE_BLUE,lw=.95,ms=2.5,label="Principal tension upper bound")
    ax.axhline(0,color="#303030",lw=.7)
    if item["limit_mpa"] is not None:ax.axhline(item["limit_mpa"],color=LIMIT_ORANGE,lw=1,ls="--",label="Entered limit")
    ax.set_title(STAGE_LABELS[item["Stage"]]+" — "+item["Case"],fontsize=9)
    response_axes(ax,"Principal tensile stress (MPa)")
    ax.legend(fontsize=7,loc="best",frameon=False)
    out=BytesIO();fig.savefig(out,format="png");out.seek(0);fig.clear();return out

def _add_principal_tension(doc, review):
    doc.add_heading("8.9 Web principal tensile stress",2)
    p=review.get("principal_tension") if review else None
    if not p:
        doc.add_paragraph("NOT EVALUATED. Section-cut normal stress does not verify web principal tension; configure the restricted screen in Section 8.1 of the application.")
        return
    doc.add_paragraph("Conditional symmetric single-cell B-region screen using the same concrete-only reviewed cuts, independently bounded longitudinal stress, vertical shear and torsion. Neither the maximum stress nor force components are assumed coincident. Limits are either entered project criteria or explicitly mapped AASHTO 2020 normal-weight numerical screens, not code approval. Method reference: ASBI Design Manual for Concrete Segmental Bridges (2025), §4.4.2.1; simplified upper-bound implementation, not a complete code check.")
    g=p["geometry"];t=p["tmin_mm"];ao=p["ao_min_mm2"]
    _table(doc,["Reviewed geometric basis","Value","Unit"],[
        ("Maximum net first moment Q",_n(g["Qmax_mm3"]/1e9,6),"m³"),
        ("Independent Q integration",_n(g["Q_audit_mm3"]/1e9,6),"m³"),
        ("Centroidal inertia I33",_n(g["I33_mm4"]/1e12,6),"m⁴"),
        ("Minimum effective web thickness",_n(t,2),"mm"),
        ("Minimum enclosed median flow area",_n(ao/1e6,4),"m²")
    ],[3.2,2.2,1.0])
    doc.add_paragraph(f"Independent SI / matrix eigenvalue audit: {p['numeric_audit']['case_cut_checks']} groups; maximum arithmetic difference {p['numeric_audit']['max_abs_error_mpa']:.2e} MPa.")
    doc.add_paragraph("Geometry reference: "+p["geometry_reference"])
    doc.add_paragraph("Additional stress basis: "+p["additional_stress_reference"])
    _table(doc,["Stage / case","Cut / station","Principal bound MPa","Limit MPa","D/C","Review"],[
        (STAGE_LABELS[a["Stage"]]+" / "+a["Case"],f"{a['Cut']} {a['Side']} / {a['Station (m)']:.3f} m",_n(a["principal_mpa"],3),_n(a["limit_mpa"],3),_n(a["D/C"],3),a["Status"]) for a in p["summaries"]
    ],[1.55,1.2,1.0,.85,.65,1.35])
    for stage in ("transfer","service"):
        cases=[a for a in p["summaries"] if a["Stage"]==stage]
        if not cases:continue
        checked=[a for a in cases if a["D/C"] is not None]
        item=max(checked,key=lambda a:a["D/C"]) if checked else max(cases,key=lambda a:a["principal_mpa"])
        doc.add_paragraph(f"{STAGE_LABELS[stage]} — governing {'entered criterion' if checked else 'demand only'}: {item['Case']}, cut {item['Cut']} {item['Side']}, x = {item['Station (m)']:.3f} m.",style="Heading 3")
        doc.add_picture(_principal_figure(p,item),width=Inches(CONTENT_WIDTH))
        doc.paragraphs[-1].paragraph_format.keep_with_next=True
        doc.add_paragraph(f"Figure 8-{'7' if stage=='transfer' else '8'}. Conditional web principal tension bound, {item['Case']}; actual reviewed cuts only.",style="Caption")
        a=item; sx=a["sigma_x_mpa"];sy=a["sigma_y_mpa"]
        rows=[
            ("Vertical shear stress","|V2| × 1000 Q / (2 I33 t)",f"{a['V2']:.3f} × 1000 × {g['Qmax_mm3']:.6g} / (2 × {g['I33_mm4']:.6g} × {t:.3f})",_n(a["tau_v_mpa"],4),"MPa"),
            ("Torsion shear stress","|T| × 10⁶ / (2 Ao t)",f"{a['T']:.3f} × 10⁶ / (2 × {ao:.6g} × {t:.3f})",_n(a["tau_t_mpa"],4),"MPa"),
            ("Total absolute shear bound","τV + τT + τother",f"{a['tau_v_mpa']:.4f} + {a['tau_t_mpa']:.4f} + {a['tau_extra_mpa']:.4f}",_n(a["tau_mpa"],4),"MPa"),
            ("Principal tensile bound","max(0, (σx+σy)/2 + √(((σx−σy)/2)²+τ²))",f"max(0, ({sx:.4f}+{sy:.4f})/2 + √((({sx:.4f}−{sy:.4f})/2)²+{a['tau_mpa']:.4f}²))",_n(a["principal_mpa"],4),"MPa")]
        limit_basis=a.get("limit_basis") or {}
        if limit_basis.get("source")=="aashto_2020_normal_weight":
            rows.append(("Derived principal limit","0.110 λ √(fc in ksi) × 6.894757",f"0.110 × 1 × √({limit_basis['strength_ksi']:.6f}) × 6.894757",_n(a["limit_mpa"],4),"MPa"))
        if a["D/C"] is not None:rows.append(("Principal tension D/C","σ1 / limit",f"{a['principal_mpa']:.6f} / {a['limit_mpa']:.6f}",_n(a["D/C"],4),"—"))
        _sheet(doc,rows)
        sig=a["sigma_x_source_rows"]
        doc.add_paragraph(f"Excel source rows P/M2/M3: {sig['P']}/{sig['M2']}/{sig['M3']}; V2/V3/T: {a['V2_source_row']}/{a['V3_source_row']}/{a['T_source_row']}. |V3| = {a['V3']:.3f} kN; its applicable local shear effects require the separate reviewed additional stress bound.",style="Caption")
    for a in p["summaries"]:
        doc.add_paragraph(f"{STAGE_LABELS[a['Stage']]} — {a['Case']}: {a['limit_ref'] or 'No principal tensile limit entered.'}",style="Caption")
    for x in p["limitations"]:doc.add_paragraph(x)

def _add_automatic_transfer(doc,record_state):
    r,state=record_state
    if not r:
        if state!="NOT EVALUATED":doc.add_paragraph("Automatic transfer: "+state+". No current automatic result.")
        return
    from matplotlib.figure import Figure
    doc.add_heading("8.10 Automatic transfer web principal tension",2)
    doc.add_paragraph("Independent simple-support release screen — not an imported CSiBridge force source. Uniform centred self-weight and the actual spatial release tendon-force profile (after immediate losses, before SDL).")
    a=r["governing"];x=a["start_m"];y=a["end_m"]
    doc.add_paragraph(f"{r['status']}; reviewed B-region length {r['covered_m']:.3f}/{r['span_m']:.3f} m; governing interval {x:.4f}–{y:.4f} m. Reference: {r['reference']}.")
    _table(doc,["Adopted source","Value","Unit"],[
        ("Profile/support extent",_n(r["span_m"],3),"m"),("Uniform self-weight",_n(r["q_kn_m"],3),"kN/m"),
        ("Path-mean release Pe (not local force)",_n(r["release_pe_kn"],3),"kN"),
        ("Minimum effective web thickness",_n(r["tmin_mm"],1),"mm"),
        ("Qmax",_n(r["geometry"]["Qmax_mm3"]/1e9,6),"m³"),("Principal limit",_n(r["limit_mpa"],4) if r["limit_mpa"] is not None else "Not set","MPa")
    ],[3,1.3,1])
    fig=Figure(figsize=(6.4,2.55),layout="constrained")
    ax=fig.subplots()
    for i,row in enumerate(r["rows"]):
        ax.plot([row["start_m"],row["end_m"]],[row["principal_mpa"]]*2,color=ENVELOPE_BLUE,linewidth=1.25,label="Interval upper bound" if i==0 else None)
    if r["limit_mpa"] is not None:ax.axhline(r["limit_mpa"],color=LIMIT_ORANGE,linestyle="--",label="Entered/derived limit")
    ax.set_xlim(0,r["span_m"]);ax.set_xlabel("Station (m)")
    response_axes(ax,"Principal tensile stress (MPa)")
    ax.legend(loc="best",fontsize=7,frameon=False)
    png=BytesIO();fig.savefig(png,format="png");png.seek(0);fig.clear()
    doc.add_picture(png,width=Inches(CONTENT_WIDTH))
    doc.add_paragraph("Figure 8-9. Automatic release interval bounds; blank regions are excluded, not zero stress.",style="Caption")
    q=r["q_kn_m"];L=r["span_m"];I=r["I33_m4"];g=r["geometry"];t=r["tmin_mm"];sx=a["sigma_x_mpa"];sy=r["transverse_mpa"];tau=a["tau_mpa"]
    v=max(abs(a["V_min_kn"]),abs(a["V_max_kn"]))
    _sheet(doc,[
        ("Support reaction","wL / 2",f"{q:.4f} × {L:.4f} / 2",_n(r["reaction_kn"],3),"kN"),
        ("Gravity shear bounds","w(L/2−x)",f"{q:.4f} × ({L:.4f}/2 − [{y:.4f}, {x:.4f}])",f"{a['Vg_min_kn']:.3f} to {a['Vg_max_kn']:.3f}","kN"),
        ("Gravity moment bounds","w x (L−x)/2","Evaluate endpoints; split at midspan",f"{a['M_g_min_knm']:.3f} to {a['M_g_max_knm']:.3f}","kN·m"),
        ("Concrete axial force","−Σ(F ux)","Spatial release tendon-force bounds",f"{a['P_min_kn']:.3f} to {a['P_max_kn']:.3f}","kN"),
        ("Vertical PT component","Σ(F uz)","Signed; upward tangent positive",f"{a['Vpt_min_kn']:.3f} to {a['Vpt_max_kn']:.3f}","kN"),
        ("Effective concrete shear","Vg + Σ(F uz)",f"[{a['Vg_min_kn']:.3f}, {a['Vg_max_kn']:.3f}] + [{a['Vpt_min_kn']:.3f}, {a['Vpt_max_kn']:.3f}]",f"{a['V_min_kn']:.3f} to {a['V_max_kn']:.3f}","kN"),
        ("PT eccentric moment","Σ(F ux e)","e positive above centroid",f"{a['Mpt_min_knm']:.3f} to {a['Mpt_max_knm']:.3f}","kN·m"),
        ("Effective moment","Mg + Σ(F ux e)","Interval sum",f"{a['M_min_knm']:.3f} to {a['M_max_knm']:.3f}","kN·m"),
        ("Longitudinal tension bound","max(P/A − M y/I)/1000","Bounds over all outer vertices",_n(sx,4),"MPa"),
        ("Shear stress bound","|V|max × 1000 Q / (2 I t)",f"{v:.3f} × 1000 × {g['Qmax_mm3']:.5e}/(2 × {I*1e12:.5e} × {t:.2f})",_n(a["tau_v_mpa"],4),"MPa"),
        ("Total shear upper bound","τV + τother",f"{a['tau_v_mpa']:.4f} + {r['other_tau_mpa']:.4f}",_n(tau,4),"MPa"),
        ("Principal tension bound","max(0,(σx+σy)/2 + √(((σx−σy)/2)²+τ²))",f"max(0,({sx:.4f}+{sy:.4f})/2 + √((({sx:.4f}−{sy:.4f})/2)²+{tau:.4f}²))",_n(a["principal_mpa"],4),"MPa"),
    ])
    if a["dc"] is not None:
        _sheet(doc,[("Utilization","σ1 / limit",f"{a['principal_mpa']:.6f} / {r['limit_mpa']:.6f}",_n(a["dc"],4),"—")])
    doc.add_paragraph(r["limit_ref"],style="Caption")
    doc.add_paragraph("Spatial tendon force trace (governing interval):")
    _table(doc,["Tendon","F min (kN)","F max (kN)","ux","uz","e min/max (m)"],[(z["Tendon"],_n(z["Force min (kN)"],2),_n(z["Force max (kN)"],2),_n(z["cos"],4),_n(z["sin_z"],4),f"{z['e min (m)']:.3f} / {z['e max (m)']:.3f}") for z in a["tendon_trace"]],[1.2,1,1,.8,.8,1.3])
    cp=r.get("comparison")
    if cp:
        doc.add_paragraph(f"Optional existing CSiBridge comparison: {cp['filename']} / {cp['case']}; {len(cp['rows'])}/{cp['source_rows']} source rows in reviewed intervals. SHA {cp['sha256'][:12]}.")
        _table(doc,["Component","Largest outside-bound difference / excluded action","Unit"],[
            ("P",_n(cp["max_p_delta_kn"],3),"kN"),("|V2|",_n(cp["max_v_delta_kn"],3),"kN"),("|M3|",_n(cp["max_m_delta_knm"],3),"kN·m"),
            ("|V3| in CSI",_n(cp["max_lateral_kn"],3),"kN"),("|M2| in CSI",_n(cp["max_m2_knm"],3),"kN·m"),("|T| in CSI",_n(cp["max_torsion_knm"],3),"kN·m")
        ],[1.2,3.6,1])
        doc.add_paragraph(cp["note"])
    for note in r["limitations"]:doc.add_paragraph(note)
    doc.add_paragraph("Release loss input fingerprint: "+r["loss_fingerprint"],style="Caption")

def _render_review_docx(project, summary, *, mode, revision=None):
    """Internal renderer; bundle preparation creates the current summary once."""
    if mode not in REPORT_MODES:raise ValueError("Unknown report mode.")
    p=project["project"];s=project["section"];m=project["materials"]
    reviews=summary["reviews"]
    r,state=reviews["sls"]
    uls,uls_state=reviews["flexure"]
    doc=Document()
    apply_profile(doc,p,mode=mode)
    contents_page(doc)
    _add_design_summary(doc,summary)
    if revision:
        doc.add_paragraph("Prepared project snapshot SHA-256: "+revision, style="Caption")
        doc.core_properties.identifier=revision
    add_criteria(doc,project,_table,_sheet)
    add_model(doc,project,_table,_sheet)
    add_section(doc,project,_table,_sheet)
    add_losses(doc,project,_table,_sheet,_prestress_sheet,_factor_sheet)
    add_forces(doc,project,_table,[
        ("6 ULS flexure",uls_state+"; restricted uniaxial review only"),
        ("7 ULS shear and torsion",reviews["member"][1]+"; joint: "+reviews["joint"][1]),
        ("8 SLS normal stress",state+"; review only"),
        ("9 Deflection",reviews["deflection"][1])
    ],report_handoff_status(project))
    pair=summary["uls_pair"]
    doc.add_heading("5.5 Paired ULS source coverage",2)
    doc.add_paragraph(pair["status"]+". "+pair["note"])
    if pair["cases"]:
        _table(doc,["Output case","Matched rows","Inclusive only","Concrete only"],[(a["Case"],a["Matched rows"],a["Inclusive only"],a["Concrete only"]) for a in pair["cases"]],[3,1.2,1.2,1.2])
        if any(a["Inclusive only"] or a["Concrete only"] for a in pair["cases"]):
            doc.add_paragraph("Exact mismatching cut/step examples are available in the application. No omitted case or cut is assumed equivalent.",style="Caption")
    _add_flexure(doc,uls,uls_state)
    chapter(doc,7)
    _add_member_review(doc,project,reviews["member"])
    doc.add_paragraph("Drawing and joint reviews below are restricted to the recorded scope.")
    _add_dxf_geometry(doc,project)
    _add_joint_envelope(doc,project,reviews["joint"])
    chapter(doc,8)
    if not r:
        doc.add_paragraph(f"{state}. Complete and confirm Section 8 source, axis, geometry applicability and limit inputs. No current-project stress result is shown.")
    else:
        c=r["config"];b=r["section"]
        doc.add_paragraph(f"Model/run: {c['run_reference']}")
        doc.add_paragraph(f"Analysis and prestress basis: {c['pt_basis']}")
        doc.add_paragraph(f"Geometry applicability: {c['geometry_reference']}")
        doc.add_paragraph(f"Imported extent {r['span_m']:.3f} m; reviewed interval {c['start_m']:.3f}–{c['end_m']:.3f} m; {r['included_cuts']}/{r['total_cuts']} cuts per case. All cuts outside this interval remain unevaluated.")
        doc.add_paragraph(f"A = {b['A_m2']:.4f} m²; I33 = {b['I33_m4']:.4f} m⁴; I22 = {b['I22_m4']:.4f} m⁴; Ixy = {b['Ixy_m4']:.5g} m⁴.")
        doc.add_heading("8.1 Method and assumptions",2)
        doc.add_paragraph("Tension is positive. At a centroid-relative coordinate (x, y), σ = (P/A + cx + dy)/1000 MPa, where c and d solve the centroidal inertia matrix with right-hand side (s2 M2, s3 M3). P is in kN, moments in kN·m, and coordinates in m.")
        doc.add_paragraph(f"Confirmed signs: s2 = {c['m2_sign']:+d}; s3 = {c['m3_sign']:+d}. The calculation evaluates every outer polygon vertex; for a Max/Min envelope it chooses the independent extrema per term. This is a conservative algebraic bound, not a simultaneous stress state. No additional Pe is applied to the concrete-only FEA resultants.")
        if c.get("limit_mode")=="aashto_screen":
            doc.add_paragraph(f"Normal-weight AASHTO 2020 screening; confirmed maximum Xu/t = {c['wall_slenderness']:.3f}, phi_w = {wall_reduction(c['wall_slenderness']):.3f}. Zero tension is a conservative screening choice. Refer to individual case mappings; no code acceptance.")
        for number,(stage,face) in enumerate((("transfer","Top"),("service","Top"),("transfer","Bottom"),("service","Bottom")),2):
            title=f"{face} extreme elevation at {'transfer' if stage=='transfer' else 'final service'}"
            doc.add_heading(f"8.{number} {title}",2)
            doc.add_picture(_stress_figure(r,stage,face),width=Inches(CONTENT_WIDTH))
            doc.paragraphs[-1].paragraph_format.keep_with_next=True
            doc.add_paragraph(f"Figure 8-{number-1}. {title}: envelope of reviewed cuts and cases (tension positive). Lines guide the eye, not additional calculations. Orange limits appear only when common to all reviewed cases for this stage.",style="Caption")
        doc.add_heading("8.6 Stress summary",2)
        doc.add_paragraph("Top/bottom plots show only global extreme-elevation vertices. Full outer-perimeter bounds govern the section-cut stress criteria.")
        audit=r["numeric_audit"]
        doc.add_paragraph(f"Numerical audit: {audit['case_cut_checks']:,} case/cut groups, {audit['vertex_corner_checks']:,} vertex/corner evaluations; maximum stress difference {audit['max_abs_error_mpa']:.2e} MPa. Arithmetic only.")
        for n,stage in enumerate(("transfer","service"),5):
            doc.add_picture(_stress_figure(r,stage,"Stress"),width=Inches(CONTENT_WIDTH))
            doc.paragraphs[-1].paragraph_format.keep_with_next=True
            doc.add_paragraph(f"Figure 8-{n}. Full outer perimeter — {STAGE_LABELS[stage]}; reviewed cases only.",style="Caption")
        rows=[]
        for stage in ("transfer","service"):
            ss=[v["face_summary"] for v in r["summaries"] if v["Stage"]==stage]
            rows.append((STAGE_LABELS[stage],*[f"{min(v[f'{face} min (MPa)'] for v in ss):.3f} to {max(v[f'{face} max (MPa)'] for v in ss):.3f}" for face in ("Top","Bottom")]))
        _table(doc,["Stage","Top stress range (MPa)","Bottom stress range (MPa)"],rows,[2.0,2.3,2.3])
        doc.add_heading("Case extrema and entered limits",3)
        for stage in ("transfer","service"):
            doc.add_paragraph(STAGE_LABELS[stage],style="Heading 3")
            rows=[]
            for a in r["summaries"]:
                if a["Stage"]!=stage:continue
                rows.append((a["Case"],"Bound" if a["Source mode"].startswith("INDEPENDENT") else "Single",
                    f"{a['Min (MPa)']:.2f}\n@ {a['Min station (m)']:.3f} m",f"{a['Max (MPa)']:.2f}\n@ {a['Max station (m)']:.3f} m",
                    f"{_n(a['Compression limit (MPa)'],2)} / {_n(a['Tension limit (MPa)'],2)}",a["Status"]))
            _table(doc,["Case","Mode","Min MPa","Max MPa","C/T limits MPa","Review"],rows,[1.27,.65,1.06,1.06,.98,1.58])
        doc.add_heading("Governing entered criteria",3)
        doc.add_paragraph("Case limits may differ. Rank compression and positive tension separately by D/C; for zero tension, report the positive stress excess in MPa. A missing limit is not a pass.")
        if r["criteria_governing"]:
            _table(doc,["Stage / criterion","Value / unit","Case / station / cut","Review"],[
                (STAGE_LABELS[g["Stage"]]+" / "+g["Criterion"],f"{g['Value']:.4f} {g['Unit']}",f"{g['Case']} / {g['Station (m)']:.3f} m / {g['Cut']} {g['Side']}" if g["Station (m)"] is not None else "—",g["Status"]) for g in r["criteria_governing"]],[1.7,1.15,2.25,1.5])
        doc.add_paragraph(f"Cases without entered limits: {sum(z['Status']=='LIMIT NOT SET' for z in r['summaries'])}.")
        doc.add_heading("8.7 Governing calculation trace",2)
        seen_traces=set()
        for stage in ("transfer","service"):
            rr=[x for x in r["rows"] if x["Stage"]==stage]
            for kind,item in [("Minimum",min(rr,key=lambda x:x["Stress min (MPa)"])),("Maximum",max(rr,key=lambda x:x["Stress max (MPa)"]))]:
                tr=item["min_trace" if kind=="Minimum" else "max_trace"];v=tr["components"];co=tr["coefficients_mpa"]
                sig=sum(v[k]*co[k] for k in v)
                doc.add_paragraph(f"{STAGE_LABELS[stage]} — {kind}: {item['Case']}, cut {item['Cut']} ({item['Side']}), station {item['Station (m)']:.3f} m; vertex ({tr['x_mm']:.1f}, {tr['y_mm']:.1f}) mm; {item['Source mode']}.")
                _stress_sheet(doc,tr)
                seen_traces.add((item["Stage"],item["Case"],item["Cut"],item["Station (m)"],item["Side"],kind=="Minimum"))
        for g in r["criteria_governing"]:
            if g["Station (m)"] is None:continue
            item=next(x for x in r["rows"] if x["Stage"]==g["Stage"] and x["Case"]==g["Case"] and x["Cut"]==g["Cut"] and x["Station (m)"]==g["Station (m)"] and x["Side"]==g["Side"])
            comp=g["Criterion"]=="Compression"
            tr=item["min_trace" if comp else "max_trace"]
            demand=max(0., -item["Stress min (MPa)"] if comp else item["Stress max (MPa)"])
            limit=item["Compression limit (MPa)" if comp else "Tension limit (MPa)"]
            doc.add_paragraph(f"{STAGE_LABELS[g['Stage']]} — {g['Criterion']}: {g['Case']}, cut {g['Cut']} {g['Side']}, x={g['Station (m)']:.3f} m.")
            identity=(item["Stage"],item["Case"],item["Cut"],item["Station (m)"],item["Side"],comp)
            if identity in seen_traces:
                doc.add_paragraph("Stress substitution: same governing stress and source rows shown above.",style="Caption")
            else:
                _stress_sheet(doc,tr)
                seen_traces.add(identity)
            _sheet(doc,[(g["Criterion"],"Demand / limit" if limit else "max(0, tension)",f"{demand:.6f} / {limit:.6f}" if limit else f"max(0, {demand:.6f})",_n(g["Value"],4),g["Unit"])])
        doc.add_heading("8.8 Limit references and outstanding checks",2)
        refs={}
        for a in r["summaries"]:
            refs.setdefault((a["Stage"],a["Limit reference"]),[]).append(a["Case"])
        for (stage,ref),cases in refs.items():
            doc.add_paragraph(f"{STAGE_LABELS[stage]} — {', '.join(cases)}: {ref}")
        for text in r["limitations"]:doc.add_paragraph(text)
        doc.add_paragraph(f"Source fingerprint: {r['source_fingerprint']}")
    _add_principal_tension(doc,r)
    _add_automatic_transfer(doc,summary.get("auto_transfer",(None,"NOT EVALUATED")))
    _add_deflection(doc,project,reviews["deflection"])
    doc.add_heading("Outstanding design work",2)
    doc.add_paragraph("Complete ULS biaxial flexure and remaining resistance requirements, shear and torsion, local joint/diaphragm checks, and displacement/service criteria. Validate actual load combinations and prestress state against the selected project code. This draft cannot be issued for construction.")
    if mode=="detailed":add_case_extrema_appendix(doc,project,_table)
    doc.core_properties.title="Segmental Box Girder Calculation Review — "+REPORT_MODES[mode][0]
    doc.core_properties.subject="Incomplete engineering review draft"
    doc.core_properties.author="Segmental Box Girder Pro"
    f=BytesIO();doc.save(f);return f.getvalue()
