"""Scoped incremental loss analysis for a prismatic span-by-span external-PT girder.

AASHTO LRFD 2020 5.9.3.2 and 5.4.2.3 material functions; 5.9.3.4.1
requires a time-step analysis for segmental construction. This is a
representative one-age, one-campaign, simply-supported model, not a general
staged FEA or automatic design approval. No legacy BG40 loss is consumed.
"""
from __future__ import annotations
import hashlib
import json
import math
import numpy as np

MPA_PER_KSI = 6.894757293168
COMPONENTS = ("friction", "anchorage", "elastic", "creep", "shrinkage", "relaxation")
REVISION = "segmental-incremental-1-linked-4-engineering-audit"


def schedule_rows(model, saved=None):
    """Unconfirmed proposals; CSI source area and force are never edited."""
    saved = saved or {}
    valid_saved = saved.get("source_fingerprint") == model.get("model_fingerprint")
    edits = {r["Tendon"]: r for r in saved.get("rows", [])} if valid_saved else {}
    out = []
    for i, t in enumerate(model.get("tendons", []), 1):
        name = t["tendon"]
        r = {"Tendon": name, "Count": int(t.get("strand_count") or 0),
             "Diameter (mm)": 15.2, "Strand area (mm²)": 140.0,
             "Sequence": i, "CSI Aps (mm²)": float(t["area_mm2"]),
             "CSI Pj (kN)": float(t["force_imported_kN"])}
        for k in ("Count", "Diameter (mm)", "Strand area (mm²)", "Sequence"):
            if name in edits:
                r[k] = edits[name].get(k, r[k])
        out.append(r)
    return out


def validate_schedule(model, schedule, project=None):
    rows = schedule_rows(model, schedule)
    errs = []
    if not rows or schedule.get("source_fingerprint") != model.get("model_fingerprint") or not schedule.get("confirmed"):
        errs.append("Confirm actual strand sizes, counts, areas and jacking order in Section 2.4.")
    # New material-linked schedule: current source nominal sizes must still match.
    # Existing explicitly reviewed uniform or mixed manual schedules remain valid.
    if project is not None and "material_basis" in schedule:
        try:
            basis = {"diameter_mm": float(project["materials"]["strand_diameter_mm"]),
                     "area_mm2": float(project["materials"]["strand_area_mm2"])}
            if schedule["material_basis"] != basis or any(
                float(r["Diameter (mm)"]) != basis["diameter_mm"] or
                float(r["Strand area (mm²)"]) != basis["area_mm2"] for r in rows):
                errs.append("Section 1.2 nominal strand size changed; review and confirm the linked schedule.")
        except (ValueError, TypeError, KeyError):
            errs.append("Invalid linked nominal strand basis; review 1.2 and 2.4.")
    provided = schedule.get("rows", [])
    if len(provided) != len(rows) or {r.get("Tendon") for r in provided} != {r["Tendon"] for r in rows}:
        errs.append("Tendon schedule does not cover the adopted source.")
    seq = []
    for r in rows:
        try:
            n, d, a, order = (float(r[k]) for k in ("Count","Diameter (mm)","Strand area (mm²)","Sequence"))
            if not all(math.isfinite(x) and x > 0 for x in (n,d,a,order)) or n != int(n) or order != int(order):
                raise ValueError()
            seq.append(int(order))
            if abs(n*a-r["CSI Aps (mm²)"]) > max(0.01, 1e-7*r["CSI Aps (mm²)"]):
                errs.append(f"{r['Tendon']}: entered Aps {n*a:g} differs from CSI {r['CSI Aps (mm²)']:g} mm²; reconcile source.")
            if not math.isfinite(r["CSI Pj (kN)"]) or r["CSI Pj (kN)"] <= 0:
                errs.append(f"{r['Tendon']}: missing imported jacking force.")
        except (ValueError, TypeError, OverflowError):
            errs.append(f"{r['Tendon']}: invalid strand size/count or sequence.")
    # An equal stage number means simultaneous stressing under maintained jack
    # targets; distinct stages must be contiguous. Existing unique orders work.
    if sorted(set(seq)) != list(range(1,len(set(seq))+1)):
        errs.append("Jack stages must start at 1 and be consecutive without gaps. Repeat a stage number for tendons stressed simultaneously.")
    return rows, errs


