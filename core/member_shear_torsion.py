"""Restricted B-region alternative segmental shear/torsion review.

AASHTO LRFD 2020 5.12.5.3.8a-e, 5.7.2.1/5/6/7. Not joint or
discontinuity-region resistance. No longitudinal PT credit for torsion.
"""
from collections import defaultdict
from copy import deepcopy
from math import isfinite,sqrt
from core.joint_envelope import digest, source_extrema, source
from core.uls_source_roles import validate_concrete_uls_role
from core.sls_stress_review import section_basis
from core.shear_torsion_audit import member_audit

VERSION=2
KSI=6.894757293168
CVC=.0632*sqrt(KSI)
CAP=.379*sqrt(KSI)
DIM=.474*sqrt(KSI)
MIN_AV=.0316*sqrt(KSI)
LIMITATIONS=[
 "AASHTO LRFD 2020 alternative segmental member procedure, Art. 5.12.5.3.8a-e. Only uniform symmetric single-cell B-regions where plane sections remain plane; no dry-joint or D-region acceptance.",
 "Use a dedicated concrete-only strength result source, verified primary effective prestress included exactly once at factor 1.0, correct sign and no unqualified beneficial Vp. The workbook cannot establish these settings itself.",
 "Checks V2 and T at each actual cut/case, with independent absolute bounds for component envelopes. No torsion threshold waiver or redistribution; excludes V3 capacity, transverse bending, fatigue, local bearing and joint/contact.",
 "d = 0.8 h is an intentional lower bound; geometry and effective net widths, shear-flow path, ducts/openings, fpc and symmetric direct shear allocation require independent confirmation.",
 "Al is additional perimeter steel required for torsion. No concurrent compression-zone reduction or excess tendon credit. Bar continuity, corner reinforcement, anchorage, transverse/local bending and Article 5.10 detailing require separate verification; do not count bars discontinuous across dry joints.",
 "Any comparison uses engineer-entered available reinforcement after other concurrent demands; it is not an automatic bar layout or final design acceptance."
]

def number(c,k,low=0.,high=None,*,positive=False):
    try:v=float(c[k])
    except (TypeError,ValueError,KeyError):raise ValueError("Enter "+k) from None
    if not isfinite(v) or v<low or (positive and v<=0) or (high is not None and v>high):
        raise ValueError("Invalid "+k)
    return v

def context(p):
    return digest({k:p.get(k) for k in ("project","materials","section","prestress","tendon_layout","criteria","loads","load_components","bridge_model","fea_results","joint_uls_source","dxf_geometry_reviews")})

