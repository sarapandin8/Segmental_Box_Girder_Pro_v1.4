"""Restricted automatic transfer B-region check, separate from CSiBridge FEA.

Free body of composite concrete + external PT at released simple supports,
uniform centred self-weight only. Tendon tensile resultant crosses the cut;
subtract it once to recover concrete-only normal/bending/shear resultants.
No staged Erection, nonlinear joint/contact, plate or deviator check.
"""
from copy import deepcopy
import math
import numpy as np
from core.sls_stress_review import section_basis, _hash
from core.principal_tension import geometry, principal_stress, preset_limit, _number, _reference
from core.report_losses import loss_data
from core.loss_engineering_audit import _reference_path, TENDON_LIMIT_MPA
from core.tendon_adoption import tendon_model_fingerprint

POLICY="AUTO-TRANSFER-SYMMETRIC-B-REGION-1"
KEY="auto_transfer_review"
LIMITATIONS=[
    "Representative release immediately after all jacking/lock-off and engagement of uniform centred self-weight; before SDL/time-dependent losses. Support lines coincide with confirmed profile endpoints.",
    "Mirror-paired tendons or centreline tendons only; lateral and torsional gross resultant cancel in this model. No gravity eccentricity, other loads, restraint, staging or secondary PT moment. Actual transverse/additional shear bounds still require confirmation.",
    "Interval bounds combine independent extrema of axial force, effective moment and shear; not simultaneous states. Only the explicitly reviewed B-region intervals are evaluated; no local diaphragm/deviator/anchorage/joint assessment.",
    "Effective minimum web thickness and additional stress bounds must cover both webs and all selected intervals. Numerical model bounds are not validation of actual material, load history or geometric uncertainty.",
    "Early-age fci substitution for the AASHTO normal-weight principal stress limit is a conservative screening choice, not an erection-stage code approval. Imported CSI results remain separate."
]

def _interval_product(lo,hi,a,b):
    v=(lo*a,lo*b,hi*a,hi*b)
    return min(v),max(v)

def _ranges(cfg,L):
    rr=[]
    for pair in cfg.get("ranges",[]):
        if len(pair)!=2:raise ValueError("Enter reviewed B-region intervals as start/end pairs.")
        a,b=(_number(v,"reviewed station") for v in pair)
        if not 0<=a<b<=L:raise ValueError("Intervals must be inside the actual tendon extent.")
        rr.append((a,b))
    rr.sort()
    if not rr or any(b>c for (_,b),(c,_) in zip(rr,rr[1:])):
        raise ValueError("Enter non-overlapping reviewed B-region intervals.")
    return rr

def _inputs(p):
    r,c,_=loss_data(p)
    basis=section_basis(p);g=geometry(p,basis)
    model=p["tendon_layout"]["adopted_model"]
    if model.get("model_fingerprint")!=tendon_model_fingerprint(model):
        raise ValueError("Actual adopted tendon fingerprint differs; refresh layout and loss ledger.")
    if not r["span_m"]>0 or not math.isclose(r["span_m"],model["span_m"],abs_tol=1e-8):
        raise ValueError("Loss ledger and tendon extent differ.")
    if any(not math.isclose(basis[k],p["section"][s],rel_tol=1e-6) for k,s in (("A_m2","Ac_m2"),("I33_m4","I33_m4"),("I22_m4","I22_m4"))):
        raise ValueError("Section properties do not match loss basis.")
    q=_number(c["self_weight_kn_m"],"released self-weight",positive=True)
    gamma=_number(p["materials"]["gamma_c_kn_m3"],"unit weight",positive=True)
    if not math.isclose(q,basis["A_m2"]*gamma,rel_tol=1e-5,abs_tol=.001):
        raise ValueError("Loss release load differs from uniform section self-weight.")
    if c["sdl_age_days"]==c["jack_age_days"] and c["sdl_kn_m"]>0:
        raise ValueError("SDL is applied at the jacking age; distinct self-weight-only release must be established.")
    return r,c,basis,g,model,q