def suggest_lr_stages(rows):
    """Offer L/R paired stages only for unambiguous complete name pairs.
    The user must still confirm their actual construction order.
    """
    groups = {}
    for row in rows:
        name = str(row["Tendon"])
        import re
        match=re.fullmatch(r"(.+)-([LR])(\d*)",name,re.IGNORECASE)
        if not match:return {}
        base,side,suffix=match.groups()
        # T1-L1/T1-R1 are pair candidates as well as T1-L/T1-R.
        # Do not group different suffixes or infer missing counterparts.
        sides=groups.setdefault((base,suffix),{})
        if side.upper() in sides:return {}
        sides[side.upper()]=name
    if not groups or any(set(sides) != {"L","R"} for sides in groups.values()):
        return {}
    return {name: stage for stage,sides in enumerate(groups.values(),1) for name in sides.values()}


def source_span(project, model):
    """Reference only the common uploaded cut/profile extent, not nominal span."""
    length = float(model.get("span_m") or 0)
    errors = []
    if length <= 0 or not math.isfinite(length):
        errors.append("Missing imported tendon span.")
    for name, payload in project.get("fea_results", {}).get("stage_imports", {}).items():
        if not payload.get("valid"):
            continue
        obj = model.get("active_bridge_object")
        try:
            x0 = float(payload["summary"]["distance_min_m"])
            x1 = float(payload["summary"]["distance_max_m"])
            if not (math.isfinite(x0) and math.isfinite(x1)):
                raise ValueError("nonfinite station")
        except (ValueError, TypeError, KeyError, OverflowError):
            errors.append(f"{name}: missing/invalid CSI cut origin/span; review Section 5.1 and re-import the correct workbook.")
            continue
        objects = payload.get("bridge_objects") or []
        if abs(x0) > 1e-5 or abs(x1-length) > 1e-5 or objects != [obj]:
            actual = ", ".join(map(str, objects)) or "(missing)"
            errors.append(f"{name}: CSI cut origin/span/object does not match adopted tendon profile. "
                          f"FEA: {actual}, {x0:.6f}–{x1:.6f} m; tendon: {obj}, 0–{length:.6f} m. "
                          "Review Section 5.1 and the adopted Section 2.4 profile; do not stretch stations.")
    return length, errors


def _finite(v, name, low=0., high=math.inf):
    v=float(v)
    if not math.isfinite(v) or not low <= v <= high:
        raise ValueError(f"Invalid {name}.")
    return v


def material_functions(fci, rh, vs_in, curing_age, creep_multiplier=1., shrink_multiplier=1.):
    # US customary equations converted only where required (MPa -> ksi, V/S in inches).
    ksi = _finite(fci,"fci",0.01,15*MPA_PER_KSI)/MPA_PER_KSI
    h = _finite(rh,"RH",0,100)
    vs = _finite(vs_in,"V/S",1e-6)
    ks=max(1.,1.45-.13*vs); kf=5/(1+ksi)
    denominator=12*(100-4*ksi)/(ksi+20)
    def ktd(t): return max(t,0)/(denominator+max(t,0))
    def creep(t, age): return creep_multiplier*1.9*ks*(1.56-.008*h)*kf*ktd(t-age)*age**(-.118)
    # Time measured from end of curing; early drying correction, Art. 5.4.2.3.3.
    def shrink(t): return shrink_multiplier*(1.2 if curing_age<5 else 1.)*.00048*ks*(2-.014*h)*kf*ktd(t-curing_age)
    return creep, shrink


