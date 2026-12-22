"""Gross-section joint normal-stress screening, not a contact FE solution.

Calculate a conservative section stress range at every actual cut for each
case. No manual joint station list; no extrapolation across missing cuts;
independent envelope extrema may not be concurrent.
"""
from collections import defaultdict
from math import isfinite
from core.fea_results import stage_integrity_gates
from core.sls_stress_review import section_basis, _coefficient, _evaluate_group
from core.shear_torsion_audit import contact_corner_check


def contact_screen(project, payload, stage, config):
    """Only source-reviewed typical prismatic scope. Tension is positive."""
    if stage not in ("uls", "transfer", "service"):
        raise ValueError("Only ULS, transfer or final service stress screening is supported.")
    p=project["project"]
    if payload.get("stage")!=stage or payload.get("bridge_objects")!=[p["bridge_object"]]:
        raise ValueError(f"{stage}: validated matching Bridge Object Forces required.")
    bad=[g["Gate"] for g in stage_integrity_gates(payload,p["bridge_object"],span_m=float(p["span_m"]))
         if g["Gate severity"]=="BLOCKING" and g["Status"]!="READY"]
    if bad:
        raise ValueError(f"{stage} contact source blocked: "+", ".join(bad))
    rec=payload["records"]
    if any(r["BridgeObj"]!=p["bridge_object"] for r in rec):
        raise ValueError("Contact source bridge object mismatch.")
    if str(payload["units"].get("M2","")).upper()!="KN-M":
        raise ValueError("Contact review requires M2 in kN-m.")
    if config.get("contact_geometry_confirmed") is not True or not str(config.get("contact_geometry_reference","")).strip():
        raise ValueError("Confirm applicable net concrete polygon, moment datum/signs and full typical-joint scope.")
    if stage in ("transfer","service") and (config.get(stage+"_source_confirmed") is not True or not str(config.get(stage+"_reference","")).strip()):
        raise ValueError(f"Confirm the separate {stage} concrete-only force source and load cases.")
    m2,m3=config.get("contact_m2_sign"),config.get("contact_m3_sign")
    if isinstance(m2,bool) or isinstance(m3,bool) or m2 not in (-1,1) or m3 not in (-1,1):
        raise ValueError("Confirm both moment axis signs for joint stress.")
    keys=sorted({(float(r["Distance"]),int(r["SectCutNum"]),r["LocType"]) for r in rec})
    def val(name):
        try:x=float(config[name])
        except (ValueError,KeyError,TypeError):raise ValueError(f"Enter {name}.") from None
        if not isfinite(x):raise ValueError(f"Invalid {name}.")
        return x
    start,end=val("contact_start_m"),val("contact_end_m")
    reserve=val("contact_reserve_mpa")
    minimum=val(stage+"_min_mpa")
    maximum=val(stage+"_max_mpa")
    if not keys or not keys[0][0]<=start<end<=keys[-1][0]:
        raise ValueError(f"{stage}: contact interval outside actual imported cut extent.")
    if reserve<0 or minimum<=0 or maximum<=minimum:
        raise ValueError("Review nonnegative stress reserve, positive minimum compression and greater maximum compression limits.")
    # An engineer must establish the between-cut bound and applicability of
    # selected cuts. Refuse an interval that has no actual endpoint cut.
    tol=1e-6
    if not all(any(abs(k[0]-x)<=tol for k in keys) for x in (start,end)):
        raise ValueError(f"{stage}: select actual imported cut stations for both interval endpoints.")
    selected={k for k in keys if start-tol<=k[0]<=end+tol}
    if len({k[0] for k in selected})<2:
        raise ValueError("At least two distinct contact review stations required.")
    b=section_basis(project)
    verts=b["verts_mm"];coef=_coefficient(b,m2,m3)
    grouped=defaultdict(list)
    for r in rec:
        k=(float(r["Distance"]),int(r["SectCutNum"]),r["LocType"])
        if k in selected:grouped[(r["OutputCase"],*k)].append(r)
    cases=sorted({r["OutputCase"] for r in rec})
    if len(grouped)!=len(cases)*len(selected):
        raise ValueError("Incomplete contact case/cut coverage.")
    out=[]
    corner_count=0; max_delta=0.
    for (case,x,cut,side),rows in sorted(grouped.items()):
        lo,hi,ltr,htr,mode=_evaluate_group(rows,coef,verts)
        n,delta=contact_corner_check(rows,b,m2,m3,-hi,-lo)
        corner_count+=n;max_delta=max(max_delta,delta)
        out.append({"case":case,"x_m":x,"cut":cut,"side":side,"mode":mode,
                    "compression_min_mpa":-hi,"compression_max_mpa":-lo,
                    "min_trace":htr,"max_trace":ltr})
    weakest=min(out,key=lambda r:r["compression_min_mpa"])
    strongest=max(out,key=lambda r:r["compression_max_mpa"])
    low=weakest["compression_min_mpa"]-reserve
    high=strongest["compression_max_mpa"]+reserve
    if not all(isfinite(x) for x in (low,high)):
        raise ValueError("Nonfinite contact stress range.")
    percut=[]
    for x,cut,side in sorted(selected):
        rows=[r for r in out if (r["x_m"],r["cut"],r["side"])==(x,cut,side)]
        percut.append({"x_m":x,"cut":cut,"side":side,
                       "min_mpa":min(r["compression_min_mpa"] for r in rows)-reserve,
                       "max_mpa":max(r["compression_max_mpa"] for r in rows)+reserve})
    return {"stage":stage,"filename":payload["filename"],"sha256":payload["sha256"],
            "start_m":start,"end_m":end,"included_cuts":len(selected),"total_cuts":len(keys),
            "cases":len(cases),"reserve_mpa":reserve,"required_min_mpa":minimum,
            "allowed_max_mpa":maximum,"min_mpa":low,"max_mpa":high,
            "screen_ok":low>=minimum and high<=maximum,"min_governing":weakest,
            "max_governing":strongest,"section":{k:b[k] for k in ("A_m2","I33_m4","I22_m4","Ixy_m4","cx_mm","cy_mm")},
            "numeric_audit":{"case_cut_checks":len(out),"vertex_corner_checks":corner_count,"max_difference_mpa":max_delta},
            "per_cut":percut,"case_summary":[{"case":case,
                "min_mpa":min(r["compression_min_mpa"] for r in out if r["case"]==case)-reserve,
                "max_mpa":max(r["compression_max_mpa"] for r in out if r["case"]==case)+reserve}
                for case in cases]}