def evaluate(project,c):
    choice=c.get("source","dedicated")
    validate_concrete_uls_role(project,choice)
    ex=source_extrema(project,choice);src=source(project,choice)
    if c.get("confirmed") is not True or not all(str(c.get(k,"")).strip() for k in ("run_reference","geometry_reference","resistance_reference","fpc_reference")):
        raise ValueError("Confirm concrete-only strength actions, approved member scope/geometry, resistance basis and unfactored fpc lower bound.")
    p=project["project"];m=project["materials"]
    if not ("AASHTO" in str(p.get("design_code","")) and "2020" in str(p.get("design_code",""))):
        raise ValueError("AASHTO LRFD 2020 required for this member route.")
    basis=section_basis(project); s=project["section"]
    fc=number(m,"fc_mpa",high=10*KSI,positive=True)
    fy=number(m,"fy_mpa",high=60*KSI,positive=True)
    # Restrict to normal weight steel ≤60 ksi; no extrapolation/strain-based higher grade.
    if c.get("normal_weight") is not True:raise ValueError("Normal-weight concrete required.")
    phi=number(c,"phi",high=.85,positive=True)
    fpc=number(c,"fpc_min_mpa",high=fc)
    h=1000*number(s,"D_m",positive=True)
    d=.8*h
    bv=number(c,"bv_total_mm",high=1000*float(s["B_m"]),positive=True)
    be=number(c,"be_min_mm",high=min(bv/2,h),positive=True)
    ao=1e6*number(c,"ao_min_m2",high=float(s["B_m"])*float(s["D_m"]),positive=True)
    ph=1000*number(c,"ph_max_m",positive=True)
    if ph*ph<4*3.141592653589793*ao:raise ValueError("Ao/ph do not satisfy the perimeter/area geometric bound.")
    dv=number(c,"dv_min_mm",high=h,positive=True)
    shortest=number(c,"shortest_dimension_mm",high=min(1000*float(s["B_m"]),h),positive=True)
    start,end=number(c,"start_m"),number(c,"end_m")
    stations=sorted({float(r["Distance"]) for r in src["records"]})
    if not (stations[0]<=start<end<=stations[-1]) or any(not any(abs(x-y)<1e-6 for x in stations) for y in (start,end)):
        raise ValueError("Use actual cut stations as both endpoints of the B-region review.")
    # 5.12.5.3.8c: concrete + transverse reinforcement, capped by concrete limit.
    k=min(2.,1+fpc/(CVC*sqrt(fc)))
    vc=CVC*k*sqrt(fc)*bv*d/1000
    vn_cap=CAP*sqrt(fc)*bv*d/1000
    dim_limit=DIM*sqrt(fc)
    av_min_total=MIN_AV*sqrt(fc)*bv/fy
    av_min_web=max(av_min_total/2.,.4*25.4/12.*max(1.,60*KSI/fy))
    spacing=min(.4*dv,12*25.4,.5*shortest)
    # Use stricter spacing branch for every considered cut; not a substitute for detailing.
    groups=defaultdict(list)
    for r in src["records"]:
        x=float(r["Distance"])
        if start-1e-6<=x<=end+1e-6:groups[(r["OutputCase"],int(r["SectCutNum"]),x,r["LocType"])].append(r)
    if not groups:raise ValueError("No reviewed cut data.")
    rows=[]
    for (case,cut,x,side),rs in sorted(groups.items()):
        steps={r["StepType"] for r in rs}
        if steps not in ({""},{"Min","Max"}):raise ValueError("Incomplete source load state.")
        rv=max(rs,key=lambda r:abs(float(r["V2"])));rt=max(rs,key=lambda r:abs(float(r["T"])));rl=max(rs,key=lambda r:abs(float(r["V3"])))
        v,t,l=abs(float(rv["V2"])),abs(float(rt["T"])),abs(float(rl["V3"]))
        vsi=max(0.,v/phi-vc)
        av=max(av_min_web,vsi*1000/(fy*d)/2)
        at=t*1e6/(2*phi*ao*fy)
        al=t*1e6*ph/(2*phi*ao*fy)
        dim=v*1000/(bv*d)+t*1e6/(2*ao*be)
        rows.append(dict(case=case,cut=cut,x_m=x,side=side,source_mode="SINGLE" if steps=={""} else "COMPONENT BOUND",
            vu_kn=v,tu_knm=t,v3_kn=l,v_signed_kn=float(rv["V2"]),t_signed_knm=float(rt["T"]),
            v_row=int(rv["SourceRow"]),t_row=int(rt["SourceRow"]),v_step=rv["StepType"] or "Single",t_step=rt["StepType"] or "Single",
            v_cap_dc=v/(phi*vn_cap),dimension_dc=dim/dim_limit,dimension_mpa=dim,
            av_web_mm2_mm=av,at_mm2_mm=at,web_combined_mm2_mm=av+at,al_mm2=al))
    if choice=="shared_secondary":
        byrow={int(a["SourceRow"]):a for a in src["records"]}
        for row in rows:
            a=byrow[row["v_row"]]
            row.update(v_fea_signed_kn=a["FEA_V2"],vp_kn=a["Primary_V2"],v_design_signed_kn=a["V2"])
    checks={"Concrete shear cap":"v_cap_dc","Section dimensions":"dimension_dc","Shear per web Av/s":"av_web_mm2_mm",
            "Torsion per wall At/s":"at_mm2_mm","Combined each web":"web_combined_mm2_mm","Additional perimeter Al":"al_mm2","Lateral shear (not checked)":"v3_kn"}
    gov={label:deepcopy(max(rows,key=lambda r:r[k])) for label,k in checks.items()}
    req={key:gov[label][key] for label,key in checks.items()}
    provided=None
    if c.get("compare_reinforcement") is True:
        if c.get("reinforcement_confirmed") is not True or not str(c.get("reinforcement_reference","")).strip():
            raise ValueError("Confirm reviewed reinforcement available after concurrent actions and applicable detailing/continuity; no reference DXF auto-adoption.")
        web=number(c,"web_available_mm2_mm",positive=True);flange=number(c,"flange_available_mm2_mm",positive=True)
        longitudinal=number(c,"al_available_mm2",positive=True);smax=number(c,"provided_spacing_mm",positive=True)
        provided={"web_available_mm2_mm":web,"flange_available_mm2_mm":flange,"al_available_mm2":longitudinal,"provided_spacing_mm":smax,
                  "web_dc":req["web_combined_mm2_mm"]/web,"flange_dc":req["at_mm2_mm"]/flange,"al_dc":req["al_mm2"]/longitudinal,"spacing_dc":smax/spacing}
    failed=max(req["v_cap_dc"],req["dimension_dc"])>1 or (provided is not None and max(provided[k] for k in ("web_dc","flange_dc","al_dc","spacing_dc"))>1)
    status="EXCEEDS LIMITED MEMBER SCREEN" if failed else "REQUIREMENTS ONLY — REBAR NOT REVIEWED" if provided is None else "WITHIN LIMITED MEMBER SCREEN — REVIEW ONLY"
    result=dict(version=VERSION,source=ex,status=status,fc_mpa=fc,fy_mpa=fy,phi=phi,k=k,vc_kn=vc,vn_cap_kn=vn_cap,dimension_limit_mpa=dim_limit,d_mm=d,
                av_min_web_mm2_mm=av_min_web,spacing_screen_mm=spacing,rows=rows,governing=gov,requirements=req,provided=provided,
                included_cuts=len({(r["cut"],r["x_m"],r["side"]) for r in rows}),limits=([LIMITATIONS[0],src["force_basis"],*LIMITATIONS[2:]] if choice=="shared_secondary" else LIMITATIONS))
    result["numeric_audit"]=member_audit(src["records"], c, result, h)
    return result

def save(project,c):
    result=evaluate(project,c)
    record=dict(config=deepcopy(c),result=result,context=context(project))
    record["fingerprint"]=digest(record);project["member_shear_torsion_review"]=record
    return record

def current(project):
    r=project.get("member_shear_torsion_review")
    if not r:return None,"NOT EVALUATED"
    try:
        if r["result"]["version"]!=VERSION or r["fingerprint"]!=digest({k:v for k,v in r.items() if k!="fingerprint"}):return None,"INVALID SAVED MEMBER REVIEW"
        if r["context"]!=context(project):return None,"STALE — SOURCE OR PROJECT CHANGED"
        validate_concrete_uls_role(project,r["config"].get("source","dedicated"))
        return r,r["result"]["status"]
    except (ValueError,TypeError,KeyError,ArithmeticError):return None,"INVALID / STALE — REVIEW REQUIRED"
