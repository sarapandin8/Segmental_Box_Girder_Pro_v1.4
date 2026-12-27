"""Review-level elastic normal stress from concrete-only bridge cut resultants.

No automatic code limit selection; no assumption that component envelope rows
are simultaneous. No use of the legacy BG40 stress fields or extra prestress
addition to the FEA force. Prismatic gross-section review at confirmed cuts.
"""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import json
import math
import numpy as np
from core.section_geometry import calculate_section_properties, section_loop_polygons, normalize_coordinate_rows
from core.tendon_adoption import tendon_model_fingerprint
from core.fea_results import stage_integrity_gates, station_identity, SOURCE_STATE_SINGLE, SOURCE_STATE_COMPONENT_ENVELOPE

from core.serviceability_audit import stress_audit, criteria_governing

POLICY="SLS-ELASTIC-AUDIT-2"
STAGES=("transfer","service")
COMPONENTS=("P","M2","M3")

def _hash(x):
    return sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()).hexdigest()

def _finite(x,name):
    if isinstance(x,bool): raise ValueError(f"Invalid {name}.")
    try: v=float(x)
    except (ValueError,TypeError): raise ValueError(f"Enter numeric {name}.") from None
    if not math.isfinite(v): raise ValueError(f"Invalid {name}.")
    return v

def review_sources(project):
    active=project["project"]["bridge_object"]
    src=project.get("fea_results",{}).get("stage_imports",{})
    for stage in STAGES:
        p=src.get(stage)
        gates=stage_integrity_gates(p,active)
        if any(r["Status"]!="READY" for r in gates):
            raise ValueError(f"{stage}: import and reconcile current Bridge Object Forces.")
        if p.get("stage")!=stage or p.get("bridge_objects")!=[active]:
            raise ValueError(f"{stage}: active bridge or stage mismatch.")
        if str(p.get("units",{}).get("M2","")).upper()!="KN-M":
            raise ValueError(f"{stage}: M2 is required in kN-m; re-import original workbook.")
        if any(r["BridgeObj"]!=active or not math.isfinite(float(r.get("M2",float("nan")))) for r in p["records"]):
            raise ValueError(f"{stage}: missing M2 or conflicting active bridge.")
    ta,sa=(station_identity(src[s]["records"]) for s in STAGES)
    if ta!=sa or not ta: raise ValueError("Transfer and service section-cut identities differ.")
    x=[k[1] for k in ta]
    if abs(min(x))>1e-6 or max(x)<=0: raise ValueError("Invalid imported station reference.")
    return src,float(max(x)),len(ta)

def section_basis(project):
    s=project["section"]
    coords=normalize_coordinate_rows(s.get("coordinate_rows",[]),coordinate_unit="mm")
    p=calculate_section_properties(coords)
    if not p["valid"]: raise ValueError("Calculate and adopt valid Section 2.3 geometry.")
    # A single outer with one or more disjoint interior holes; reject warnings
    # other than repeated consecutive export vertices. Geometry reviewed separately.
    if any("consecutive duplicate" not in w for w in p["warnings"]):
        raise ValueError("Resolve section polygon warnings before stress review.")
    poly=section_loop_polygons(coords)
    if len(poly["outer"])!=1 or any(x["loop_type"]=="unknown" for x in coords.to_dict("records")):
        raise ValueError("One known outer concrete polygon is required.")
    mapping={"Ac_m2":"A_m2","I33_m4":"I33_m4","I22_m4":"I22_m4","S_top_m3":"S_top_m3",
             "S_bottom_m3":"S_bottom_m3","xcg_from_left_m":"xcg_from_left_m","ycg_from_bottom_m":"ycg_from_bottom_m",
             "yt_from_top_m":"yt_from_top_m","B_m":"width_m","D_m":"depth_m"}
    if any(not math.isclose(_finite(s.get(k),k),p[v],rel_tol=1e-5,abs_tol=1e-7) for k,v in mapping.items()):
        raise ValueError("Adopted section values do not reconcile with current polygon; re-adopt Section 2.3.")
    a,ix,iy,ixy=p["A_m2"],p["I33_m4"],p["I22_m4"],p["Ixy_m4"]
    if min(a,ix,iy)<=0 or ix*iy-ixy**2<=0:raise ValueError("Invalid centroidal inertia matrix.")
    verts=np.unique(np.asarray(poly["outer"][0],float),axis=0)
    return {"A_m2":a,"I33_m4":ix,"I22_m4":iy,"Ixy_m4":ixy,"cx_mm":p["cx_mm"],"cy_mm":p["cy_mm"],
            "verts_mm":verts.tolist(),"S_top_m3":p["S_top_m3"],"S_bottom_m3":p["S_bottom_m3"]}