def _fingerprint(p,config):
    r,c,b,g,m,q=_inputs(p)
    return _hash(dict(policy=POLICY,section=p["section"],materials=p["materials"],project=p["project"],
        model=m,loss=r,loss_config=c,schedule=p["tendon_layout"]["actual_strand_schedule"],
        csi_comparison=p.get("fea_results",{}).get("stage_imports",{}).get("transfer") if config.get("compare_case") else None))

def _seat_exact(arc,angle,bend,end,mu,k,allow,fj,slip,ep):
    """Analytic integration in physical arc length, including friction jump
    and the exact seating crossover per chord; bisection only on slip."""
    pieces=[]
    for j,length in enumerate(np.diff(arc)):
        start=arc[j] if end=="start" else arc[-1]-arc[j+1]
        alpha=angle[j] if end=="start" else angle[-1]-angle[j]
        count=bend[j] if end=="start" else bend[-1]-bend[j]
        pieces.append((length,k*start+mu*alpha,fj*math.exp(-mu*allow*count)))
    def integrals(length,h,f,trial=None):
        if trial is not None:
            if trial>0:
                cross=.5*math.log(f/trial)
                if cross<=h:return 0.
                if k>0:length=min(length,(cross-h)/k)
            if k==0:return length*max(0.,f*math.exp(-h)-trial*math.exp(h))
        d=k*length
        forward=f*math.exp(-h)*length*(-math.expm1(-d)/d if d else 1.)
        if trial is None:return forward
        reverse=trial*math.exp(h)*length*(math.expm1(d)/d if d else 1.)
        return max(0.,forward-reverse)
    pre=sum(integrals(*p) for p in pieces)
    target=ep*slip/1000
    if not 0<=target<pre:raise ValueError("Seating displacement exceeds analytic available elongation.")
    if target==0:return None,pre/arc[-1]
    lo,hi=0.,fj
    for _ in range(80):
        trial=(lo+hi)/2
        if sum(integrals(*p,trial) for p in pieces)>target:lo=trial
        else:hi=trial
    seat=(lo+hi)/2
    drop=sum(integrals(*p,seat) for p in pieces)
    if abs(drop-target)/ep*1000>1e-6:raise ValueError("Analytic seating compatibility did not reconcile.")
    return seat,(pre-drop)/arc[-1]

