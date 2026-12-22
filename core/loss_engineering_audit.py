"""Independent numerical check of the representative external-PT loss model.

Uses the original polyline knots, Gauss integration, reduced stress-history
vectors and a separate time grid. No calls to production solve, _path or
material_functions. This checks arithmetic for the SAME assumed physical model;
it is not independent material test data, staged FEA or AASHTO certification.
"""
from __future__ import annotations
import math
import numpy as np

COMPONENTS = ("friction", "anchorage", "elastic", "creep", "shrinkage", "relaxation")
CHECK_REVISION = "loss-audit-1"
# Internal numerical screening thresholds, not design-code acceptance criteria.
TOTAL_LIMIT_PP = .25
COMPONENT_LIMIT_MPA = 1.
TENDON_LIMIT_MPA = 3.


def _functions(fci_mpa, relative_humidity, vs_in, cure, cm, sm):
    """AASHTO 2020 5.4.2.3.2/3; independent US-unit implementation."""
    fc = fci_mpa / (4.4482216152605 / .0254**2 / 1000)
    shape = max(1., 1.45 - .13 * vs_in)
    strength = 5 / (1 + fc)
    tau = 12 * (100 - 4*fc) / (fc + 20)
    ultimate_c = 1.9 * shape * (1.56 - .008*relative_humidity) * strength * cm
    ultimate_s = .00048 * shape * (2 - .014*relative_humidity) * strength * sm * (1.2 if cure < 5 else 1.)
    def phi(t, ti):
        duration = np.maximum(np.asarray(t)-np.asarray(ti), 0.)
        return ultimate_c * np.asarray(ti)**(-.118) * duration / (tau + duration)
    def shrink(t):
        d = max(t-cure, 0.)
        return ultimate_s*d/(tau+d)
    return phi, shrink, dict(ks=shape, kf=strength, khc=1.56-.008*relative_humidity,
                            khs=2-.014*relative_humidity, tau_days=tau)


def _reference_path(t, knots, x, weights, segment, mu, wobble, slip_mm, ep, fj, allowance):
    """Direct physical chord angles. Arc-length Gaussian quadrature, not mesh cells."""
    v,h=t["vertical_profile"],t["horizontal_profile"]
    z=np.interp(knots,[r["x_m"] for r in v],[r["dp_top_m"] for r in v])
    y=np.interp(knots,[r["x_m"] for r in h],[r["horiz_off_m"] for r in h])
    chord=np.column_stack((np.diff(knots),np.diff(y),np.diff(z)))
    length=np.linalg.norm(chord,axis=1)
    unit=chord/length[:,None]
    theta=np.arctan2(np.linalg.norm(np.cross(unit[:-1],unit[1:]),axis=1),
                     np.einsum("ij,ij->i",unit[:-1],unit[1:]))
    theta[theta<1e-6]=0.
    before=np.r_[0.,np.cumsum(theta)]
    count=np.r_[0,np.cumsum(theta>0)]
    arc=np.r_[0.,np.cumsum(length)]
    cosine=unit[segment,0]
    dist=arc[segment]+(x-knots[segment])/cosine
    angle=before[segment]; bends=count[segment]
    end=str(t["jack_from"]).lower().strip()
    if end=="end":
        dist=arc[-1]-dist; angle=before[-1]-angle; bends=count[-1]-bends
    elif end!="start":
        raise ValueError("Reference requires one-end stressing.")
    phys=wobble*dist+mu*angle
    f=fj*np.exp(-phys-mu*allowance*bends)
    ds=weights/cosine
    reverse=np.exp(phys)
    target=slip_mm/1000.
    if target > np.dot(ds,f)/ep: raise ValueError("Reference seating exceeds available elongation.")
    # Independent scalar root method in units of elongation, with bisection.
    left,right=0.,fj
    if target:
        for _ in range(80):
            midpoint=(left+right)/2
            displacement=np.dot(ds,np.maximum(f-midpoint*reverse,0.))/ep
            if displacement>target:left=midpoint
            else:right=midpoint
        seated=np.minimum(f,(left+right)/2*reverse)
    else:seated=f.copy()
    achieved=float(np.dot(ds,f-seated)/ep*1000)
    return dict(f=f,fa=seated,ds=ds,cos=cosine,z=np.interp(x,knots,z),y=np.interp(x,knots,y),
                length=float(arc[-1]),angle=float(before[-1]),bends=int(count[-1]),
                seating_residual_mm=achieved-slip_mm,elongation_mm=float(np.dot(ds,f)/ep*1000),
                end_stress_mpa=float(fj*math.exp(-wobble*arc[-1]-mu*(before[-1]+allowance*count[-1]))))


