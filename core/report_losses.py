"""Detailed report of the existing, current scoped external-PT loss result.
All numeric outputs are from the existing reviewed solver or reconciled
arithmetic on its saved rows. No new loss method or design acceptance.
"""
from io import BytesIO
from math import isfinite,isclose,exp
from docx.shared import Inches
from core.segmental_loss import COMPONENTS, material_functions, MPA_PER_KSI
from core.prestress_handoff import (current_loss_result,saved_linear_sls_factor,
                                    handoff_status)
from core.report_style import chapter,CONTENT_WIDTH,response_axes,ENVELOPE_BLUE,report_mode


def _n(v,d=3):return f"{float(v):,.{d}f}"

def _finite(v):
    if isinstance(v,bool) or not isfinite(float(v)):raise ValueError("Invalid saved numeric result.")
    return float(v)

def _same(a,b):
    if not isclose(_finite(a),_finite(b),rel_tol=1e-8,abs_tol=1e-5):
        raise ValueError("Saved loss ledger does not reconcile.")

def loss_data(project):
    """Report gate: verify the saved detailed ledger as well as existing audit."""
    r=current_loss_result(project)
    if not r:raise ValueError("No current verified final-age loss result in the saved project.")
    tl=project["tendon_layout"]; m=tl["adopted_model"]
    cfg=project["prestress"]["segmental_time_step_inputs"]
    by={t["tendon"]:t for t in m["tendons"]}
    stages={x["Tendon"]:int(x["Sequence"]) for x in tl["actual_strand_schedule"]["rows"]}
    ts=r["tendons"]
    if len(by)!=len(ts) or {t["Tendon"] for t in ts}!=set(by):
        raise ValueError("Loss ledger tendon inventory differs from source.")
    total_area=sum(_finite(t["Aps (mm²)"]) for t in ts)
    if total_area<=0:raise ValueError("Invalid tendon area.")
    for t in ts:
        src=by[t["Tendon"]]; aps=_finite(t["Aps (mm²)"]); pj=_finite(t["Pj (kN)"])
        if aps<=0 or pj<=0 or _finite(t["Pe (kN)"])<=0 or _finite(t["Pe release (kN)"])<=0:
            raise ValueError("Invalid tendon force or area.")
        _same(aps,src["area_mm2"]);_same(pj,src["force_imported_kN"])
        _same(t["Jack stage"],stages[t["Tendon"]])
        _same(t["fpj (MPa)"],pj*1000/aps)
        _same(t["fpe avg (MPa)"],t["Pe (kN)"]*1000/aps)
        _same(t["fpe release avg (MPa)"],t["Pe release (kN)"]*1000/aps)
        _same(t["fpj (MPa)"]-t["fpe avg (MPa)"],sum(_finite(t[k+" (MPa)"]) for k in COMPONENTS))
        _same(t["Final loss (%)"],100*(1-t["Pe (kN)"]/pj))
        if _finite(t["fpe min (MPa)"])<=0 or t["fpe min (MPa)"]>t["fpe avg (MPa)"]+1e-6:
            raise ValueError("Invalid saved sampled minimum stress.")
    for tag,key in (("pj_kn","Pj (kN)"),("pe_kn","Pe (kN)"),("release_pe_kn","Pe release (kN)")):
        _same(r[tag],sum(t[key] for t in ts))
    for key,force in (("fpj_mpa","pj_kn"),("fpe_mpa","pe_kn"),("release_fpe_mpa","release_pe_kn")):
        _same(r[key],r[force]*1000/total_area)
    for k in COMPONENTS:_same(r["components"][k],sum(t["Aps (mm²)"]*t[k+" (MPa)"] for t in ts)/total_area)
    _same(r["jacking_es_avg_mpa"],sum(t["Aps (mm²)"]*t["Jacking ES (MPa)"] for t in ts)/total_area)
    _same(r["loss_pct"],100*(1-r["pe_kn"]/r["pj_kn"]))
    _same(r["release_loss_pct"],100*(1-r["release_pe_kn"]/r["pj_kn"]))
    hist=r["history"]
    if len(hist)<2 or len(hist)!=int(r["steps"])+1:raise ValueError("Incomplete saved time-step history.")
    _same(hist[0]["age_days"],cfg["jack_age_days"]);_same(hist[-1]["age_days"],cfg["final_age_days"])
    _same(hist[-1]["fpe_avg_mpa"],r["fpe_mpa"])
    if not any(isclose(float(h["age_days"]),float(cfg["sdl_age_days"]),abs_tol=1e-7,rel_tol=0) for h in hist):
        raise ValueError("SDL event missing from time-step history.")
    for i,h in enumerate(hist):
        if _finite(h["age_days"])<=0 or _finite(h["fpe_avg_mpa"])<=0 or (i and h["age_days"]<=hist[i-1]["age_days"]):
            raise ValueError("Invalid chronological history.")
        _same(h["loss_pct"],100*(1-h["fpe_avg_mpa"]/r["fpj_mpa"]))
    if cfg["sdl_age_days"]!=cfg["jack_age_days"]:_same(hist[0]["fpe_avg_mpa"],r["release_fpe_mpa"])
    groups=r["jacking_stages"]
    if [g["Stage"] for g in groups]!=sorted(set(stages.values())):raise ValueError("Jacking stage trace mismatch.")
    total_locked=0
    for g in groups:
        members=[t for t in ts if t["Jack stage"]==g["Stage"]]
        if set(g["Tendons"].split(", "))!={t["Tendon"] for t in members}:raise ValueError("Jacking group membership mismatch.")
        _same(g["Count"],len(members));_same(g["Previously locked"],total_locked)
        _same(g["Pj group (kN)"],sum(t["Pj (kN)"] for t in members))
        if _finite(g["Locked force after stage (kN)"])<=0:raise ValueError("Invalid group force.")
        total_locked+=len(members)
    # Input and audit material are recorded, not inferred from an historic report.
    _same(r["span_m"],m["span_m"])
    return r,cfg,total_area