def _path(t, edges, length, mu, k, da, ep, fj, angle_allowance, *, spatial=False):
    """Piecewise-linear external tendon, mid-cell evaluation, one stressing end.

    Physical bends are changes of direction of the adopted 3D chord. Extra
    deviator allowance applies only to jacking; reverse seating omits it.
    """
    v=t["vertical_profile"]; h=t["horizontal_profile"]
    for p in (v,h):
        if len(p)<2 or abs(p[0]["x_m"])>1e-6 or abs(p[-1]["x_m"]-length)>1e-6:
            raise ValueError(f"{t['tendon']}: profile must cover the entire span.")
        if any("linear" not in str(r.get("seg_type","")).lower() for r in p[1:]):
            raise ValueError(f"{t['tendon']}: only linear chord geometry supported.")
    x=(edges[:-1]+edges[1:])/2
    z=np.interp(edges,[r["x_m"] for r in v],[r["dp_top_m"] for r in v])
    y=np.interp(edges,[r["x_m"] for r in h],[r["horiz_off_m"] for r in h])
    vectors=np.column_stack([np.diff(edges),np.diff(y),np.diff(z)])
    ds=np.linalg.norm(vectors,axis=1)
    u=vectors/ds[:,None]
    # Angle is zero at mesh subdivisions lying on a straight chord.
    dots=np.sum(u[:-1]*u[1:],axis=1)
    angle=np.arccos(np.clip(dots,-1,1))
    angle[angle<1e-6]=0.
    if str(t["jack_from"]).strip().lower()=="end":
        angle=angle[::-1]; ds_route=ds[::-1]
        reverse=True
    elif str(t["jack_from"]).strip().lower()=="start":
        ds_route=ds;reverse=False
    else:
        raise ValueError(f"{t['tendon']}: two-end or unknown JackFrom outside this solver scope.")
    ar=np.r_[0.,np.cumsum(angle)]
    count=np.r_[0.,np.cumsum(angle>1e-6)]
    s=np.cumsum(ds_route)-.5*ds_route
    theor=k*s+mu*ar
    f=fj*np.exp(-theor-mu*angle_allowance*count)
    # Solve draw-in using force compatibility, reverse physical friction.
    def after(trial): return np.minimum(f,trial*np.exp(theor))
    if da:
        if da/1000.0 > np.sum(f/ep*ds_route):
            raise ValueError(f"{t['tendon']}: seating exceeds available elongation.")
        lo,hi=0.,fj
        for _ in range(64):
            mid=(lo+hi)/2
            if np.sum((f-after(mid))/ep*ds_route)>da/1000.0: lo=mid
            else: hi=mid
        trial=(lo+hi)/2
        fa=after(trial)
    else:
        trial=fj;fa=f.copy()
    if reverse: f=f[::-1];fa=fa[::-1]
    base=(x,ds,u[:,0],(z[:-1]+z[1:])/2,(y[:-1]+y[1:])/2,f,fa)
    if not spatial:return base
    return base+({"u":u,"theor":theor[::-1] if reverse else theor,"count":count[::-1] if reverse else count,
                  "reverse":reverse,"trial":trial,"fj":fj,"z":z,"y":y},)