def reference_loss(project, model, schedule, cfg, *, steps=600, order=20, overrides=None, linear_only=False):
    """Independent same-scope integration and optional one-at-a-time scenarios.

    overrides are diagnostic only, not an adopted cfg or source change.
    """
    ov=overrides or {}
    sec,m,ps=project["section"],project["materials"],project["prestress"]
    L=float(model["span_m"]); E=float(cfg["eci_mpa"]); Ep=float(m["Ep_mpa"])
    fc=float(m["fci_mpa"]); fpu=float(m["fpu_mpa"]); fpy=float(m["fpy_mpa"])
    A=float(sec["Ac_m2"]); I=float(sec["I33_m4"]); Iy=float(sec["I22_m4"]); yt=float(sec["yt_from_top_m"])
    mu=float(ov.get("mu",ps["mu_external"])); k=float(ps["wobble_external_per_m"])
    age=float(ov.get("jack_age",cfg["jack_age_days"])); end=float(cfg["final_age_days"])
    load_age=float(cfg["sdl_age_days"]); cure=float(cfg["curing_age_days"])
    if not cure<=age<=load_age<=end or age>=end:raise ValueError("Scenario dates outside model scope.")
    phi,sh,mat=_functions(fc,float(ov.get("rh",ps["RH_percent"])),float(ov.get("vs_in",cfg["vs_in"])),cure,
                          cfg["creep_multiplier"],cfg["shrink_multiplier"])
    relax_scale=float(ov.get("relaxation_scale",1.))
    r70=cfg["relaxation_70_pct"]/100*relax_scale
    r80=cfg["relaxation_80_pct"]/100*relax_scale
    sequence={r["Tendon"]:int(float(r["Sequence"])) for r in schedule["rows"]}
    ts=sorted(model["tendons"],key=lambda t:(sequence[t["tendon"]],t["tendon"]))
    n=len(ts)
    stages=np.array([sequence[t["tendon"]] for t in ts])
    aps=np.array([float(t["area_mm2"]) for t in ts])
    pj=np.array([float(t["force_imported_kN"]) for t in ts])
    fj=pj*1000/aps
    knots=np.array(sorted({float(r["x_m"]) for t in ts for p in ("vertical_profile","horizontal_profile") for r in t[p]}))
    if not len(knots)>1 or abs(knots[0])>1e-6 or abs(knots[-1]-L)>1e-6:
        raise ValueError("Invalid source extent for reference.")
    nodes,gw=np.polynomial.legendre.leggauss(order)
    half=np.diff(knots)/2
    x=((knots[1:]+knots[:-1])[:,None]/2+half[:,None]*nodes).ravel()
    weights=(half[:,None]*gw).ravel()
    seg=np.repeat(np.arange(len(half)),order)
    paths=[_reference_path(t,knots,x,weights,seg,mu,k,ps["anchor_set_mm"],Ep,fj[i],float(ov.get("deviator_allowance",cfg["deviator_allowance_rad"]))) for i,t in enumerate(ts)]
    ecc=np.array([p["z"]-yt for p in paths]); side=np.array([p["y"] for p in paths])
    cos=np.array([p["cos"] for p in paths]); ds=np.array([p["ds"] for p in paths]); lengths=ds.sum(axis=1)
    W=ds*cos*cos/lengths[:,None]
    f=np.array([p["f"] for p in paths]); fa=np.array([p["fa"] for p in paths])
    af=np.sum(f*ds,axis=1)/lengths; aa=np.sum(fa*ds,axis=1)/lengths
    # C maps uniform changes in tendon stress to projected concrete stresses.
    # Q maps each full seated profile to projected concrete stresses.
    C=np.empty((n,n));Q=np.empty((n,n))
    for i in range(n):
        for j in range(n):
            b=(1/A+ecc[i]*ecc[j]/I+side[i]*side[j]/Iy)*aps[j]*cos[j]/1e6
            C[i,j]=np.dot(W[i],b)
            Q[i,j]=np.dot(W[i],b*fa[j])
    factor=Ep/E
    J=np.eye(n)+factor*C
    # CSI tendon elements in a zero-initial linear load case receive equivalent
    # strain loads, not maintained jack stress constraints. For this prismatic
    # model only, all prescribed seated profiles act at once and all tendons
    # respond elastically. This is a diagnostic, not the actual paired campaign.
    strain_response=np.linalg.solve(J,-factor*Q.sum(axis=1))
    strain_nominal=float(np.dot(aps,aa)/1000)
    strain_pt=float(np.dot(aps,aa+strain_response)/1000)
    if linear_only:
        return {"nominal_seated_kn":strain_nominal,"pt_only_kn":strain_pt,"compatibility_reduction_kn":strain_nominal-strain_pt}
    loss={key:np.zeros(n) for key in COMPONENTS}
    loss["friction"]=fj-af;loss["anchorage"]=af-aa
    offset=np.zeros(n)
    for stage in sorted(set(stages)):
        prior=np.where(stages<stage)[0]; active=np.where(stages==stage)[0]
        if len(prior):
            d=np.linalg.solve(J[np.ix_(prior,prior)],-factor*Q[np.ix_(prior,active)].sum(axis=1))
            offset[prior]+=d;loss["elastic"][prior]-=d
    jacking=loss["elastic"].copy()
    def dead(q):
        return np.sum(W*(-q*x*(L-x)/2/1000*ecc/I),axis=1)
    g=dead(cfg["self_weight_kn_m"])
    d=np.linalg.solve(J,-factor*g)
    offset+=d;loss["elastic"]-=d
    release=aa+offset
    if load_age==age:
        u=dead(cfg["sdl_kn_m"])
        d=np.linalg.solve(J,-factor*u);offset+=d;loss["elastic"]-=d;g+=u
    base=Q.sum(axis=1)
    before=base+C@offset+g
    event_ages=[age];event_stress=[before.copy()]
    prev=age
    times=np.unique(np.r_[age+np.geomspace(min(.005,(end-age)/200),end-age,steps),load_age,end])
    def rt(t):return math.log1p(max(t-age,0)*24)/math.log1p(1000)
    zero=.55*fpy/fpu
    for now in times:
        if now<=prev+1e-10:continue
        increments=np.asarray(event_stress)
        ev=np.asarray(event_ages)
        creep=(phi(now,ev)-phi(prev,ev))@increments
        mean=aa+offset
        ratio=mean/fpu
        if np.any(ratio>.800001):raise ValueError("Reference relaxation exceeds 80% fpu.")
        rf=np.where(ratio<=.7,r70*np.clip((ratio-zero)/(.7-zero),0,1),r70+(r80-r70)*(ratio-.7)/.1)
        increments_by_component={
            "creep":-factor*creep,
            "shrinkage":-Ep*(sh(now)-sh(prev))*W.sum(axis=1),
            "relaxation":-mean*rf*(rt(now)-rt(prev))}
        if load_age>prev and abs(now-load_age)<1e-8:
            u=dead(cfg["sdl_kn_m"]);g+=u
            increments_by_component["elastic"]=-factor*u
        for key,val in increments_by_component.items():
            d=np.linalg.solve(J,val)
            offset+=d;loss[key]-=d
        if np.any(fa+offset[:,None]<=0): raise ValueError("Reference tendon slack.")
        after=base+C@offset+g
        event_ages.append(now);event_stress.append(after-before);before=after;prev=now
    mean=aa+offset
    avg=lambda a:float(np.dot(aps,a)/aps.sum())
    total_pj=float(pj.sum());pe=float(np.dot(aps,mean)/1000)
    net=float(100*(1-pe/total_pj))
    gravity=float(np.dot(aps,jacking-loss["elastic"])/1000)
    td=float(np.dot(aps,loss["creep"]+loss["shrinkage"]+loss["relaxation"])/1000)
    initial=float(np.dot(aps,aa-jacking)/1000)
    if initial<=0 or not 0<=td<initial:raise ValueError("Reference PT-only reduction outside scope.")
    mat.update(phi_final_jack=float(phi(end,age)),phi_final_sdl=float(phi(end,load_age)),
               shrink_at_jack_microstrain=sh(age)*1e6,shrink_final_microstrain=sh(end)*1e6,
               post_jack_shrink_microstrain=(sh(end)-sh(age))*1e6)
    rows=[]
    for i,t in enumerate(ts):
        rows.append({"Tendon":t["tendon"],"Jack stage":int(stages[i]),"Arc length (m)":paths[i]["length"],
                     "Physical bend angle (rad)":paths[i]["angle"],"Inferred bends":paths[i]["bends"],
                     "Friction elongation (mm)":paths[i]["elongation_mm"],"Friction end stress (MPa)":paths[i]["end_stress_mpa"],
                     "Seating residual (mm)":paths[i]["seating_residual_mm"],"Jacking ES (MPa)":float(jacking[i]),
                     "Release stress (MPa)":float(release[i]),"Final stress (MPa)":float(mean[i]),
                     **{k+" (MPa)":float(loss[k][i]) for k in COMPONENTS}})
    return dict(components={k:avg(v) for k,v in loss.items()},rows=rows,material=mat,
                loss_pct=net,pe_kn=pe,fpe_mpa=avg(mean),release_pe_kn=float(np.dot(aps,release)/1000),
                jacking_es_mpa=avg(jacking),td_kn=td,gravity_kn=gravity,
                gross_pct=100*(1-(initial-td)/total_pj),factor=1-td/initial,
                linear_strain_case={"nominal_seated_kn":strain_nominal,"pt_only_kn":strain_pt,
                                    "compatibility_reduction_kn":strain_nominal-strain_pt},
                max_anchor_residual_mm=max(abs(p["seating_residual_mm"]) for p in paths))