def _history_figure(r,cfg):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    f=Figure(figsize=(7,2.65),layout="constrained",dpi=210);FigureCanvasAgg(f)
    x=[h["age_days"] for h in r["history"]]
    for ax,key,y in zip(f.subplots(1,2),("fpe_avg_mpa","loss_pct"),("Mean prestress (MPa)","Net loss (%)")):
        response_axes(ax,y,"Concrete age (days, log scale)")
        ax.set_xscale("log")
        ax.plot(x,[h[key] for h in r["history"]],color=ENVELOPE_BLUE,lw=1.25)
        ax.scatter([x[0],x[-1]],[r["history"][0][key],r["history"][-1][key]],s=13,color=ENVELOPE_BLUE)
        ax.axvline(cfg["sdl_age_days"],color="#b27535",ls="--",lw=.8)
    out=BytesIO();f.savefig(out,format="png",dpi=210);f.clear();out.seek(0);return out


def add_losses(doc,project,table,sheet,summary_sheet,factor_sheet):
    chapter(doc,4);doc.add_heading("4.1 General",2)
    try:r,c,A=loss_data(project)
    except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError) as err:
        doc.add_paragraph("NOT EVALUATED — "+str(err)+" No example-report loss, effective stress or factor is substituted.")
        return
    ts=r["tendons"]; m=project["materials"]; ps=project["prestress"]
    n=len(ts); comps=r["components"]
    doc.add_paragraph("Representative final-age estimate only; not adopted into FEA by this report. External, freely sliding, unbonded PT; one-end stressing; simultaneous groups at one representative age on a prismatic, simply supported uncracked section. Existing incremental solver, using the implemented AASHTO LRFD 2020 5.9.3.2 and 5.4.2.3 material-function basis; not a full construction-stage or code-acceptance analysis.")
    table(doc,["Input","Value","Unit"],[(a,_n(v,d),u) for a,v,u,d in [
        ("Imported profile extent",r["span_m"],"m",4),("Number of tendons",n,"—",0),("Total prestressing area",A,"mm²",1),
        ("Total jack force",r["pj_kn"],"kN",2),("Steel modulus Ep",m["Ep_mpa"],"MPa",1),
        ("Concrete strength at stressing fci",m["fci_mpa"],"MPa",2),("Concrete modulus Eci",c["eci_mpa"],"MPa",1),
        ("Friction μ",ps["mu_external"],"—",4),("Wobble K",ps["wobble_external_per_m"],"1/m",6),
        ("Extra deviator angle",c["deviator_allowance_rad"],"rad",4),("Anchor set",ps["anchor_set_mm"],"mm",2),
        ("Jacking age",c["jack_age_days"],"day",2),("End of curing",c["curing_age_days"],"day",2),
        ("SDL age",c["sdl_age_days"],"day",2),("Final age",c["final_age_days"],"day",2),
        ("Released self weight",c["self_weight_kn_m"],"kN/m",2),("Sustained SDL",c["sdl_kn_m"],"kN/m",2),
        ("Relative humidity",ps["RH_percent"],"%",2),("Exposed V/S",c["vs_in"],"in.",3),
        ("Creep factor",c["creep_multiplier"],"—",3),("Shrinkage factor",c["shrink_multiplier"],"—",3),
        ("1000 h relaxation at 70% fpu",c["relaxation_70_pct"],"%",2),("1000 h relaxation at 80% fpu",c["relaxation_80_pct"],"%",2)]],[3.75,1.6,1.2])
    if c.get("advanced_override"):doc.add_paragraph("Recorded override basis: "+str(c.get("override_note","not recorded")))
    doc.add_paragraph("Input fingerprint: "+r["input_fingerprint"],style="Caption")
    # Separate physical loss components; substitutions use actual saved
    # length-weighted tendon means and area-weighted totals.
    ref=max(ts,key=lambda t:(t["friction (MPa)"],t["Tendon"])); name=ref["Tendon"]
    def row(label,formula,values,res,unit="MPa",d=3):return (label,formula,values,_n(res,d),unit)
    a=ref["Aps (mm²)"];pj=ref["Pj (kN)"];fj=ref["fpj (MPa)"]
    f=ref["friction (MPa)"];an=ref["anchorage (MPa)"]
    doc.add_heading("4.2 Friction loss",2)
    doc.add_paragraph(f"Calculation trace for {name} (largest saved mean friction loss; other tendons in the ledger). Along the imported 3D chord: fp(s) = fpj exp[−(Ks + μ(α + nδ))]. α is cumulative physical turning angle, n is number of passed bends, δ is the recorded extra angle. Each reported tendon stress is the arc-length-weighted mean of the solver's spatial samples, not the far-end stress.")
    sheet(doc,[row("Jack stress fpj","1000 Pj / Aps",f"1000 × {pj:.3f} / {a:.2f}",fj),
               row("Mean friction loss","fpj − mean(fp(s))",f"{fj:.3f} − {fj-f:.3f}",f),
               row("Mean after friction","fpj − ΔfF",f"{fj:.3f} − {f:.3f}",fj-f)])
    # Independent same-model check stores the physical chord geometry and
    # end-stress diagnostic; do not label that as production mean loss.
    try:
        rr=next(x for x in r["engineering_audit"]["reference"]["rows"] if x["Tendon"]==name)
        ell=_finite(rr["Arc length (m)"]);alpha=_finite(rr["Physical bend angle (rad)"])
        bends=_finite(rr["Inferred bends"]);mu=_finite(ps["mu_external"]);K=_finite(ps["wobble_external_per_m"]);delta=_finite(c["deviator_allowance_rad"])
        if ell<r["span_m"]-1e-6 or alpha<0 or bends<0 or bends!=int(bends):raise ValueError("Invalid audit geometry.")
        end=fj*exp(-K*ell-mu*(alpha+bends*delta))
        _same(end,rr["Friction end stress (MPa)"])
        sheet(doc,[row("Far-end diagnostic","fpj exp[−Kℓ − μ(α + nδ)]",
                      f"{fj:.3f} exp[−{K:.6f}×{ell:.4f} − {mu:.4f}×({alpha:.5f}+{int(bends)}×{delta:.4f})]",end)])
        doc.add_paragraph("Far-end calculation uses the stored independent chord-integration diagnostic, not the mean carried into total loss.",style="Caption")
    except (ValueError,KeyError,TypeError,ArithmeticError,StopIteration):
        doc.add_paragraph("Independent end-stress detail unavailable or inconsistent; not reproduced.",style="Caption")
    doc.add_heading("4.3 Anchorage set loss",2)
    doc.add_paragraph("Anchor draw-in is solved by compatibility: Δa = ∫(fp − fseated)/Ep ds. Reverse friction uses the physical turn and wobble, without the extra jacking angle. No uniform-slip or local maximum is substituted for the length mean.")
    sheet(doc,[row("Mean anchorage loss","mean(fp) − mean(fseated)",f"{fj-f:.3f} − {fj-f-an:.3f}",an),
               row("Mean after seating","fpj − ΔfF − ΔfA",f"{fj:.3f} − {f:.3f} − {an:.3f}",fj-f-an)])
    doc.add_heading("4.4 Elastic shortening and permanent-load interaction",2)
    doc.add_paragraph("Equal stage numbers denote simultaneous stressing at maintained jack targets. Only earlier locked tendons undergo the group's compatibility increment. Self-weight release and SDL event change steel stress through the same coupled elastic model; a signed gain is not a second loss.")
    table(doc,["Stage","Tendons locked together","No. previously locked","Group Pj (kN)","Total locked force (kN)"],[
        (g["Stage"],g["Tendons"],g["Previously locked"],_n(g["Pj group (kN)"],2),_n(g["Locked force after stage (kN)"],2)) for g in r["jacking_stages"]
    ],[.65,2.25,1.1,1.2,1.4])
    es=r["jacking_es_avg_mpa"]; net=comps["elastic"]
    sheet(doc,[row("Jacking ES (mean)","Σ Aps,i ΔfES,i / Σ Aps,i",f"{es*A:.3f} / {A:.2f}",es),
               row("Permanent-load gain","ΔfES,jack − ΔfES,net",f"{es:.3f} − ({net:.3f})",es-net),
               row("Net elastic loss","ΔfES,jack − gain",f"{es:.3f} − ({es-net:.3f})",net)])
    doc.add_paragraph("Compatibility result: Δf = −(I + Ep H)⁻¹ Ep Δεfree, where H is the solver's integrated elastic flexibility matrix. The displayed group/mean values are solved outputs, not a one-tendon approximate code equation.",style="Caption")
    doc.add_heading("4.5 Time-dependent losses",2)
    doc.add_paragraph("Stress-history increments use the adopted creep and shrinkage material functions. Each age interval is processed with elastic compatibility. Relaxation uses the entered 1000-hour product data and an approximate logarithmic time model; not a general AASHTO staged relaxation law.")
    doc.add_paragraph("Implemented relations: Δεcr = Σ[Δσc / Eci × Δφ(t,ti)]; Δεsh = εsh(t) − εsh(tprev). The relaxation free stress decrement depends on current mean steel stress and the elapsed log-time increment. Full integration is not reconstructed from the final mean.",style="Caption")
    # Reproduce the material function already called by the solver (the
    # only unit conversion here is its MPa to ksi conversion).
    fci=_finite(m["fci_mpa"]);rh=_finite(ps["RH_percent"]);vs=_finite(c["vs_in"])
    age=_finite(c["jack_age_days"]);final=_finite(c["final_age_days"]);cure=_finite(c["curing_age_days"])
    cm=_finite(c["creep_multiplier"]);sm=_finite(c["shrink_multiplier"])
    fc=fci/MPA_PER_KSI;ks=max(1.,1.45-.13*vs);kf=5/(1+fc);tau=12*(100-4*fc)/(fc+20)
    khc=1.56-.008*rh;khs=2-.014*rh;dry=1.2 if cure<5 else 1.
    phi,sh=material_functions(fci,rh,vs,cure,cm,sm)
    kt=(final-age)/(tau+final-age)
    sheet(doc,[row("fci in ksi","fci / 6.894757",f"{fci:.3f} / 6.894757",fc,"ksi",5),
               row("Size factor ks","max(1, 1.45 − 0.13 V/S)",f"max(1, 1.45 − 0.13 × {vs:.3f})",ks,"—",5),
               row("Strength factor kf","5 / (1 + fci,ksi)",f"5 / (1 + {fc:.5f})",kf,"—",5),
               row("Duration constant τ","12(100 − 4fci)/(fci + 20)",f"12(100 − 4×{fc:.5f}) / ({fc:.5f}+20)",tau,"day",4),
               row("Creep φ(tf,tj)","1.9 ks khc kf ktd tj⁻⁰·¹¹⁸ × C",f"1.9 × {ks:.5f} × {khc:.5f} × {kf:.5f} × {kt:.6f} × {age:.2f}⁻⁰·¹¹⁸ × {cm:.3f}",phi(final,age),"—",5),
               row("Shrinkage at jacking","10⁶ × εsh(tj)",f"480 × {ks:.5f} × {khs:.5f} × {kf:.5f} × {((age-cure)/(tau+age-cure)):.6f} × {dry:.1f} × {sm:.3f}",sh(age)*1e6,"με",3),
               row("Shrinkage at final age","10⁶ × εsh(tf)",f"480 × {ks:.5f} × {khs:.5f} × {kf:.5f} × {((final-cure)/(tau+final-cure)):.6f} × {dry:.1f} × {sm:.3f}",sh(final)*1e6,"με",3),
               row("Post-jack free shrinkage","10⁶ [εsh(tf) − εsh(tj)]",f"{sh(final)*1e6:.3f} − {sh(age)*1e6:.3f}",(sh(final)-sh(age))*1e6,"με",3)])
    doc.add_paragraph("Material-function trace only (implemented code basis 5.4.2.3.2–3); C is the creep calibration factor. The final creep/shrinkage steel losses below include stress-history and compatibility, not simply Ep times these coefficients.",style="Caption")
    td=sum(comps[k] for k in ("creep","shrinkage","relaxation"))
    sheet(doc,[row(k.title()+" loss (mean)","Σ Aps,i Δfi / Σ Aps,i",f"{comps[k]*A:.3f} / {A:.2f}",comps[k]) for k in ("creep","shrinkage","relaxation")]+[
        row("Time-dependent subtotal","ΔfCR + ΔfSH + ΔfR"," + ".join(f"({comps[k]:.3f})" for k in ("creep","shrinkage","relaxation")),td)])
    doc.add_picture(_history_figure(r,c),width=Inches(CONTENT_WIDTH));doc.paragraphs[-1].paragraph_format.keep_with_next=True
    doc.add_paragraph(f"Figure 4-1. Saved time-step history; {r['steps']} intervals. First state includes released self weight (and SDL if applied at jacking age); orange dashed line marks SDL age. Lines connect computed ages, not a staged FEA response.",style="Caption")
    h=r["history"]; indices=sorted({0,len(h)-1,next(i for i,v in enumerate(h) if isclose(v["age_days"],c["sdl_age_days"],abs_tol=1e-7,rel_tol=0))})
    if report_mode(doc)=="detailed":
        indices=range(len(h))
        doc.add_paragraph("Complete saved time-step table (representative model, not staged FEA).",style="Caption")
    table(doc,["Concrete age (day)","Mean steel stress (MPa)","Net loss / Pj (%)"],[(_n(h[i]["age_days"],2),_n(h[i]["fpe_avg_mpa"],3),_n(h[i]["loss_pct"],4)) for i in indices],[2.2,2.2,2.2])
    doc.add_heading("4.6 Summary of Prestress Losses",2)
    doc.add_paragraph("Per-tendon loss ledger, signed MPa. Elastic includes permanent-load interaction. The mean over all tendons is area-weighted; total percentage is force-based relative to ΣPj, including unequal Pj or Aps.")
    if report_mode(doc)=="compact":
        doc.add_paragraph("Compact scope: individual component ledger omitted; system signed component means and each tendon final force/loss are retained. Standard or Detailed includes the complete component ledger.",style="Caption")
        component_rows=[]
    else:
        component_rows=[(t["Tendon"],*[_n(t[k+" (MPa)"],2) for k in COMPONENTS]) for t in ts]
    table(doc,["Tendon","Friction","Anchor","Net ES","Creep","Shrink.","Relax."],component_rows
    +[("System mean",*[_n(comps[k],3) for k in COMPONENTS])],[1.18,.9,.9,.9,.9,.9,.9])
    table(doc,["Tendon","Pj (kN)","Release Pe (kN)","Final Pe (kN)","Final fpe (MPa)","Loss (%)"],[
        (t["Tendon"],_n(t["Pj (kN)"],2),_n(t["Pe release (kN)"],2),_n(t["Pe (kN)"],2),_n(t["fpe avg (MPa)"],2),_n(t["Final loss (%)"],3)) for t in ts
    ],[1.15,1.05,1.15,1.15,1.15,.95])
    sheet(doc,[row("System mean fpj","1000 ΣPj / ΣAps",f"1000 × {r['pj_kn']:.3f} / {A:.2f}",r["fpj_mpa"]),
               row("Total mean stress loss","Σ signed components"," + ".join(f"({comps[k]:.3f})" for k in COMPONENTS),r["fpj_mpa"]-r["fpe_mpa"]),
               row("Release effective force","Σ Pe,release,i",f"Sum of {n} solved release forces",r["release_pe_kn"],"kN",2),
               row("Release loss / Pj","100 (1 − Pe,release / Pj)",f"100 × (1 − {r['release_pe_kn']:.3f} / {r['pj_kn']:.3f})",r["release_loss_pct"],"%")])
    summary_sheet(doc,r,include_components=False)
    aud=r["engineering_audit"]
    doc.add_heading("Numerical reconciliation",3)
    doc.add_paragraph("Internal arithmetic check of the same representative assumptions; not experimental, code-compliance or CSI-model validation.",style="Caption")
    table(doc,["Check","Recorded deviation","Internal tolerance"],[
        ("Mesh/time refinement (percentage points)",_n(r["convergence_loss_pct_points"],5),"0.25 pp"),
        ("Independent same-model mean loss (percentage points)",_n(aud["delta_loss_pp"],5),"0.25 pp"),
        ("Maximum component difference (MPa)",_n(aud["max_component_mpa"],4),"1 MPa"),
        ("Maximum tendon difference (MPa)",_n(aud["max_tendon_mpa"],4),"3 MPa")],[3.4,1.5,1.7])
    doc.add_heading("4.7 CSiBridge handoff",2)
    factor=saved_linear_sls_factor(project)
    if not factor:
        doc.add_paragraph("No current reviewed CSiBridge factor saved. Do not substitute a historical factor or total-loss percentage.")
        return
    basis=factor["basis"]
    if basis!="section_proxy":
        try:
            _same(factor["target_pe_kn"],r["pe_kn"])
            _same(factor["predicted_pe_kn"],factor["factor"]*factor["pt_case_kn"]+factor["permanent_case_kn"])
            _same(factor["predicted_pe_kn"],r["pe_kn"])
        except (ValueError,KeyError,TypeError,ArithmeticError):
            doc.add_paragraph("Recorded trial factor detail does not reconcile; factor withheld.")
            return
    desc={"app_proxy":"App-only proxy — NOT CSI verified",
          "csi_totals":"User-entered reviewed CSI tendon totals — not independently verified here",
          "section_proxy":"CSI section-force proxy — not a physical tendon-force match"}[basis]
    doc.add_paragraph(f"Recorded trial: {desc}. Reference: {factor['reference']}. Apply only to the isolated linear prestress load case; retain original Pj, verified native initial losses and actual permanent-load factors. Not a staged analysis or proof of an actual rerun.").paragraph_format.keep_with_next=True
    factor_sheet(doc,factor)
    if basis=="section_proxy":
        a=factor["section_evidence"]
        doc.add_paragraph(f"Fit extent {a['fit_start_m']:.4f}–{a['fit_end_m']:.4f} m; {a['selected_count']} sampled fit points; SHA-256 {a['sha256'][:12]}. Axial trial and moment diagnostic may differ. No target Pe equality is asserted.")
        for w in a.get("warnings",[]):doc.add_paragraph(str(w),style="Caption")
    else:
        sheet(doc,[row("Predicted final Pe","k × Ppt + Pperm",f"{factor['factor']:.6f} × {factor['pt_case_kn']:.3f} + ({factor['permanent_case_kn']:.3f})",factor["factor"]*factor["pt_case_kn"]+factor["permanent_case_kn"],"kN",2)])
    doc.add_paragraph("Recorded handoff: "+handoff_status(project)["status"]+". Review actual tendon force distributions, girder effects and final combinations before use.",style="Caption")


def report_handoff_status(project):
    try:
        loss_data(project)
        return handoff_status(project)["status"]
    except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError):
        return "NO CURRENT RECONCILED LOSS FOR REPORT"