def solve(project, model, schedule, cfg, *, cells=120, steps=120, spatial=False):
    """Return unapproved final-age estimate and force/stress reconciliation.

    Single representative concrete age, prismatic uncracked section, all
    tendons jacked in ordered simultaneous groups at one campaign age,
    group jack targets maintained through joint lock-off; independent
    anchorage set, self weight released following jacking, one subsequent
    uniform permanent-load event. Spatial
    compatibility for free-sliding unbonded steel; no locked-deviator model,
    staged supports, or nonlinear sectional analysis.
    """
    if cfg.get("input_policy"):
        from core.segmental_inputs import linked_inputs, POLICY
        if cfg["input_policy"] != POLICY:
            raise ValueError("Unsupported linked input policy; recalculate.")
        current = linked_inputs(project)
        if cfg.get("source_trace") != current:
            raise ValueError("Linked source inputs changed; refresh Section 4.6.")
        for field in ("jack_age_days","final_age_days","self_weight_kn_m","vs_in","relaxation_70_pct","relaxation_80_pct"):
            if not math.isclose(float(cfg[field]),float(current[field]),rel_tol=1e-12,abs_tol=1e-12):
                raise ValueError(f"Linked field {field} does not match source.")
        if not (cfg.get("advanced_override") and cfg.get("use_custom_sdl")) and cfg["sdl_kn_m"] != current["sdl_kn_m"]:
            raise ValueError("SDL must match the adopted source.")
        if not (cfg.get("advanced_override") and cfg.get("use_measured_eci")) and cfg["eci_mpa"] != current["modulus"]["value_mpa"]:
            raise ValueError("Eci must match the linked code estimate.")
        if cfg.get("advanced_override") and not str(cfg.get("override_note","")).strip():
            raise ValueError("Document advanced overrides.")
        if not cfg.get("advanced_override") and (cfg.get("creep_multiplier"),cfg.get("shrink_multiplier"),cfg.get("deviator_allowance_rad")) != (1.,1.,.04):
            raise ValueError("Undocumented coefficient overrides.")
    rows, errors=validate_schedule(model,schedule,project)
    L, span_errors=source_span(project,model); errors+=span_errors
    if errors: raise ValueError(" ".join(errors))
    if not model.get("valid") or model.get("active_bridge_object") != project["project"]["bridge_object"]:
        raise ValueError("Adopted tendon source does not match current span.")
    if "External" not in project["project"]["tendon_system"]:
        raise ValueError("Only external / unbonded tendons are supported.")
    m=project["materials"]; sec=project["section"]; ps=project["prestress"]
    A=_finite(sec["Ac_m2"],"area",1e-6); I=_finite(sec["I33_m4"],"I33",1e-6)
    Iy=_finite(sec["I22_m4"],"I22",1e-6); yt=_finite(sec["yt_from_top_m"],"centroid",0)
    Ep=_finite(m["Ep_mpa"],"Ep",1.); Eci=_finite(cfg["eci_mpa"],"Eci",1.)
    fpu=_finite(m["fpu_mpa"],"fpu",1.); fpy=_finite(m["fpy_mpa"],"fpy",1.,fpu)
    age=_finite(cfg["jack_age_days"],"jacking age",.1)
    cure=_finite(cfg["curing_age_days"],"end of curing",0,age)
    end=_finite(cfg["final_age_days"],"final age",age+.001)
    sdl_age=_finite(cfg["sdl_age_days"],"SDL age",age,end)
    qsw=_finite(cfg["self_weight_kn_m"],"released self weight",0)
    qsdl=_finite(cfg["sdl_kn_m"],"permanent SDL",0)
    mu=_finite(ps["mu_external"],"friction coefficient",0,1)
    k=_finite(ps["wobble_external_per_m"],"wobble coefficient",0,.1)
    da=_finite(ps["anchor_set_mm"],"seating",0)
    angle=_finite(cfg["deviator_allowance_rad"],"deviator allowance",0,.3)
    creep,shrink=material_functions(m["fci_mpa"],ps["RH_percent"],cfg["vs_in"],cure,
                     _finite(cfg["creep_multiplier"],"creep calibration factor",.01,10),
                     _finite(cfg["shrink_multiplier"],"shrinkage calibration factor",.01,10))
    r70=_finite(cfg["relaxation_70_pct"],"1000h relaxation at 70%",0,30)/100
    r80=_finite(cfg["relaxation_80_pct"],"1000h relaxation at 80%",0,30)/100
    if r80<r70: raise ValueError("Relaxation at 80% must not be less than at 70%.")
    by={r["Tendon"]:r for r in rows}
    ts=sorted(model["tendons"],key=lambda t:(int(float(by[t["tendon"]]["Sequence"])),t["tendon"]))
    n=len(ts)
    stage_ids=np.array([int(float(by[t["tendon"]]["Sequence"])) for t in ts])
    aps=np.array([by[t["tendon"]]["CSI Aps (mm²)"] for t in ts])
    pj=np.array([by[t["tendon"]]["CSI Pj (kN)"] for t in ts])
    fj=pj*1000/aps
    if np.any(fj>=fpy): raise ValueError("Imported jack stress reaches material yield; review source.")
    breaks=[float(r["x_m"]) for t in ts for p in ("vertical_profile","horizontal_profile") for r in t[p]]
    edges=np.unique(np.round(np.r_[np.linspace(0,L,cells+1),breaks],9))
    paths=[_path(t,edges,L,mu,k,da,Ep,fj[i],angle,spatial=spatial) for i,t in enumerate(ts)]
    x=paths[0][0]
    ds=np.array([p[1] for p in paths]); cos=np.array([p[2] for p in paths])
    ecc=np.array([p[3]-yt for p in paths]); side=np.array([p[4] for p in paths])
    f=np.array([p[5] for p in paths]); fa=np.array([p[6] for p in paths])
    # Compute stress at each tendon due to all prestress resultants (MPa).
    # Gross, centered principal axes. Effective longitudinal force = F cos.
    B=(1/A+ecc[:,None,:]*ecc[None,:,:]/I+side[:,None,:]*side[None,:,:]/Iy)
    B*=aps[None,:,None]*cos[None,:,:]/1e6
    def field(stress): return np.einsum("ijx,jx->ix",B,stress)
    def avg(stress): return (stress*ds).sum(axis=1)/ds.sum(axis=1)
    # Chord elongation projected onto longitudinal strain, integrated along path.
    w=ds*cos**2/ds.sum(axis=1,keepdims=True)
    H=np.einsum("ix,ijx->ij",w,B)/Eci
    avgstrain=lambda v:np.sum(w*v,axis=1)
    def dead(q): return -q*x*(L-x)/2/1000*ecc/I
    stress=np.zeros_like(fa); losses={c:np.zeros(n) for c in COMPONENTS}
    losses["friction"]=fj-avg(f); losses["anchorage"]=avg(f-fa)
    stage_trace=[]
    # Apply the entire target profile of each simultaneous group together.
    # Only previously locked tendons participate in the compatibility solve.
    # Members of the active group are held at their target during jacking;
    # they lock together after independent anchorage draw-in. No artificial
    # L-before-R loss is assigned within an ideal simultaneous group.
    for stage in np.unique(stage_ids):
        active=np.flatnonzero(stage_ids==stage)
        previous=np.flatnonzero(stage_ids<stage)
        increment=np.zeros_like(stress);increment[active]=fa[active]
        if len(previous):
            d=np.linalg.solve(np.eye(len(previous))+Ep*H[np.ix_(previous,previous)],
                              -Ep*avgstrain(field(increment))[previous]/Eci)
            stress[previous]+=d[:,None];losses["elastic"][previous]-=d
        stress[active]=fa[active]
        stage_trace.append({"Stage":int(stage),"Tendons":", ".join(ts[i]["tendon"] for i in active),
                            "Count":len(active),"Pj group (kN)":float(pj[active].sum()),
                            "Previously locked":len(previous),
                            "Locked force after stage (kN)":float(np.dot(aps,avg(stress))/1000)})
    jacking_es=losses["elastic"].copy()
    if np.min(stress)<=0 or not np.isfinite(stress).all():
        raise ValueError("Tendon slack/nonfinite stress after grouped jacking: model outside scope.")
    matrix=np.eye(n)+Ep*H
    # self weight engagement at release, subsequent SDL at entered age.
    d=np.linalg.solve(matrix,-Ep*avgstrain(dead(qsw))/Eci)
    stress+=d[:,None]; losses["elastic"]-=d
    release_avg=avg(stress).copy()  # post-jacking, post-self-weight release, before SDL
    release_pe=aps*release_avg/1000
    applied=dead(qsw)
    if sdl_age==age:
        d=np.linalg.solve(matrix,-Ep*avgstrain(dead(qsdl))/Eci)
        stress+=d[:,None];losses["elastic"]-=d;applied+=dead(qsdl)
    prev=age; field_prev=field(stress)+applied
    history=[(age,field_prev.copy())]
    # 1000-hour manufacturer reference, log-time approximation. Explicit scope:
    # not the AASHTO nonsegmental lump-sum R1/R2 formula.
    relax_time=lambda t:math.log1p(max(t-age,0)*24)/math.log1p(1000)
    grid=np.unique(np.r_[age+np.geomspace(min(.01,(end-age)/100),end-age,steps),sdl_age,end])
    trace=[{"age_days":age,"fpe_avg_mpa":float(np.dot(avg(stress),aps)/aps.sum()),"loss_pct":float(100*(1-np.dot(avg(stress),aps)/1000/pj.sum()))}]
    for now in grid:
        if now<=prev+1e-10: continue
        cr=np.zeros_like(stress)
        for event,delta in history:
            cr+=delta*(creep(now,event)-creep(prev,event))/Eci
        sh=shrink(now)-shrink(prev)
        # Stress-level interpolation of product reference losses. Below 70%,
        # proportional interpolation to zero at 0.55 fpy. Above 80%, block.
        fa_avg=avg(stress); ratio=fa_avg/fpu
        if np.any(ratio>.800001): raise ValueError("Relaxation model exceeds 80% fpu.")
        threshold=.55*fpy/fpu
        relfrac=np.where(ratio<=.7,r70*np.clip((ratio-threshold)/(.7-threshold),0,1),
                         r70+(r80-r70)*(ratio-.7)/.1)
        free_rel=fa_avg*relfrac*(relax_time(now)-relax_time(prev))
        changes={"creep":np.linalg.solve(matrix,-Ep*avgstrain(cr)),
                 "shrinkage":np.linalg.solve(matrix,-Ep*sh*w.sum(axis=1)),
                 "relaxation":np.linalg.solve(matrix,-free_rel)}
        if sdl_age>prev and abs(now-sdl_age)<1e-8:
            changes["elastic"]=np.linalg.solve(matrix,-Ep*avgstrain(dead(qsdl))/Eci)
            applied+=dead(qsdl)
        for comp,d in changes.items():
            stress+=d[:,None];losses[comp]-=d
        if np.min(stress)<=0 or not np.isfinite(stress).all(): raise ValueError("Tendon slack/nonfinite state: model outside scope.")
        field_now=field(stress)+applied
        history.append((now,field_now-field_prev)); field_prev=field_now;prev=now
        trace.append({"age_days":float(now),"fpe_avg_mpa":float(np.dot(avg(stress),aps)/aps.sum()),"loss_pct":float(100*(1-np.dot(avg(stress),aps)/1000/pj.sum()))})
    mean=avg(stress); pe=aps*mean/1000; total_pj=float(pj.sum()); total_pe=float(pe.sum())
    if not np.allclose(fj-mean,sum(losses.values()),atol=1e-6): raise ValueError("Stress-loss reconciliation failed.")
    output=[]
    for i,t in enumerate(ts):
        output.append({"Tendon":t["tendon"],"Jack stage":int(stage_ids[i]),"Aps (mm²)":float(aps[i]),"Pj (kN)":float(pj[i]),
           "Jacking ES (MPa)":float(jacking_es[i]),
           "fpj (MPa)":float(fj[i]),**{c+" (MPa)":float(losses[c][i]) for c in COMPONENTS},
           "fpe release avg (MPa)":float(release_avg[i]),"Pe release (kN)":float(release_pe[i]),
           "fpe avg (MPa)":float(mean[i]),"fpe min (MPa)":float(stress[i].min()),"Pe (kN)":float(pe[i]),
           "Final loss (%)":float(100*(1-pe[i]/pj[i]))})
    result={"revision":REVISION,"span_m":L,"pj_kn":total_pj,"pe_kn":total_pe,
            "release_pe_kn":float(release_pe.sum()),
            "release_fpe_mpa":float(np.dot(aps,release_avg)/aps.sum()),
            "release_loss_pct":100*(1-float(release_pe.sum())/total_pj),
            "fpe_mpa":float(np.dot(aps,mean)/aps.sum()),"loss_pct":100*(1-total_pe/total_pj),
            "fpj_mpa":float(total_pj*1000/aps.sum()),"tendons":output,"history":trace,
            "jacking_stages":stage_trace,
            "jacking_es_avg_mpa":float(np.dot(aps,jacking_es)/aps.sum()),
            "components":{c:float(np.dot(aps,v)/aps.sum()) for c,v in losses.items()},
            "review_only":True,"steps":len(trace)-1,
            "fcgp_transfer_avg_mpa":float(np.dot(aps,avg(history[0][1]))/aps.sum())}

    if spatial:
        shift=stress-fa
        if not np.allclose(shift,shift[:,:1],rtol=1e-10,atol=1e-7):
            raise ValueError("Local effective stress does not obey the adopted compatibility model.")
        result["spatial"]={"edges":edges,"paths":{t["tendon"]:{**paths[i][7],"ds":ds[i],
            "shift":float(shift[i,0]),"aps":float(aps[i])} for i,t in enumerate(ts)},
            "k":k,"allowance":mu*angle}
    return result