def compare_loss(project,model,schedule,cfg,result):
    ref=reference_loss(project,model,schedule,cfg)
    comp=[{"Component":k.title(),"Solver (MPa)":float(result["components"][k]),"Reference (MPa)":ref["components"][k],
           "Difference (MPa)":float(result["components"][k])-ref["components"][k]} for k in COMPONENTS]
    mapping={r["Tendon"]:r for r in result["tendons"]}
    errors=[]
    for r in ref["rows"]:
        a=mapping[r["Tendon"]]
        r["Solver final stress (MPa)"]=float(a["fpe avg (MPa)"])
        r["Final stress difference (MPa)"]=r["Solver final stress (MPa)"]-r["Final stress (MPa)"]
        errors.extend(abs(float(a[k+" (MPa)"])-r[k+" (MPa)"]) for k in COMPONENTS)
        errors.append(abs(r["Final stress difference (MPa)"]))
        errors.append(abs(float(a["Jacking ES (MPa)"])-r["Jacking ES (MPa)"]))
    delta=abs(float(result["loss_pct"])-ref["loss_pct"])
    compmax=max(abs(r["Difference (MPa)"]) for r in comp)
    tmax=max(errors)
    ok=delta<=TOTAL_LIMIT_PP and compmax<=COMPONENT_LIMIT_MPA and tmax<=TENDON_LIMIT_MPA and ref["max_anchor_residual_mm"]<1e-6
    no_angle=reference_loss(project,model,schedule,cfg,overrides={"deviator_allowance":0.},linear_only=True)
    return {"revision":CHECK_REVISION,"passed":bool(ok),"linear_no_allowance":no_angle,"delta_loss_pp":delta,"max_component_mpa":compmax,
            "max_tendon_mpa":tmax,"rows":comp,"reference":ref,
            "scope":"Independent numerical implementation of SAME representative physics; not staged or material validation."}