def _profiles(p,model,r,c):
    L=r["span_m"]; ts=model["tendons"]
    if not ts:raise ValueError("No adopted tendons.")
    ledger={z["Tendon"]:z for z in r["tendons"]}
    ref={z["Tendon"]:z for z in r["engineering_audit"]["reference"]["rows"]}
    if set(ledger)!=set(ref) or len(ledger)!=len(ts):raise ValueError("Release tendon audit inventory mismatch.")
    knots=np.array(sorted({float(z["x_m"]) for t in ts for a in ("vertical_profile","horizontal_profile") for z in t[a]}))
    if knots[0]!=0 or not math.isclose(knots[-1],L,abs_tol=1e-8) or not np.all(np.diff(knots)>0):
        raise ValueError("Invalid common tendon profile extent.")
    nodes,weights=np.polynomial.legendre.leggauss(32)
    half=np.diff(knots)/2
    x=((knots[:-1]+knots[1:])[:,None]/2+half[:,None]*nodes).ravel()
    w=(half[:,None]*weights).ravel()
    seg=np.repeat(np.arange(len(half)),len(nodes))
    ps=p["prestress"]; m=p["materials"]
    mu=float(ps["mu_external"]);k=float(ps["wobble_external_per_m"]);da=float(ps["anchor_set_mm"]);ep=float(m["Ep_mpa"]);allow=float(c["deviator_allowance_rad"])
    paths=[]
    for t in ts:
        name=t["tendon"]; a=ledger[name]; rr=ref[name]
        for field in ("vertical_profile","horizontal_profile"):
            ar=t[field];s=np.array([float(z["x_m"]) for z in ar])
            if len(s)<2 or s[0]!=0 or not math.isclose(s[-1],L,abs_tol=1e-8) or not np.all(np.diff(s)>0) or any("linear" not in str(z["seg_type"]).lower() for z in ar[1:]):
                raise ValueError(f"{name}: full-span ordered linear tendon required.")
        dp=np.interp(knots,[z["x_m"] for z in t["vertical_profile"]],[z["dp_top_m"] for z in t["vertical_profile"]])
        y=np.interp(knots,[z["x_m"] for z in t["horizontal_profile"]],[z["horiz_off_m"] for z in t["horizontal_profile"]])
        if not (np.isfinite(dp).all() and np.isfinite(y).all()):raise ValueError("Nonfinite tendon coordinates.")
        chord=np.column_stack((np.diff(knots),np.diff(y),-np.diff(dp))) # upward z
        ds=np.linalg.norm(chord,axis=1);u=chord/ds[:,None]
        theta=np.arctan2(np.linalg.norm(np.cross(u[:-1],u[1:]),axis=1),np.sum(u[:-1]*u[1:],axis=1))
        theta[theta<1e-6]=0.
        angle=np.r_[0.,np.cumsum(theta)];bend=np.r_[0,np.cumsum(theta>0)]
        arc=np.r_[0.,np.cumsum(ds)]
        fj=_number(a["fpj (MPa)"],"jacking stress",positive=True)
        q=_reference_path(t,knots,x,w,seg,mu,k,da,ep,fj,allow)
        if abs(q["seating_residual_mm"])>1e-5:raise ValueError("Analytic transfer seating did not reconcile.")
        fa_ref=float(np.dot(q["fa"],q["ds"])/q["ds"].sum())
        end=str(t["jack_from"]).lower().strip()
        if end not in ("start","end"):raise ValueError("Only one-end jacking is supported.")
        seat,fa=_seat_exact(arc,angle,bend,end,mu,k,allow,fj,da,ep)
        if abs(fa-fa_ref)>.1:raise ValueError(f"{name}: independent analytic/Gauss seated mean differs by over 0.1 MPa.")
        release=_number(a["fpe release avg (MPa)"],"release mean",positive=True)
        ref_release=_number(rr["Release stress (MPa)"],"independent release mean",positive=True)
        if abs(release-ref_release)>TENDON_LIMIT_MPA:raise ValueError(f"{name}: release mean differs from independent audit.")
        # Constant elastic offset is precisely the free-sliding compatibility
        # assumption of the saved loss method. Include both audited mean routes.
        offsets=(min(release,ref_release)-fa,max(release,ref_release)-fa)
        paths.append(dict(name=name,dp=dp,y=y,u=u,arc=arc,angle=angle,bend=bend,knots=knots,
                          area=float(a["Aps (mm²)"]),fj=fj,stage=int(a["Jack stage"]),end=end,
                          offset=offsets,mean=release,ref_mean=ref_release,seat=seat,mu=mu,k=k,allow=allow))
    # Require a true mirror counterpart, not just equal total area or names.
    remain=list(range(len(paths)));tol=1e-7
    while remain:
        i=remain.pop(0);a=paths[i]
        if np.max(abs(a["y"]))<=tol:continue
        match=[j for j in remain if all(abs(a[k]-paths[j][k])<=tol for k in ("area","fj","mean","ref_mean")) and
               a["stage"]==paths[j]["stage"] and a["end"]==paths[j]["end"] and
               np.max(abs(a["y"]+paths[j]["y"]))<=tol and np.max(abs(a["dp"]-paths[j]["dp"]))<=tol]
        if not match:raise ValueError(f'{a["name"]}: no symmetric same-stage mirror tendon with matching force. Use imported resultants.')
        remain.remove(match[0])
    return knots,paths

def _stress_limits(path,j,a,b):
    # One-sided physical chord. Friction falls and reverse seating rises with
    # physical friction exponent; the minimum peaks at their intersection.
    u=path["u"][j];ar=path["arc"];kn=path["knots"]
    mu,k=path["mu"],path["k"]
    d0=ar[j]+(a-kn[j])/u[0];d1=ar[j]+(b-kn[j])/u[0]
    angle=path["angle"][j];n=path["bend"][j]
    if path["end"]=="end":
        d0,d1=ar[-1]-d0,ar[-1]-d1
        angle=path["angle"][-1]-angle;n=path["bend"][-1]-n
    h0,h1=sorted((k*d0+mu*angle,k*d1+mu*angle))
    f=path["fj"]*math.exp(-mu*path["allow"]*n)
    seat=path["seat"]
    def f_at(h):
        pre=f*math.exp(-h)
        return pre if seat is None else min(pre,seat*math.exp(h))
    vals=[f_at(h0),f_at(h1)]
    if seat is not None and seat>0:
        cross=.5*math.log(f/seat)
        if h0<cross<h1:vals.append(f_at(cross))
    return min(vals)+path["offset"][0],max(vals)+path["offset"][1]