def case_limits_template(project):
    src,L,_=review_sources(project)
    return [{"Stage":stage,"Case":case,"Compression limit (MPa)":None,"Tension limit (MPa)":None,"Limit reference":""}
            for stage in STAGES for case in sorted({r["OutputCase"] for r in src[stage]["records"]})]

def source_fingerprint(project):
    src,L,_=review_sources(project)
    # Include the actual normalized records, not merely their original workbook hash.
    # Derived display caches are refreshed on load/report navigation even without
    # changing engineering inputs. Hash their underlying inputs, not the caches.
    ps={k:v for k,v in project.get("prestress",{}).items() if k not in {"crsh_Ac_m2","u_total_m","V_over_S_m","V_over_S_mm","V_over_S_in","h0_m","h0_in"}}
    lc={k:v for k,v in project.get("load_components",{}).items() if k not in {"wind_vb_m_s","wind_c_ws","wind_c_ws_wl"}}
    tl=project.get("tendon_layout",{})
    scope={"project":project["project"],"criteria":project.get("criteria"),"materials":project["materials"],
           "section":project["section"],"tendon":tendon_model_fingerprint(tl.get("adopted_model")), "schedule":tl.get("actual_strand_schedule"),
           "prestress":ps,"loads":project.get("loads"),"rail_loads":project.get("rail_loads"),
           "load_components":lc,
           "sources":{s:{k:src[s][k] for k in ("sha256","units","records")} for s in STAGES}}
    return _hash(scope)

CODE_PRESETS={
    "transfer":("Not checked","Temporary — 0.65 fci"),
    "service":("Not checked","Permanent only — 0.45 fc","Permanent + transient — 0.60 phi_w fc","Strict combined screen — min(0.45, 0.60 phi_w) fc"),
}

def wall_reduction(slenderness):
    value=_finite(slenderness,"governing wall slenderness Xu/t")
    if not 0<value<=35:raise ValueError("Wall slenderness must be >0 and ≤35 for the approximate Article 5.6.4.7.2c route.")
    return 1.0 if value<=15 else 1-.025*(value-15) if value<=25 else .75

def code_preset_limits(project, choices, slenderness, normal_weight):
    """Explicitly mapped conservative longitudinal normal-stress screening.
    No project specification, joint/reinforcement, load-case or plate design approval.
    """
    if normal_weight is not True:raise ValueError("Confirm normal-weight concrete for these AASHTO 2020 presets.")
    code=str(project["project"].get("design_code",""))
    if "AASHTO" not in code or "2020" not in code:raise ValueError("AASHTO LRFD 2020 design basis is required for the presets.")
    m=project["materials"];fc=_finite(m["fc_mpa"],"fc");fci=_finite(m["fci_mpa"],"fci")
    if not 0<fc<=15*6.894757293 or not 0<fci<=fc:raise ValueError("Preset strength range: normal weight, 0 < fci ≤ fc ≤ 15 ksi.")
    templates=case_limits_template(project);expected={(r["Stage"],r["Case"]) for r in templates}
    selected={}
    for r in choices:
        k=(r["Stage"],r["Case"])
        if k in selected or k not in expected or r["Rule"] not in CODE_PRESETS[k[0]]:raise ValueError("Invalid or duplicate AASHTO preset case mapping.")
        selected[k]=r["Rule"]
    if set(selected)!=expected:raise ValueError("Map every imported case to an explicit preset or Not checked.")
    phi=wall_reduction(slenderness)
    for r in templates:
        rule=selected[(r["Stage"],r["Case"])]
        if rule=="Not checked":continue
        if r["Stage"]=="transfer":
            c=.65*fci;ref=f"AASHTO 2020 5.9.2.3.1a: 0.65 × {fci:g}"
        elif rule.startswith("Permanent only"):
            c=.45*fc;ref=f"AASHTO 2020 Table 5.9.2.3.2a-1: 0.45 × {fc:g}, permanent only"
        elif rule.startswith("Permanent +"):
            c=.60*phi*fc;ref=f"AASHTO 2020 Table 5.9.2.3.2a-1: 0.60 × phi_w {phi:.3f} × {fc:g}, Service I transient"
        else:
            c=min(.45,.60*phi)*fc;ref=f"Conservative screen (not a prescribed load combination): min(0.45, 0.60 × {phi:.3f}) × {fc:g}; AASHTO 2020 Table 5.9.2.3.2a-1"
        ref+="; zero tension adopted across section as conservative screening, not verification of joint category or Service III"
        r.update({"Compression limit (MPa)":c,"Tension limit (MPa)":0.,"Limit reference":ref})
    return templates