def sensitivity_review(project,model,schedule,cfg,baseline):
    """One-at-a-time diagnostics. No scenario changes the adopted model."""
    def row(label,param,r):
        return {"Scenario":label,"Changed parameter":param,"Net loss (%)":r["loss_pct"],"Gross loss (%)":r["gross_pct"],
                "fpe (MPa)":r["fpe_mpa"],"App-only factor":r["factor"],
                **{k.title()+" (MPa)":r["components"][k] for k in COMPONENTS}}
    scenarios=[row("Current reviewed assumptions","None",baseline)]
    rh=float(project["prestress"]["RH_percent"])
    candidates=[("Rigid-steel deviator comparison","μ = 0.25; other inputs fixed",{"mu":.25}),
                ("Drier environment (illustrative)",f"RH = {max(0,rh-10):g}%",{"rh":max(0,rh-10)}),
                ("More humid environment (illustrative)",f"RH = {min(100,rh+10):g}%",{"rh":min(100,rh+10)}),
                ("Relaxation isolated (not a design case)","Zero relaxation, other inputs fixed",{"relaxation_scale":0.})]
    if cfg["jack_age_days"]+30<=cfg["sdl_age_days"] and cfg["jack_age_days"]+30<cfg["final_age_days"]:
        candidates.append(("Later stressing (illustrative)",f"Jacking age = {cfg['jack_age_days']+30:g} d; Eci fixed",{"jack_age":cfg["jack_age_days"]+30}))
    dry=cfg.get("source_trace",{}).get("drying",{})
    if dry.get("inner_m",0)>0 and dry.get("outer_m",0)>0:
        v=dry["area_m2"]/(dry["outer_m"]+.5*dry["inner_m"])/.0254
        candidates.append(("Poorly ventilated cell","50% of inner perimeter",{"vs_in":v}))
    for label,param,override in candidates:
        r=reference_loss(project,model,schedule,cfg,overrides=override)
        scenarios.append(row(label,param,r))
    return scenarios


