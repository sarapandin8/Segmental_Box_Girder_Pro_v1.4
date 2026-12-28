"""Single read-only design-review register, not a code acceptance engine.

Use the existing live gates and verified result objects; never reuse legacy
BG40 summary numbers. A local screen can remain current but disconnected from
the recorded final prestress analysis. Keep that distinction visible.
"""
from math import isfinite
from core.deflection_review import current as current_deflection
from core.sls_stress_review import current_review as current_sls, section_basis
from core.uls_flexure_review import current_review as current_flexure
from core.member_shear_torsion import current as current_member
from core.joint_envelope import current as current_joint
from core.tendon_adoption import adopted_tendon_area_basis
from core.prestress_handoff import handoff_status, saved_linear_sls_factor
from core.report_losses import loss_data
from core.report_forces import force_stage_data
from core.fea_results import package_integrity_gates, STAGE_LABELS
from core.validation import validate_project
from core.uls_source_roles import audit_uls_pair
from core.transfer_auto import current as current_auto_transfer

DRAFT="INCOMPLETE DESIGN REVIEW — NOT FOR CONSTRUCTION"
ERRORS=(ValueError,KeyError,TypeError,ArithmeticError,AttributeError,IndexError)

def _ref(x):
    return x.strip() if isinstance(x,str) else ""

def _fmt(x):
    return f"{float(x):.5g}"

def _locator(case,x=None,cut=None,side=None):
    if not case or case=="—":return "—"
    return str(case)+(f" / x={float(x):.4f} m" if x is not None else "")+(f" / cut {cut} {side or ''}" if cut is not None else "")

def _row(ch,check,status,detail,*,value=None,unit="",governing="—"):
    if value is not None:
        value=float(value)
        if not isfinite(value) or value<0:
            return dict(Chapter=ch,Check=check,Status="INVALID METRIC — REVIEW",Value=None,Unit=unit,Governing="—",Coverage="Nonfinite or negative utilization; no value shown.")
    return dict(Chapter=ch,Check=check,Status=status,Value=value,Unit=unit,Governing=governing,Coverage=detail)

def _dc(ch,check,value,governing,coverage):
    return _row(ch,check,"EXCEEDS — REVIEW" if float(value)>1 else "WITHIN SCREEN ONLY",coverage,value=value,unit="D/C",governing=governing)