def _limits(config, expected):
    raw=config.get("limits")
    if not isinstance(raw,list):raise ValueError("Supply one limit entry for every imported case.")
    lookup={}
    for r in raw:
        key=(r["Stage"],r["Case"])
        if key in lookup:raise ValueError("Duplicate limit entry.")
        c,t=r.get("Compression limit (MPa)"),r.get("Tension limit (MPa)")
        ref=str(r.get("Limit reference","") or "").strip()
        # All three blank is an explicit not-checked state; partial inputs reject.
        if c is None and t is None and not ref: lookup[key]=None;continue
        c,t=_finite(c,"compression limit"),_finite(t,"tension limit")
        if c<=0 or t<0 or not ref:raise ValueError(f"{key}: positive compression limit, nonnegative tension limit and actual clause/reference required.")
        lookup[key]=(c,t,ref)
    if set(lookup)!=expected:raise ValueError("Limit case map must match every current imported transfer/service case exactly.")
    return lookup

def _coefficient(basis,m2_sign,m3_sign):
    a=basis["A_m2"];ix=basis["I33_m4"];iy=basis["I22_m4"];ixy=basis["Ixy_m4"]
    xy=(np.array(basis["verts_mm"])-[basis["cx_mm"],basis["cy_mm"]])/1000
    # ∫sigma*x dA = sign2*M2; ∫sigma*y dA = sign3*M3.
    coeff=np.column_stack((np.ones(len(xy))/a,xy@np.linalg.solve([[iy,ixy],[ixy,ix]],np.diag([m2_sign,m3_sign]))))/1000
    return coeff

def _evaluate_group(rows,coeff,verts):
    steps={r["StepType"]:r for r in rows}
    if len(steps)!=len(rows):raise ValueError("Duplicate stress source step.")
    if set(steps)=={""} and rows[0]["SourceState"]==SOURCE_STATE_SINGLE:
        lo=hi=np.array([_finite(rows[0][c],c) for c in COMPONENTS]);lowrow=highrow=rows[0]["SourceRow"]
        mode="SINGLE STATE"
    elif set(steps)=={"Min","Max"} and all(r["SourceState"]==SOURCE_STATE_COMPONENT_ENVELOPE for r in rows):
        lo=np.array([_finite(steps["Min"][c],c) for c in COMPONENTS]);hi=np.array([_finite(steps["Max"][c],c) for c in COMPONENTS])
        if np.any(lo>hi):raise ValueError("Envelope contains inverted component limits.")
        lowrow=steps["Min"]["SourceRow"];highrow=steps["Max"]["SourceRow"]
        mode="INDEPENDENT COMPONENT BOUND"
    else:raise ValueError("Inconsistent single-state / Max-Min source.")
    # Each coefficient selects its own extremal component; no claim of coincidence.
    fmin=np.where(coeff>=0,lo,hi); fmax=np.where(coeff>=0,hi,lo)
    vmin=np.sum(coeff*fmin,axis=1); vmax=np.sum(coeff*fmax,axis=1)
    i=int(vmin.argmin());j=int(vmax.argmax())
    def trace(i,vec):
        values=vec[i]
        return {"x_mm":verts[i][0],"y_mm":verts[i][1],
                "components":{c:float(v) for c,v in zip(COMPONENTS,values)},
                "coefficients_mpa":{c:float(v) for c,v in zip(COMPONENTS,coeff[i])},
                "source_rows":{c:int(lowrow if v==l else highrow) for c,v,l in zip(COMPONENTS,values,lo)}}
    return float(vmin[i]),float(vmax[j]),trace(i,fmin),trace(j,fmax),mode