def input_fingerprint(project,model,schedule,cfg):
    """Physical loss input identity; refreshed force workbooks are not solver inputs.

    Recheck source_span separately every time a saved result is consumed.
    """
    payload={"revision":REVISION,"project":project["project"],"materials":project["materials"],
             "section":{k:project["section"].get(k) for k in ("Ac_m2","I33_m4","I22_m4","yt_from_top_m")},
             "loss_inputs":{k:project["prestress"].get(k) for k in ("mu_external","wobble_external_per_m","anchor_set_mm","RH_percent")},
             "model":model.get("model_fingerprint"),"schedule":schedule,"config":cfg}
    # Live source fields must invalidate a formerly saved result even when its
    # previously resolved config remains unchanged (including the other pages).
    if cfg.get("input_policy"):
        p = project.get("prestress", {})
        sec = project.get("section", {})
        lc = project.get("load_components", {})
        payload["linked_sources"] = {
            "construction_and_drying": {k:p.get(k) for k in ("segment_age_at_transport_days","span_assembly_duration_days","tf_days","crsh_construction_method","crsh_time_step_age_source","crsh_drying_perimeter_basis","u_outer_m","u_inner_m")},
            "coordinate_rows": sec.get("coordinate_rows"),
            "track": project.get("bridge_model",{}).get("number_of_tracks"),
            "sdl": {k:lc.get(k) for k in ("design_sdl_single_kn_m","design_sdl_double_kn_m","sdl_components")},
        }
    return hashlib.sha256(json.dumps(payload,sort_keys=True,default=str).encode()).hexdigest()