def comparison_cases(p,L):
    """Only an existing, reconciled concrete-force candidate. Role is not
    asserted until the engineer explicitly confirms the selected case."""
    from core.fea_results import stage_integrity_gates
    src=p.get("fea_results",{}).get("stage_imports",{}).get("transfer",{})
    if src.get("stage")!="transfer":return []
    gates=stage_integrity_gates(src,p["project"]["bridge_object"],span_m=L)
    if any(g["Status"]!="READY" and g["Gate severity"]=="BLOCKING" for g in gates):return []
    if any(str(src.get("units",{}).get(k,"")).upper()!=u for k,u in (("P","KN"),("V2","KN"),("V3","KN"),("T","KN-M"),("M2","KN-M"),("M3","KN-M"))):return []
    return sorted({z["OutputCase"] for z in src["records"]})

def compare_existing(p,c,rows,L):
    case=c.get("compare_case")
    if not case:return None
    if c.get("compare_confirmed") is not True or case not in comparison_cases(p,L):
        raise ValueError("Confirm the existing concrete-only CSI transfer case represents the same release and axes.")
    src=p["fea_results"]["stage_imports"]["transfer"]
    samples=[z for z in src["records"] if z["OutputCase"]==case]
    out=[]
    def abs_range(lo,hi):return (0. if lo<=0<=hi else min(abs(lo),abs(hi)),max(abs(lo),abs(hi)))
    for z in samples:
        x=float(z["Distance"]);side=z["LocType"];tol=1e-8
        # At a physical bend use the interval on the source cut's proper side.
        rr=[v for v in rows if (v["start_m"]+tol<x<=v["end_m"]+tol if side=="Before" else v["start_m"]-tol<=x<v["end_m"]-tol)]
        if len(rr)!=1:continue
        b=rr[0]
        aa=[]
        for label,actual,lo,hi in (("P",float(z["P"]),b["P_min_kn"],b["P_max_kn"]),
            ("|V2|",abs(float(z["V2"])),*abs_range(b["V_min_kn"],b["V_max_kn"])),
            ("|M3|",abs(float(z["M3"])),*abs_range(b["M_min_knm"],b["M_max_knm"]))):
            delta=actual-min(max(actual,lo),hi)
            aa.append((label,actual,lo,hi,delta))
        out.append(dict(cut=int(z["SectCutNum"]),x_m=x,side=side,step=z["StepType"] or "Single",source_row=int(z["SourceRow"]),
            P_csi_kn=aa[0][1],P_auto_min_kn=aa[0][2],P_auto_max_kn=aa[0][3],P_delta_kn=aa[0][4],
            abs_V2_csi_kn=aa[1][1],abs_V_auto_min_kn=aa[1][2],abs_V_auto_max_kn=aa[1][3],V_delta_kn=aa[1][4],
            abs_M3_csi_knm=aa[2][1],abs_M_auto_min_knm=aa[2][2],abs_M_auto_max_knm=aa[2][3],M_delta_knm=aa[2][4],
            V3_csi_kn=float(z["V3"]),M2_csi_knm=float(z["M2"]),T_csi_knm=float(z["T"])))
    if not out:raise ValueError("No CSI cut sides inside the reviewed automatic intervals.")
    return dict(case=case,filename=src["filename"],sha256=src["sha256"],rows=out,source_rows=len(samples),
        max_p_delta_kn=max(abs(z["P_delta_kn"]) for z in out),max_v_delta_kn=max(abs(z["V_delta_kn"]) for z in out),
        max_m_delta_knm=max(abs(z["M_delta_knm"]) for z in out),
        max_lateral_kn=max(abs(z["V3_csi_kn"]) for z in out),max_m2_knm=max(abs(z["M2_csi_knm"]) for z in out),
        max_torsion_knm=max(abs(z["T_csi_knm"]) for z in out),
        note="Diagnostic only: compare signed compression-negative P and absolute V2/M3 with automatic interval bounds. Component envelope rows are not coincident. Nonzero V3/M2/T or differences require separate investigation, not automatic model acceptance.")