def audit_is_current(result):
    """Require stored current independent numerical check before exposing any handoff.
    This is a consistency check, not a signature or staged design verification.
    """
    try:
        a=result["engineering_audit"]; ref=a["reference"]
        if a["revision"]!=CHECK_REVISION or a["passed"] is not True: return False
        if a.get("input_fingerprint")!=result["input_fingerprint"]: return False
        delta=abs(float(result["loss_pct"])-float(ref["loss_pct"]))
        pairs={r["Tendon"]:r for r in ref["rows"]}
        current={r["Tendon"]:r for r in result["tendons"]}
        if len(pairs)!=len(ref["rows"]) or len(current)!=len(result["tendons"]) or set(pairs)!=set(current) or not pairs:return False
        components=[abs(float(result["components"][k])-float(ref["components"][k])) for k in COMPONENTS]
        per=[abs(float(current[name][k+" (MPa)"])-float(r[k+" (MPa)"])) for name,r in pairs.items() for k in COMPONENTS]
        per.extend(abs(float(current[name]["fpe avg (MPa)"])-float(r["Final stress (MPa)"])) for name,r in pairs.items())
        per.extend(abs(float(current[name]["Jacking ES (MPa)"])-float(r["Jacking ES (MPa)"])) for name,r in pairs.items())
        values=[delta,*components,*per,float(ref["max_anchor_residual_mm"])]
        if not all(math.isfinite(v) and v>=0 for v in values):return False
        return (delta<=TOTAL_LIMIT_PP and max(components)<=COMPONENT_LIMIT_MPA and max(per)<=TENDON_LIMIT_MPA
                and ref["max_anchor_residual_mm"]<1e-6
                and math.isclose(delta,float(a["delta_loss_pp"]),abs_tol=1e-8)
                and math.isclose(max(components),float(a["max_component_mpa"]),abs_tol=1e-8)
                and math.isclose(max(per),float(a["max_tendon_mpa"]),abs_tol=1e-8))
    except (KeyError,TypeError,ValueError,ArithmeticError):
        return False
