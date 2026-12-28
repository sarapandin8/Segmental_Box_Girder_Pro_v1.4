"""Derived concrete-only ULS actions; never overwrite the raw Section 5 import.

Restricted straight, aligned, symmetric external PT route. AASHTO LRFD 2020
5.12.5.3.8b: primary effective prestress shear at load factor 1.0.
A deterministic offset may be added to individual scalar Min/Max bounds,
not to absolute envelope magnitudes. User must verify actual source basis.
"""
from copy import deepcopy
from bisect import bisect_left, bisect_right
from math import exp, isclose, isfinite
from hashlib import sha256
import json
import numpy as np

ROUTE = "shared_secondary"
LABEL = "Section 5 ULS + primary effective PT (derived)"
BASIS = ("Section 5 ULS: external loads + secondary PT only; primary PT excluded. "
         "Add signed primary actions at factor 1.0 from current Section 4 local final Pe. "
         "SLS already includes total prestress and is not adjusted.")
CONFIRM = ("I verified Section 5 ULS contains external + secondary prestress ONLY (no primary), "
           "all relevant strength cases, a straight aligned bridge, local 2 up / P tension positive / "
           "positive M3 compresses top about the concrete centroid, same tendon layout, final effective force, "
           "and actual anchor/deviator locations; primary action credit is applicable to the reviewed scope.")
_CACHE={}

def _hash(v):
    return sha256(json.dumps(v,sort_keys=True,allow_nan=False,separators=(",",":")).encode()).hexdigest()

def actions_at(spatial,x,side,yt):
    """One-sided chord tangent, exact within-cell friction and seating law."""
    edges=spatial["edges"]
    if not isfinite(x) or x < edges[0]-1e-7 or x > edges[-1]+1e-7 or side not in ("Before","After"):
        raise ValueError("Cut is outside the adopted tendon path.")
    x=float(np.clip(x,edges[0],edges[-1]))
    # At a physical knot use the designated side. At endpoints use inside only.
    j=bisect_left(edges,x-1e-7)-1 if side=="Before" else bisect_right(edges,x+1e-7)-1
    j=max(0,min(len(edges)-2,j))
    delta=edges[j+1]-edges[j]
    t=float(np.clip((x-edges[j])/delta,0,1))
    out={k:0. for k in ("P","V2","V3","T","M2","M3")}
    trace=[]
    for name,p in spatial["paths"].items():
        u=p["u"][j]; dx,dh,dd=map(float,u)
        theor=float(p["theor"][j])+spatial["k"]*(t-.5)*p["ds"][j]*(-1 if p["reverse"] else 1)
        fpe=min(p["fj"]*exp(-theor-spatial["allowance"]*p["count"][j]),p["trial"]*exp(theor))+p["shift"]
        if not isfinite(fpe) or fpe<=0:raise ValueError(f"{name}: nonpositive/nonfinite local effective stress.")
        pe=float(p["aps"]*fpe/1000)
        depth=float(p["z"][j]+t*(p["z"][j+1]-p["z"][j]))
        h=float(p["y"][j]+t*(p["y"][j+1]-p["y"][j]))
        # On positive-x face concrete force opposes tendon tension.
        p0=-pe*dx;v2=pe*dd;v3=-pe*dh
        vals=dict(P=p0,V2=v2,V3=v3,M3=p0*(depth-yt),M2=p0*h,T=(yt-depth)*v3-h*v2)
        for k,v in vals.items():out[k]+=v
        trace.append(dict(Tendon=name,Pe_kN=pe,fpe_MPa=float(fpe),direction_x=dx,direction_depth=dd,
                          direction_transverse=dh,depth_m=depth,offset_m=h,Primary_V2_kN=v2))
    # Strict numeric cancellation; do not ignore asymmetric PT forces.
    if any(abs(out[k])>1e-5 for k in ("V3","T","M2")):
        raise ValueError(f"Shared ULS unsupported: net lateral PT force/moment/torsion at x={x:.6f} m {side}; use separately verified dedicated source.")
    for k in ("V3","T","M2"):out[k]=0.
    return out,trace

def derive(project):
    from core.prestress_handoff import current_loss_result
    from core.segmental_loss import solve
    from core.uls_flexure_review import build_profiles
    from core.report_forces import force_stage_data,force_view_payload,_force_data
    raw=project.get("fea_results",{}).get("stage_imports",{}).get("uls",{})
    if not raw.get("records"):raise ValueError("Import ULS once in Section 5.1 (external + secondary PT only).")
    loss=current_loss_result(project)
    if loss is None:raise ValueError("Calculate current prestress losses in Section 4.1 using adopted Section 2.4 tendon layout.")
    p=project["project"]; sec=project["section"]; tl=project["tendon_layout"]; model=tl["adopted_model"]
    if "2020" not in p["design_code"] or "AASHTO" not in p["design_code"]:raise ValueError("AASHTO LRFD 2020 required.")
    key=_hash([ROUTE,raw,loss,sec])
    if key in _CACHE:return deepcopy(_CACHE[key])
    data=force_stage_data(raw,"uls",p["bridge_object"])
    L=float(loss["span_m"])
    if abs(data["keys"][0][0])>1e-7 or abs(data["keys"][-1][0]-L)>1e-7:
        raise ValueError("Section 5 ULS and adopted tendon lengths do not coincide; no station stretching.")
    build_profiles(model,L,float(sec["D_m"])*1000,float(project["materials"]["fpu_mpa"]))
    new=solve(project,model,tl["actual_strand_schedule"],project["prestress"]["segmental_time_step_inputs"],cells=160,steps=200,spatial=True)
    for name in ("pe_kn","fpe_mpa","loss_pct"):
        if not isclose(new[name],loss[name],rel_tol=1e-9,abs_tol=1e-6):
            raise ValueError("Reconstructed final tendon stress differs from current loss ledger; recalculate Section 4.1.")
    saved={r["Tendon"]:r for r in loss["tendons"]}
    for r in new["tendons"]:
        if any(not isclose(r[k],saved[r["Tendon"]][k],rel_tol=1e-9,abs_tol=1e-6) for k in ("Pe (kN)","fpe avg (MPa)","fpe min (MPa)")):
            raise ValueError("Local effective force reconstruction did not reconcile per tendon.")
    sp=new["spatial"];yt=float(sec["yt_from_top_m"])
    # Check both sides of every physical/solver knot, not merely the FEA cuts.
    for i,x in enumerate(sp["edges"]):
        for side in ("Before","After"):
            actions_at(sp,float(x),side,yt)
    primary={}; ledger=[];detail=[]
    for x,cut,side in data["keys"]:
        a,trace=actions_at(sp,x,side,yt)
        primary[cut]=a
        ledger.append({"Cut":cut,"Station (m)":x,"Side":side,**a,
                       "Sum Pe (kN)":sum(t["Pe_kN"] for t in trace)})
        detail.extend({"Cut":cut,"Station (m)":x,"Side":side,**t} for t in trace)
    records=[]
    for r in raw["records"]:
        a=primary[int(r["SectCutNum"])]
        records.append({**r,**{k:float(r[k])+a[k] for k in a},
                        **{"FEA_"+k:float(r[k]) for k in a},
                        **{"Primary_"+k:a[k] for k in a}})
    d=_force_data(records,data["keys"],data["bridge"])
    result=force_view_payload(raw,d)
    result.update(source_route=ROUTE,derived_fingerprint=key,primary_actions=ledger,
                  primary_tendon_trace=detail,force_basis=BASIS)
    # Raw SHA remains the Excel source identity, not the derived digest.
    _CACHE.clear();_CACHE[key]=deepcopy(result)
    return result