def summarize_checks(reviews, *, selected=None):
    """No ranking of incompatible metrics, no artificial zero for unknown resistance."""
    rows=[]
    for key,ch,label in (("flexure","6","ULS P–M3"),("member","7","Member shear–torsion"),("joint","7","Typical joint / shear keys"),("sls","8","SLS normal stress"),("deflection","9","Live-load deflection")):
        if selected is not None and key not in selected:continue
        record,state=reviews[key]
        if not record:
            rows.append(_row(ch,label,state,"No current reviewed result. Reconfirm and calculate in the indicated chapter."))
            if key=="sls":rows.append(_row(ch,"Web principal tension",state,"No current reviewed normal-stress source or principal-tension comparison."))
            continue
        if key=="flexure":
            z=record
            valid=[r for r in z["rows"] if r["D/C"] is not None]
            missing=len(z["rows"])-len(valid)
            coverage=f"{z['included_cuts']}/{z['total_cuts']} cuts; {len(z['summaries'])} cases; {len(z['excluded_cases'])} excluded cases; {missing} unresolved projections. Conditional φ=0.90 trial; strain classification, biaxial/minimum resistance/detailing not verified."
            if valid:
                g=max(valid,key=lambda r:r["D/C"])
                rows.append(_dc(ch,label,g["D/C"],_locator(g["Case"],g["Station (m)"],g["Cut"],g["Side"])+f" / {g['Compression face']} compression",coverage))
            if missing or not valid:rows.append(_row(ch,"Unresolved flexural projections","NO POSITIVE CAPACITY IN SCOPE",coverage))
            if valid and all("1.33 Mu screen" in r for r in valid):
                g=max(valid,key=lambda r:r["D/C"])
                unresolved=sum(r["1.33 Mu screen"]!="SATISFIED — SCREEN ONLY" for r in z["rows"])
                rows.append(_row(ch,"Strict 1.33 Mu resistance screen","Mcr / APPLICABILITY REVIEW" if unresolved else "WITHIN SCREEN ONLY",
                    f"{unresolved}/{len(z['rows'])} projections not demonstrated by strict screen; cracking-moment alternative and joint applicability not evaluated.",
                    value=1.33*g["D/C"],unit="D/C",governing=_locator(g["Case"],g["Station (m)"],g["Cut"],g["Side"])))

        elif key=="member":
            z=record["result"];q=z["requirements"];g=z["governing"]
            cov=f"{z['included_cuts']}/{z['source']['cuts']} B-region cuts; {z['source']['cases']} imported cases; lateral shear/detailing excluded."
            for label1,k in (("Concrete shear cap","v_cap_dc"),("Section dimensions","dimension_dc")):
                a=g[label1]
                rows.append(_dc(ch,label1,q[k],_locator(a["case"],a["x_m"],a["cut"],a["side"]),cov))
            if z["provided"] is None:
                rows.append(_row(ch,"Reinforcement comparison","REQUIREMENTS ONLY — REBAR NOT REVIEWED",cov))
            else:
                for check,k,gov in (("Combined web steel","web_dc","Combined each web"),("Flange torsion steel","flange_dc","Torsion per wall At/s"),("Additional perimeter steel","al_dc","Additional perimeter Al"),("Spacing","spacing_dc",None)):
                    a=g.get(gov)
                    rows.append(_dc(ch,check,z["provided"][k],_locator(a["case"],a["x_m"],a["cut"],a["side"]) if a else "All reviewed B-region cuts",cov))
            lateral=g["Lateral shear (not checked)"]
            rows.append(_row(ch,"Lateral shear V3","DEMAND ONLY — CAPACITY NOT CHECKED",cov,
                value=lateral["v3_kn"],unit="kN",governing=_locator(lateral["case"],lateral["x_m"],lateral["cut"],lateral["side"])))
        elif key=="joint":
            z=record["result"];t=z["resistance"]
            cov=f"{z['extrema']['cuts']} imported cuts; {z['extrema']['cases']} cases; independent global maxima, not coincident or a joint-by-joint proof."
            if t is None:rows.append(_row(ch,label,z["status"],cov))
            else:
                side=max(("left","right"),key=lambda side:t[side+"_dc"])
                kind="legacy dry benchmark" if t["legacy"] else "entered resistance"
                rows.append(_dc(ch,f"Shear keys ({kind})",t[side+"_dc"],side.title()+" web; global demand",cov))
            for name,k in (("ULS contact","contact"),("Transfer contact","transfer_contact"),("Service contact","service_contact")):
                a=z.get(k)
                if not a:
                    rows.append(_row(ch,name,"NOT EVALUATED IN APP", "External contact evidence entered; not independently calculated." if k=="contact" and z["contact_mode"]=="external_verified" else "No current elastic joint contact comparison."))
                else:
                    rows.append(_row(ch,name,"WITHIN SCREEN ONLY" if a["screen_ok"] else "EXCEEDS — REVIEW",
                        f"{a['included_cuts']}/{a['total_cuts']} cuts; compression {_fmt(a['min_mpa'])} to {_fmt(a['max_mpa'])} MPa vs {_fmt(a['required_min_mpa'])} to {_fmt(a['allowed_max_mpa'])} MPa; not nonlinear contact."))
        elif key=="sls":
            z=record
            unchecked=sum(r["Status"]=="LIMIT NOT SET" for r in z["summaries"])
            cov=f"{z['included_cuts']}/{z['total_cuts']} cuts; {len(z['summaries'])} cases; {unchecked} without limits. Gross-section elastic bounds only."
            for a in z["criteria_governing"]:
                rows.append(_row(ch,f"{a['Stage'].title()} {a['Criterion']}",a["Status"],cov,
                    value=a["Value"],unit=a["Unit"],governing=_locator(a["Case"],a["Station (m)"],a["Cut"],a["Side"])))
            if unchecked or not z["criteria_governing"]:
                rows.append(_row(ch,"Unassigned stress criteria","LIMIT NOT SET",cov))
            principal=z.get("principal_tension")
            if not principal:
                rows.append(_row(ch,"Web principal tension","NOT EVALUATED","Optional restricted screen not configured. Normal stress does not verify principal tension."))
            else:
                for stage in ("transfer","service"):
                    a=[r for r in principal["summaries"] if r["Stage"]==stage]
                    checked=[r for r in a if r["D/C"] is not None]
                    missing=len(a)-len(checked)
                    pcov=f"{z['included_cuts']}/{z['total_cuts']} cuts; {len(checked)}/{len(a)} cases with limits; conditional symmetric B-region screen."
                    if checked:
                        gov=max(checked,key=lambda r:r["D/C"])
                        rows.append(_dc(ch,stage.title()+" web principal tension",gov["D/C"],_locator(gov["Case"],gov["Station (m)"],gov["Cut"],gov["Side"]),pcov))
                    if missing or not checked:rows.append(_row(ch,stage.title()+" unassigned principal tension limits","LIMIT NOT SET",pcov))
        else:
            z=record
            a=next(a for a in z["results"] if a["role"]=="live" and a["case"]==z["governing_case"])
            direction=z["config"]["direction"]
            g=a["governing_down"] if direction=="downward" or a["down_mm"]>=a["up_mm"] else a["governing_up"]
            cov=f"{len(a['rows'])} sampled stations; {_fmt(a['demand_mm'])} / {_fmt(z['limit_mm'])} mm; no staged solver; final sustained camber {'sampled' if z['permanent_available'] else 'not imported'}."
            rows.append(_dc(ch,label,z["governing_dc"],_locator(a["case"],g["x_m"] if a["demand_mm"]>0 else None),cov))
            for role,title in (("transfer","Transfer vertical displacement"),("permanent","Final sustained camber"),("service","Final total service displacement")):
                checks=[a for a in z.get("stage_comparisons",[]) if a["role"]==role]
                if not checks:
                    rows.append(_row(ch,title,"SOURCE NOT IMPORTED","No actual sampled displacement of this role; no substitution from other cases."))
                    continue
                for direction in ("up","down"):
                    rr=[a for a in checks if a["direction"]==direction]
                    checked=[a for a in rr if a["dc"] is not None]
                    detail=f"{len(checked)}/{len(rr)} cases with entered {direction}ward limits; sampled only."
                    if checked:
                        gov=max(checked,key=lambda u:u["dc"])
                        rows.append(_dc(ch,title+" — "+direction+"ward",gov["dc"],_locator(gov["case"],gov["x_m"]),detail))
                    if len(checked)<len(rr):
                        rows.append(_row(ch,title+" — "+direction+"ward limits","LIMIT NOT SET",detail))

    return rows