def evaluate(p,c):
    if c.get("confirmed") is not True:raise ValueError("Confirm the restricted automatic release model and reviewed B-region applicability.")
    reference=_reference(c,"reference")
    r,lc,basis,g,model,q=_inputs(p);L=r["span_m"]
    rr=_ranges(c,L)
    t=_number(c.get("tmin_mm"),"minimum effective web thickness (mm)",positive=True)
    if t>=min(g["width_mm"]/2,g["depth_mm"]):raise ValueError("Implausible minimum web thickness.")
    sy=_number(c.get("transverse_mpa"),"additional transverse tensile bound",nonnegative=True)
    tau_other=_number(c.get("other_tau_mpa"),"other absolute shear bound",nonnegative=True)
    route=c.get("limit_source","manual")
    if route=="aashto_2020_normal_weight":
        derived=preset_limit(p,"transfer",c.get("normal_weight_confirmed"))
        limit=derived["limit_mpa"];limit_ref=derived["clause"]
    elif route=="manual":
        derived=None;limit=_number(c.get("limit_mpa"),"project transfer principal tension limit",positive=True) if c.get("limit_mpa") is not None else None
        limit_ref=_reference(c,"limit_reference") if limit is not None else "Demand only"
    else:raise ValueError("Unknown transfer criterion.")
    knots,paths=_profiles(p,model,r,lc)
    A,I=basis["A_m2"],basis["I33_m4"]
    yv=(np.asarray(basis["verts_mm"])[:,1]-basis["cy_mm"])/1000
    yt=p["section"]["yt_from_top_m"]
    fpy=float(p["materials"]["fpy_mpa"]);rows=[]
    # Subdivide all reviewed ranges at physical bends, quarter metre (or L/200)
    # and midspan; interval arithmetic covers both one-sided bend forces.
    for idx,(start,end) in enumerate(rr,1):
        mesh=np.unique(np.r_[start,end,knots[(knots>start)&(knots<end)],np.linspace(start,end,max(2,math.ceil((end-start)/min(.25,L/200))+1)),[L/2] if start<L/2<end else []])
        for a,b in zip(mesh[:-1],mesh[1:]):
            if b-a<1e-10:continue
            mid=(a+b)/2;j=int(np.searchsorted(knots,mid,side="right")-1)
            Vg=sorted((q*(L/2-a),q*(L/2-b)))
            Mg=sorted((q*a*(L-a)/2,q*b*(L-b)/2))
            # Midspan split ensures monotonic gravity moment.
            P=[0.,0.];V=Vg.copy();M=Mg.copy()
            pt_ax=[0.,0.];pt_v=[0.,0.];pt_m=[0.,0.]
            Pm=Vm=Mm=0.
            trace=[]
            for path in paths:
                low,high=_stress_limits(path,j,a,b)
                if not 0<low<=high<fpy:raise ValueError("Release tendon slack or yield; outside automatic model.")
                f0,f1=low*path["area"]/1000,high*path["area"]/1000
                u=path["u"][j];H0,H1=f0*u[0],f1*u[0]
                e0,e1=sorted((yt-np.interp(a,knots,path["dp"]),yt-np.interp(b,knots,path["dp"])))
                dv=_interval_product(f0,f1,u[2],u[2])
                dm=_interval_product(H0,H1,e0,e1)
                for k,z in enumerate((H0,H1)):pt_ax[k]+=z
                for k in range(2):pt_v[k]+=dv[k];pt_m[k]+=dm[k]
                # Independent midpoint direct resultants, within interval.
                ml,mh=_stress_limits(path,j,mid,mid);fm=(ml+mh)/2*path["area"]/1000
                Pm-=fm*u[0];Vm+=fm*u[2];Mm+=fm*u[0]*(yt-np.interp(mid,knots,path["dp"]))
                trace.append({"Tendon":path["name"],"Force min (kN)":f0,"Force max (kN)":f1,"cos":float(u[0]),"sin_z":float(u[2]),"e min (m)":float(e0),"e max (m)":float(e1)})
            P=[-pt_ax[1],-pt_ax[0]]
            V=[Vg[i]+pt_v[i] for i in range(2)];M=[Mg[i]+pt_m[i] for i in range(2)]
            Vm+=q*(L/2-mid);Mm+=q*mid*(L-mid)/2
            if any(not l-1e-7<=z<=h+1e-7 for z,(l,h) in ((Pm,P),(Vm,V),(Mm,M))):
                raise ValueError("Midpoint equilibrium is outside interval bounds.")
            sx=max((P[1]/A-m*y/I)/1000 for m in M for y in yv)
            vlo=max(abs(v) for v in V)
            tv=vlo*1000*g["Qmax_mm3"]/(2*g["I33_mm4"]*t)
            tau=tv+tau_other
            s=max(0.,principal_stress(sx,sy,tau))
            # Separate SI and eigenvalue computation.
            vv=vlo*(g["Q_audit_mm3"]/1e9)/(2*I*(t/1000))/1000
            ss=max(0.,float(np.linalg.eigvalsh([[sx,vv+tau_other],[vv+tau_other,sy]])[-1]))
            if not math.isclose(s,ss,rel_tol=1e-9,abs_tol=1e-9):raise ValueError("Independent stress arithmetic mismatch.")
            rows.append(dict(region=idx,start_m=float(a),end_m=float(b),x_m=float(mid),
                P_min_kn=P[0],P_max_kn=P[1],Vg_min_kn=Vg[0],Vg_max_kn=Vg[1],M_g_min_knm=Mg[0],M_g_max_knm=Mg[1],
                Vpt_min_kn=pt_v[0],Vpt_max_kn=pt_v[1],Mpt_min_knm=pt_m[0],Mpt_max_knm=pt_m[1],
                V_min_kn=V[0],V_max_kn=V[1],M_min_knm=M[0],M_max_knm=M[1],P_mid_kn=Pm,V_mid_kn=Vm,M_mid_knm=Mm,
                sigma_x_mpa=sx,tau_v_mpa=tv,tau_mpa=tau,principal_mpa=s,limit_mpa=limit,dc=s/limit if limit else None,
                tendon_trace=trace))
    if not rows:raise ValueError("No reviewed intervals.")
    gov=max(rows,key=lambda a:a["principal_mpa"])
    return dict(policy=POLICY,status="LIMIT NOT SET" if limit is None else "BOUND EXCEEDS — REVIEW" if gov["dc"]>1 else "WITHIN SCREEN ONLY",
        config=deepcopy(c),span_m=L,q_kn_m=q,reaction_kn=q*L/2,release_pe_kn=r["release_pe_kn"],release_fpe_mpa=r["release_fpe_mpa"],
        geometry=g,A_m2=A,I33_m4=I,tmin_mm=t,transverse_mpa=sy,other_tau_mpa=tau_other,limit_mpa=limit,limit_ref=limit_ref,
        limit_basis=derived,governing=gov,rows=rows,covered_m=sum(b-a for a,b in rr),
        reference=reference,loss_fingerprint=r["input_fingerprint"],limitations=LIMITATIONS,comparison=compare_existing(p,c,rows,L))

def save(p,c):
    r=evaluate(p,c)
    p[KEY]=dict(policy=POLICY,config=deepcopy(c),fingerprint=_fingerprint(p,c),config_hash=_hash(c))
    return r

def confirmed_basis(p):
    """Fingerprint gate only; does not evaluate the saved configuration."""
    rec=p.get(KEY)
    if not rec:return None,'NOT EVALUATED'
    try:
        if rec["policy"]!=POLICY or rec["config_hash"]!=_hash(rec["config"]) or rec["fingerprint"]!=_fingerprint(p,rec["config"]):
            return None,'STALE — RECONFIRM INPUTS'
        return _hash(rec),"CONFIRMED BASIS"
    except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError,IndexError):return None,'STALE / INVALID — REVIEW REQUIRED'


def current(p):
    token,state=confirmed_basis(p)
    if token is None:return None,state
    try:
        rec=p.get(KEY)
        r=evaluate(p,rec["config"])
        return r,'AUTOMATIC TRANSFER SCREEN CURRENT'
    except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError,IndexError):return None,'STALE / INVALID — REVIEW REQUIRED'