def evaluate(project,config):
    if config.get("confirmed") is not True or not all(isinstance(config.get(k),str) and config[k].strip() for k in ("run_reference","pt_basis","geometry_reference")):
        raise ValueError("Confirm concrete-only complete combinations, current analysis/PT basis, and geometry applicability.")
    src,L,totalcuts=review_sources(project); basis=section_basis(project)
    if config.get("auto_inputs") is not None:
        from core.design_autofill import common_proposal
        inputs=config["auto_inputs"];p=common_proposal(project,[src["transfer"],src["service"]])
        if inputs.get("model_hash")!=p["model_hash"]:
            raise ValueError("Section 2 model description changed; reconfirm SLS assumptions.")
        if inputs.get("run_mode") in ("recorded_handoff","workbook_only"):
            if inputs["run_mode"]!=p["run"]["mode"] or config["run_reference"]!=p["run"]["reference"]:
                raise ValueError("Linked analysis reference changed; reconfirm SLS sources.")
        elif inputs.get("run_mode")!="manual":raise ValueError("Invalid SLS run reference route.")
    a,b=_finite(config.get("start_m"),"start"),_finite(config.get("end_m"),"end")
    if not 0<=a<b<=L+1e-8:raise ValueError("Review interval must be within the imported extent.")
    m2,m3=config.get("m2_sign"),config.get("m3_sign")
    if type(m2) is not int or type(m3) is not int or m2 not in (-1,1) or m3 not in (-1,1):raise ValueError("Confirm both moment axis signs.")
    coeff=_coefficient(basis,m2,m3);verts=basis["verts_mm"]
    ys=np.array(verts)[:,1]; faces={name:np.flatnonzero(np.isclose(ys,y,atol=1e-6,rtol=0)) for name,y in (("Top",ys.max()),("Bottom",ys.min()))}
    expected={(s,r["OutputCase"]) for s in STAGES for r in src[s]["records"]}
    mode=config.get("limit_mode","manual")
    if mode=="aashto_screen":
        limits=_limits({"limits":code_preset_limits(project,config.get("preset_choices",[]),config.get("wall_slenderness"),config.get("normal_weight"))},expected)
    elif mode=="manual":limits=_limits(config,expected)
    else:raise ValueError("Unknown stress limit mode.")
    out=[]; summaries=[]; included=set(); audits=[]
    for stage in STAGES:
        groups=defaultdict(list)
        for r in src[stage]["records"]:
            x=float(r["Distance"])
            if a-1e-8<=x<=b+1e-8:
                key=(r["OutputCase"],int(r["SectCutNum"]),x,r["LocType"])
                groups[key].append(r)
        for (case,cut,x,side),rows in sorted(groups.items()):
            included.add((cut,x,side))
            lo,hi,trlo,trhi,mode=_evaluate_group(rows,coeff,verts)
            face_ranges={}
            for name,idx in faces.items():
                flo,fhi,*_=_evaluate_group(rows,coeff[idx],[verts[i] for i in idx])
                face_ranges.update({f"{name} min (MPa)":flo,f"{name} max (MPa)":fhi})
            limit=limits[(stage,case)]
            c,t,ref=limit if limit else (None,None,"Not set")
            violation=limit is not None and (lo < -c-1e-9 or hi>t+1e-9)
            status=("LIMIT NOT SET" if not limit else ("BOUND EXCEEDS — REVIEW" if mode!="SINGLE STATE" else "STRESS EXCEEDS LIMIT") if violation else "WITHIN ENTERED LIMITS")
            out.append({"Stage":stage,"Case":case,"Cut":cut,"Station (m)":x,"Side":side,
                        "Stress min (MPa)":lo,"Stress max (MPa)":hi,"Source mode":mode,"Compression limit (MPa)":c,
                        "Tension limit (MPa)":t,"Limit reference":ref,"Status":status,"min_trace":trlo,"max_trace":trhi,**face_ranges,
                        "Compression D/C":max(0.,-lo)/c if c is not None else None,
                        "Tension D/C":max(0.,hi)/t if t is not None and t>0 else None,
                        "Zero tension excess (MPa)":max(0.,hi) if t==0 else None})
            if any(v is not None and not math.isfinite(v) for v in (out[-1]["Compression D/C"],out[-1]["Tension D/C"])):
                raise ValueError("Non-finite utilization; confirm realistic stress limits.")
            audits.append(stress_audit(rows,basis,m2,m3,out[-1]))
    if len(included)<2:raise ValueError("Select at least two actual section cuts within the confirmed interval.")
    grouped=defaultdict(list)
    for r in out:grouped[(r["Stage"],r["Case"])].append(r)
    if set(grouped)!=expected:raise ValueError("Incomplete selected case coverage.")
    for (stage,case),rows in sorted(grouped.items()):
        lo=min(rows,key=lambda r:r["Stress min (MPa)"]);hi=max(rows,key=lambda r:r["Stress max (MPa)"])
        statuses=set(r["Status"] for r in rows)
        status=next(s for s in ("LIMIT NOT SET","STRESS EXCEEDS LIMIT","BOUND EXCEEDS — REVIEW","WITHIN ENTERED LIMITS") if s in statuses)
        summaries.append({"Stage":stage,"Case":case,"Cuts":len(rows),"Source mode":lo["Source mode"],"Min (MPa)":lo["Stress min (MPa)"],
                          "Min station (m)":lo["Station (m)"],"Max (MPa)":hi["Stress max (MPa)"],"Max station (m)":hi["Station (m)"],
                          "Compression limit (MPa)":lo["Compression limit (MPa)"],"Tension limit (MPa)":lo["Tension limit (MPa)"],
                          "Limit reference":lo["Limit reference"],"Status":status,
                          "Compression D/C":lo["Compression D/C"],"Tension D/C":hi["Tension D/C"],
                          "Zero tension excess (MPa)":hi["Zero tension excess (MPa)"],
                          "min_governing":lo,"max_governing":hi,
                          "face_summary":{f"{f} {kind} (MPa)":agg(r[f"{f} {kind} (MPa)"] for r in rows) for f in faces for kind,agg in (("min",min),("max",max))}})
    from core.principal_tension import evaluate as evaluate_principal
    principal=evaluate_principal(project,basis,src,out,config.get("principal_tension"))
    return {"policy":POLICY,"principal_tension":principal,"scope":"REVIEW ONLY — prismatic section cut normal stress; no design approval",
            "source_fingerprint":source_fingerprint(project),"config":deepcopy(config),"section":basis,"span_m":L,
            "included_cuts":len(included),"total_cuts":totalcuts,"rows":out,"summaries":summaries,
            "criteria_governing":criteria_governing(out),
            "numeric_audit":{"case_cut_checks":len(audits),"vertex_corner_checks":sum(z["vertex_corner_checks"] for z in audits),"max_abs_error_mpa":max(z["max_abs_error_mpa"] for z in audits)},
            
            "limitations":["No local diaphragm, segment joint contact, plate stress, warping, shear lag or time-dependent redistribution check.",
                           "Section-cut resultant normal stress only; no global design approval. Independent component bounds are not simultaneous states.",
                           "Top/bottom extreme-y results refer only to vertices at global maximum/minimum elevation, not entire slab surfaces; the full perimeter controls the section-cut criteria.",
                           "Limit selection, case mapping and model reference require engineer review; preset arithmetic does not establish code applicability or actual construction/model assumptions."]}

def save_review(project,config):
    r=evaluate(project,config)
    project["sls_elastic_review"]={"policy":POLICY,"config":deepcopy(config),"source_fingerprint":r["source_fingerprint"],
                                  "config_fingerprint":_hash(config)}
    return r

def confirmed_basis(project):
    """Fingerprint gate only; does not evaluate the saved configuration."""
    record=project.get("sls_elastic_review")
    if not record:return None,'NOT EVALUATED'
    try:
        if record["policy"]!=POLICY or record["config_fingerprint"]!=_hash(record["config"]) or record["source_fingerprint"]!=source_fingerprint(project):
            return None,'STALE — RECONFIRM SOURCES'
        return _hash(record),"CONFIRMED BASIS"
    except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError,IndexError):return None,'STALE / INVALID — REVIEW REQUIRED'


def current_review(project):
    token,state=confirmed_basis(project)
    if token is None:return None,state
    try:
        record=project.get("sls_elastic_review")
        r=evaluate(project,record["config"])
        return r,'SLS REVIEW CURRENT'
    except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError,IndexError):return None,'STALE / INVALID — REVIEW REQUIRED'