def auto_transfer_rows(ar,astate,configured):
    """Same release comparison for the decision dashboard and report."""
    if ar:
        gov=ar["governing"]
        cov=f"Automatic B-region only; {ar['covered_m']:.3f}/{ar['span_m']:.3f} m; {len(ar['rows'])} intervals; independent of FEA."
        return [_row("8","Automatic transfer web principal tension",ar["status"],cov,
            value=gov["dc"] if gov["dc"] is not None else gov["principal_mpa"],unit="D/C" if gov["dc"] is not None else "MPa",
            governing=f"x={gov['start_m']:.3f}–{gov['end_m']:.3f} m")]
    if configured:
        return [_row("8","Automatic transfer web principal tension",astate,"Reconfirm the current release ledger and reviewed B-region model.")]
    return []


def _connection(reviews, handoff, source_ok, factor):
    record=handoff.get("record") or {}
    att=record.get("reanalysis") or {}
    recorded=handoff.get("status")=="REANALYSIS RECORDED" and source_ok
    run=_ref(att.get("run_reference")) if recorded else ""
    out=[]
    for key,ch,label in (("flexure","6","Tendon-inclusive ULS"),("member","7","Concrete-only ULS member"),("joint","7","Concrete-only ULS joint"),("sls","8","Transfer / final service"),("deflection","9","Displacement sources")):
        r,state=reviews[key]
        if not r:
            out.append(dict(Chapter=ch,Source=label,Reference="—",Connection="NO CURRENT REVIEW",Evidence=state));continue
        c=r["config"]
        ref=_ref(c.get("run" if key=="deflection" else "run_reference"))
        if not run:status="HANDOFF NOT RECONCILED"
        elif not ref or ref!=run:status="RUN REFERENCE DIFFERS — REVIEW"
        elif key in ("member","joint","deflection"):status="REFERENCE MATCH; SEPARATE EXPORT REVIEW"
        else:status="REFERENCE MATCH; ENGINEER REVIEW"
        evidence=("Dedicated concrete-only source is outside the three-file handoff attestation." if key in ("member","joint") else
                  "Displacement workbooks are outside the force-package attestation." if key=="deflection" else
                  "Matching text and recorded source identities are not proof of actual analysis or load semantics.")
        if key=="flexure" and c.get("fpe_mode")!="linked_minimum":evidence+=" Manual fpe is not automatically reconciled to the loss ledger."
        if key=="sls" and factor is not None:evidence+=" Applied factor in the CSI model is not proven by the saved trial factor."
        out.append(dict(Chapter=ch,Source=label,Reference=ref or "—",Connection=status,Evidence=evidence))
    return out

def snapshot(project, *, issues=None):
    """Recompute live module gates once for report and summary presentation."""
    reviews={}
    for key,fn in (("flexure",current_flexure),("member",current_member),("joint",current_joint),("sls",current_sls),("deflection",current_deflection)):
        try:reviews[key]=fn(project)
        except ERRORS:reviews[key]=(None,"INVALID — REVIEW REQUIRED")
    # Report loss ledger is stricter than merely a cached saved loss.
    try:loss=loss_data(project)[0]
    except ERRORS:loss=None
    try:handoff=handoff_status(project)
    except ERRORS:handoff={"status":"INVALID HANDOFF","record":{},"note":"Reconfirm sources."}
    try:factor=saved_linear_sls_factor(project) if loss is not None else None
    except ERRORS:factor=None
    issues=validate_project(project) if issues is None else issues
    errors=sum(i.level=="ERROR" for i in issues);warnings=sum(i.level=="WARNING" for i in issues)
    sources=[_row("1–3","Input validation","BLOCKED INPUTS" if errors else "REVIEW REQUIRED" if warnings else "INPUT CHECKS ONLY",f"{errors} errors / {warnings} warnings across validator; not independent validation of actual criteria, loads or material certificates.")]
    try:
        geo=section_basis(project)
        sources.append(_row("2","Adopted section geometry","ARITHMETIC RECONCILED",f"Gross net A={_fmt(geo['A_m2'])} m²; drawing, station applicability and material strength still require confirmation."))
    except ERRORS:sources.append(_row("2","Adopted section geometry","NOT RECONCILED","Actual adopted polygon / properties required."))
    try:a=adopted_tendon_area_basis(project)
    except ERRORS:a={"ready":False}
    sources.append(_row("2","Adopted tendon inventory","SOURCE RECONCILED" if a["ready"] else "NOT ADOPTED / INVALID",
        f"{a['count']} tendons; Aps,total={_fmt(a['total_area_mm2'])} mm²." if a["ready"] else "Actual adopted layout required; no nominal baseline substitution."))
    sources.append(_row("4","Final-age PT loss","CURRENT ESTIMATE — REVIEW ONLY" if loss else "NOT CURRENT / UNVERIFIED",
        f"fpe,avg={_fmt(loss['fpe_mpa'])} MPa; Pe={_fmt(loss['pe_kn'])} kN; final age={_fmt(project['prestress']['segmental_time_step_inputs']['final_age_days'])} d." if loss else "No current reconciled loss ledger.",
        value=loss["loss_pct"] if loss and loss["loss_pct"]>=0 else None,unit="%" if loss else ""))
    sources.append(_row("4","CSI linear PT trial factor","TRIAL ONLY" if factor else "NOT RECORDED / NOT CURRENT",
        f"Basis: {factor.get('basis','—')}; do not apply again to imported final results." if factor else "May be inapplicable to a different modeling route; no guessed factor.",
        value=factor["factor"] if factor else None,unit="factor" if factor else ""))
    imports=project.get("fea_results",{}).get("stage_imports",{})
    bridge=project.get("project",{}).get("bridge_object","")
    source_ok=True
    for stage,label in STAGE_LABELS.items():
        p=imports.get(stage,{})
        try:
            d=force_stage_data(p,stage,bridge)
            status="SOURCE CHECKED";detail=f"{d['cases']} cases / {len(d['keys'])} cuts; {p['filename']} / {p['sha256'][:12]}."
        except ERRORS:
            source_ok=False;status="SOURCE MISSING / INVALID";detail="No current reconciled normalized force rows."
        sources.append(_row("5",label,status,detail))
    try:
        gates=package_integrity_gates(imports,bridge,span_m=loss["span_m"] if loss else None)
        source_ok=source_ok and bool(gates) and all(g["Status"]=="READY" for g in gates)
        bad=sum(g["Status"]!="READY" for g in gates)
    except ERRORS:source_ok=False;bad=None
    sources.append(_row("5","Cross-stage integrity","SOURCE CHECKED" if source_ok else "PACKAGE REVIEW REQUIRED",f"{bad} open source gates; source readiness is not design readiness." if bad is not None else "Source audit unavailable."))
    try:pair=audit_uls_pair(project)
    except ERRORS:pair={"status":"PAIR SOURCE INVALID","note":"Optional independent paired-source comparison unavailable.","cases":[]}
    sources.append(_row("5","Paired ULS source coverage" if pair["cases"] else "Optional paired ULS source coverage",pair["status"],pair["note"]))
    sources.append(_row("5","Prestress reanalysis",handoff["status"] if loss else "LOSS LEDGER NOT CURRENT / UNVERIFIED",
        handoff["note"] if loss else "No report-verified loss result; do not promote recorded handoff to current."))
    linked=bool(loss and source_ok)
    checks=summarize_checks(reviews)
    ar,astate=current_auto_transfer(project)
    checks.extend(auto_transfer_rows(ar,astate,bool(project.get("auto_transfer_review"))))
    return {"status":DRAFT,"reviews":reviews,"sources":sources,"checks":checks,"connections":_connection(reviews,handoff,linked,factor),
            "auto_transfer":(ar,astate),"uls_pair":pair,"recorded_run":_ref((handoff.get("record") or {}).get("reanalysis",{}).get("run_reference")) if linked and handoff["status"]=="REANALYSIS RECORDED" else "",
            "outstanding":["Full code applicability and actual load combinations; independent model/run and applied prestress verification.",
                           "ULS biaxial/flexure detailing, transverse/local actions and D-regions; actual BG45 reinforcement.",
                           "Dry-joint contact, effective failure area, approved resistance basis and special joints.",
                           "Actual staged/time-dependent and railway serviceability checks."]}

def display_rows(rows):
    """Presentation for UI, Word, and CSV: preserve unrounded status and blank missing metric."""
    return [{k:(_fmt(v)+" "+r["Unit"] if v is not None else "—") if k=="Value" else v
             for k,v in r.items() if k!="Unit"} for r in rows]
