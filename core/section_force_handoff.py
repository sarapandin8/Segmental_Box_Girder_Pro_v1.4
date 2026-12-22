"""Review-only prestress SECTION response route (CSI 2017 and compatible exports).

Separate from mean tendon-force target matching. Fit the app's computed TD
*increment* to the isolated CSI PT response; never infer a total loss from
concrete compression, nor use a scaled/final case to calculate the factor.
The section proxy assumes negligible/reviewed secondary actions and prismatic
interior geometry. It does NOT recompute creep using measured staged stresses.
"""
from hashlib import sha256
from io import BytesIO
import math
import numpy as np
from openpyxl import load_workbook
from core.segmental_loss import _path
from core.prestress_handoff import estimated_linear_sls_factor

DEFAULT_CASES = {"PT":"PS_Box_Total_Prim+Sec", "DEAD":"DEAD", "SDL":"SDL",
                 "FINAL_PT":"PS_Box Total_at 27000"}
FIELDS=("P","V2","V3","T","M2","M3")
COLUMNS=("BridgeObj","SectCutNum","Distance","LocType","OutputCase","CaseType",
         *FIELDS,"GlobalX","GlobalY","GlobalZ")
MAX_ROWS=100000
MAX_BYTES=30_000_000


def loss_ledger(result):
    """Reconcile all forces; 'gross' is a decomposition, not a second analysis."""
    est=estimated_linear_sls_factor(result)
    pj=float(result["pj_kn"])
    td=sum(r["Time-dependent loss (kN)"] for r in est["rows"])
    pt=est["pt_case_kn"]; gravity=est["permanent_case_kn"]
    equivalent=pt-td
    gross=pj-equivalent
    net=pj-result["pe_kn"]
    if td<0 or not math.isclose(gross-gravity,net,rel_tol=1e-8,abs_tol=1e-5):
        raise ValueError("Non-reduction or inconsistent gross/net loss ledger.")
    return dict(pj_kn=pj,initial_pt_kn=pt,initial_loss_kn=pj-pt,td_kn=td,
                equivalent_pt_kn=equivalent,gravity_kn=gravity,net_pe_kn=result["pe_kn"],
                gross_loss_kn=gross,gross_pct=100*gross/pj,net_loss_kn=net,
                net_pct=100*net/pj,app_factor=est["factor"])


def _num(v):
    if isinstance(v,bool) or not isinstance(v,(float,int)) or not math.isfinite(v):
        raise ValueError("Expected finite numeric section-cut value.")
    return float(v)


def read_section_cases(data, bridge_obj, span, cases=None):
    """Strict matching on original cut ID, distance, and side; no averaging jumps."""
    cases=dict(DEFAULT_CASES if cases is None else cases)
    if set(cases)!=set(DEFAULT_CASES) or any(not isinstance(v,str) for v in cases.values()):
        raise ValueError("Provide PT, DEAD, SDL and optional FINAL_PT case mapping.")
    cases={k:v.strip() for k,v in cases.items()}
    if any(not cases[r] for r in ("PT","DEAD","SDL")) or len(set(v for v in cases.values() if v))!=sum(bool(v) for v in cases.values()):
        raise ValueError("Use three distinct initial case names; final PT case is optional and distinct.")
    if not data or len(data)>MAX_BYTES: raise ValueError("Invalid or oversized section workbook.")
    try:
        b=load_workbook(BytesIO(data),read_only=True,data_only=True)
    except Exception as exc:
        raise ValueError("Cannot read CSI Bridge Object Forces workbook.") from exc
    try:
        if "Bridge Object Forces" not in b.sheetnames:
            raise ValueError("Expected 'Bridge Object Forces' (exclude tendon forces).")
        s=b["Bridge Object Forces"]
        if s.max_row and s.max_row>MAX_ROWS+3: raise ValueError("Too many section force rows.")
        rows=iter(s.values)
        title=next(rows,()); head=next(rows,()); unit=next(rows,())
        if not title or str(title[0]).strip()!="TABLE:  Bridge Object Forces" or tuple(head[:len(COLUMNS)])!=COLUMNS:
            raise ValueError("Unexpected Bridge Object Forces export headers.")
        if tuple(str(u).upper() for u in unit[:15])!=("TEXT","UNITLESS","M","TEXT","TEXT","TEXT","KN","KN","KN","KN-M","KN-M","KN-M","M","M","M"):
            raise ValueError("Export CSI units kN, m, C (forces kN, moments kN-m).")
        idx={v:k for k,v in cases.items() if v}; groups={k:{} for k in cases}; seen={k:set() for k in cases}
        for j,row in enumerate(rows):
            if j>=MAX_ROWS: raise ValueError("Too many section force rows.")
            if not any(v is not None for v in row): continue
            if len(row)<len(COLUMNS): raise ValueError("Incomplete workbook row.")
            if row[0]!=bridge_obj or row[4] not in idx: continue
            role=idx[row[4]]; cut=_num(row[1]); x=_num(row[2]); side=row[3]
            if cut<1 or cut!=int(cut) or side not in ("Before","After"):
                raise ValueError("Invalid cut ID or Before/After flag.")
            if row[5]!=("Combination" if role=="FINAL_PT" else "LinStatic"):
                raise ValueError(f"{role}: expected separate linear static case / final combination.")
            key=(int(cut),x,side)
            if key[0] in seen[role]:
                raise ValueError(f"{role}: duplicate cut ID.")
            groups[role][key]=tuple(_num(v) for v in row[6:15]); seen[role].add(key[0])
        pt=groups["PT"]; keys=sorted(pt)
        if len(keys)<5 or any(not groups[k] for k in ("DEAD","SDL")):
            raise ValueError("Missing PT, DEAD or SDL initial cases for the active bridge object.")
        if abs(keys[0][1])>1e-5 or abs(keys[-1][1]-span)>1e-4:
            raise ValueError("Workbook station extent does not match adopted tendon span.")
        if any(b[1]<a[1] for a,b in zip(keys,keys[1:])): raise ValueError("Cut IDs not in increasing station order.")
        by_x={}
        for cut,x,side in keys:
            by_x.setdefault(x,[]).append(side)
        if any(len(v)>2 or (len(v)==2 and v!=["Before","After"]) for v in by_x.values()):
            raise ValueError("Unexpected order of Before/After cuts at same distance.")
        have_final=bool(groups["FINAL_PT"])
        for role in ("DEAD","SDL")+(("FINAL_PT",) if have_final else ()):
            if set(groups[role])!=set(pt):
                raise ValueError(f"{role}: cut IDs, stations or sides differ from PT.")
            if any(not np.allclose(groups[role][k][6:],pt[k][6:],rtol=0,atol=1e-5) for k in keys):
                raise ValueError(f"{role}: section force reference coordinates differ from PT.")
        values={role:np.array([groups[role][k][:6] for k in keys]) for role in ("PT","DEAD","SDL")+(("FINAL_PT",) if have_final else ())}
        return {"keys":keys,"values":values,"cases":cases,"has_final":have_final,
                "sha256":sha256(data).hexdigest()}
    finally:
        b.close()


def _local_app(project,model,result,keys):
    """Reconstruct the solved profiles using the solver's final 160-cell grid.
    All compatibility updates in this solver are constant along each tendon.
    Match its mean force before using a local value. Do not stretch stations.
    """
    cfg=project["prestress"]["segmental_time_step_inputs"]
    L=float(result["span_m"]); sec=project["section"]
    yt=float(sec["yt_from_top_m"]); m=project["materials"]; p=project["prestress"]
    ts=model["tendons"]; ri={r["Tendon"]:r for r in result["tendons"]}
    if len(ri)!=len(ts) or set(ri)!={t["tendon"] for t in ts}: raise ValueError("Result and adopted tendon list differ.")
    breaks=[float(r["x_m"]) for t in ts for path in ("vertical_profile","horizontal_profile") for r in t[path]]
    edges=np.unique(np.round(np.r_[np.linspace(0,L,161),breaks],9))
    # [PT N, PT M, TD N, TD M, App final N, App final M, eccentricity × A, projected area]
    vals=np.zeros((len(keys),8))
    for t in ts:
        r=ri[t["tendon"]]; area=float(r["Aps (mm²)"]);pj=float(r["Pj (kN)"])
        if not math.isclose(area,float(t["area_mm2"]),rel_tol=1e-8) or not math.isclose(pj,float(t["force_imported_kN"]),rel_tol=1e-8):
            raise ValueError("Tendon result area/jack force differs from adopted source.")
        fj=pj*1000/area
        x,ds,cos,_,_,f,fa=_path(t,edges,L,float(p["mu_external"]),float(p["wobble_external_per_m"]),
                    float(p["anchor_set_mm"]),float(m["Ep_mpa"]),fj,float(cfg["deviator_allowance_rad"]))
        es=float(r["Jacking ES (MPa)"]); gravity=es-float(r["elastic (MPa)"])
        td=sum(float(r[k+" (MPa)"]) for k in ("creep","shrinkage","relaxation"))
        locked=fa-es; final=locked+gravity-td
        if not math.isclose(float(np.dot(final,ds)/sum(ds)),float(r["fpe avg (MPa)"]),rel_tol=1e-7,abs_tol=1e-4):
            raise ValueError("Stored result does not reproduce its solved force profile; recalculate 4.6.")
        v=t["vertical_profile"]
        for i,(_,dist,side) in enumerate(keys):
            j=int(np.clip(np.searchsorted(edges,dist,side="left" if side=="Before" else "right")-1,0,len(x)-1))
            e=float(np.interp(dist,[q["x_m"] for q in v],[q["dp_top_m"] for q in v]))-yt
            a=area*cos[j]/1000
            vals[i]+=np.array([locked[j]*a,locked[j]*a*e,td*a,td*a*e,final[j]*a,final[j]*a*e,e*a,a])
    if not np.isfinite(vals).all() or np.any(vals[:,0]<=0) or np.any(vals[:,7]<=0):
        raise ValueError("Invalid app projected tendon forces.")
    return vals


def audit_section_forces(data,project,model,result,*,confirmed=False,cases=None,
                         start_fraction=.20,end_fraction=.80,applied_factor=None,dc_factor=1.,sdl_factor=1.):
    """N-based equivalent incremental trial, independently challenged by M3.

    The CSI section P is a concrete response, not a tendon-force measurement.
    Its use here is solely an action matching approximation for the incremental
    calculated TD force. No scale >1, no design acceptance, no auto adoption.
    """
    if confirmed is not True:
        raise ValueError("Confirm current model, concrete-only cuts about section centroid, axes, load cases, no native time losses.")
    if not (0<=float(start_fraction)<float(end_fraction)<=1 and float(end_fraction)-float(start_fraction)>=.20):
        raise ValueError("Select a representative interval at least 20% of the actual extent.")
    if not all(math.isfinite(float(v)) and float(v)>=0 for v in (dc_factor,sdl_factor)):
        raise ValueError("Invalid sustained case factors.")
    if applied_factor is not None and not (math.isfinite(float(applied_factor)) and 0<float(applied_factor)<=1):
        raise ValueError("Invalid observed final PT factor.")
    ledger=loss_ledger(result)
    span=float(result["span_m"])
    src=read_section_cases(data,model["active_bridge_object"],span,cases)
    keys=src["keys"]; x=np.array([k[1] for k in keys])
    app=_local_app(project,model,result,keys)
    v=src["values"]; pt=v["PT"]; g=float(dc_factor)*v["DEAD"]+float(sdl_factor)*v["SDL"]
    chosen=(x>=start_fraction*span-1e-8)&(x<=end_fraction*span+1e-8)
    if len(np.unique(x[chosen]))<4: raise ValueError("Too few distinct cuts in selected interval.")
    if np.any(pt[chosen,0]>=0) or np.any(pt[chosen,5]>=0):
        raise ValueError("Selected interval needs compressive PT P and negative PT M3 in the confirmed axis basis.")
    # Use integration over actual sampled interval; duplicate Before/After stations are preserved.
    xx=x[chosen]
    def integral(a): return float(np.sum(np.diff(xx)*(a[chosen][:-1]+a[chosen][1:])/2))
    n=-pt[:,0]; moment=-pt[:,5]; tdN=app[:,2]; tdM=app[:,3]
    nden=integral(n); mden=integral(moment)
    if nden<=0 or mden<=0: raise ValueError("Invalid PT force/moment reference.")
    kN=1-integral(tdN)/nden; kM=1-integral(tdM)/mden
    if not all(math.isfinite(k) and 0<k<=1 for k in (kN,kM)):
        raise ValueError("No valid sectional reduction in (0,1]; review signs and loss basis.")
    kn=np.divide(tdN,n,out=np.full_like(n,np.nan),where=n>0); km=np.divide(tdM,moment,out=np.full_like(moment,np.nan),where=moment>0)
    # Nominal tolerances are engineering screening indicators, not AASHTO acceptance limits.
    nerr=100*(n-app[:,0])/app[:,0]; merr=np.divide(100*(moment-app[:,1]),app[:,1],out=np.full_like(n,np.nan),where=abs(app[:,1])>1)
    errN=100*((1-kN)*n-tdN)/np.maximum(abs(tdN),1e-9)
    errM=100*((1-kN)*moment-tdM)/np.maximum(abs(tdM),1e-9)
    scale_ok=None; residual={}
    if src["has_final"] and applied_factor is not None:
        residual={f:float(np.max(np.abs(v["FINAL_PT"][:,i]-float(applied_factor)*pt[:,i]))) for i,f in enumerate(FIELDS)}
        scale_ok=all(a<=.002 for a in residual.values()) # CSI rounded component output
    A=float(project["section"]["Ac_m2"]); I=float(project["section"]["I33_m4"])
    if A<=0 or I<=0: raise ValueError("Invalid adopted section.")
    e=app[:,6]/app[:,7]
    fc=lambda a: (-a[:,0]/A-a[:,5]*e/I)/1000
    app_initial_fc=(app[:,0]/A+app[:,1]*e/I)/1000
    csi_pt_fc=fc(pt); csi_perm_fc=fc(pt+g)
    rows=[]
    for i,(cut,d,side) in enumerate(keys):
        rows.append({"Cut ID":cut,"Station (m)":d,"Side":side,"Fit interval":bool(chosen[i]),
            "CSI PT P (kN)":float(pt[i,0]),"CSI PT M3 (kNm)":float(pt[i,5]),
            "CSI DEAD P (kN)":float(v["DEAD"][i,0]),"CSI SDL P (kN)":float(v["SDL"][i,0]),
            "CSI DEAD M3 (kNm)":float(v["DEAD"][i,5]),"CSI SDL M3 (kNm)":float(v["SDL"][i,5]),
            "App initial primary N (kN)":float(-app[i,0]),"App initial primary M3 (kNm)":float(-app[i,1]),
            "App final primary N (kN)":float(-app[i,4]),"App final primary M3 (kNm)":float(-app[i,5]),
            "TD reduction N (kN)":float(tdN[i]),"TD reduction M3 (kNm)":float(tdM[i]),
            "Local N trial":float(1-kn[i]) if np.isfinite(kn[i]) else None,
            "Local M3 trial":float(1-km[i]) if np.isfinite(km[i]) else None,
            "CSI PT-only fcgp (MPa)":float(csi_pt_fc[i]),"App PT-only fcgp (MPa)":float(app_initial_fc[i]),
            "CSI unscaled permanent fcgp (MPa)":float(csi_perm_fc[i]),
            "CSI trial permanent P (kN)":float(kN*pt[i,0]+g[i,0]),
            "CSI trial permanent M3 (kNm)":float(kN*pt[i,5]+g[i,5]),
            "N reduction residual (%)":float(errN[i]),"M3 reduction residual (%)":float(errM[i]),
            "Observed final PT P (kN)":float(v["FINAL_PT"][i,0]) if src["has_final"] else None,
            "Observed final PT M3 (kNm)":float(v["FINAL_PT"][i,5]) if src["has_final"] else None})
    outside=~chosen
    warnings=[]
    nmax=float(np.max(abs(nerr[chosen]))); mmax=float(np.max(abs(merr[chosen])))
    max_resN=float(np.max(abs(errN[chosen]))); max_resM=float(np.max(abs(errM[chosen])))
    if max(nmax,mmax)>5: warnings.append("App initial primary and CSI concrete response differ by >5% inside fit interval. Reconcile native losses, staged stressing, constraints and secondary actions.")
    if abs(kN-kM)>.01 or max(max_resN,max_resM)>10: warnings.append("One scalar does not reproduce all sectional TD reductions closely (screening: 0.01 factor spread / 10% of TD increment). Review local results.")
    if np.any(outside) and float(np.max(abs(nerr[outside])))>5: warnings.append("Outside the selected interval, section force discrepancies exceed 5%; end/deviator effects are NOT validated or removed.")
    if scale_ok is False: warnings.append("Observed final PT combination is not consistent with the entered factor at every cut/component.")
    return {"review_only":True,"status":"SECTION PROXY — ENGINEER REVIEW REQUIRED","factor":kN,"moment_factor":kM,
            "min_local_factor":float(np.min(1-kn[chosen])),"max_local_factor":float(np.max(1-kn[chosen])),
            "initial_N_max_pct":nmax,"initial_M3_max_pct":mmax,"td_N_max_residual_pct":max_resN,"td_M3_max_residual_pct":max_resM,
            "rows":rows,"warnings":warnings,"ledger":ledger,"sha256":src["sha256"],"cases":src["cases"],
            "has_final":src["has_final"],"scale_ok":scale_ok,"scale_residual":residual,
            "requested_start_fraction":float(start_fraction),"requested_end_fraction":float(end_fraction),
            "dc_factor":float(dc_factor),"sdl_factor":float(sdl_factor),
            "applied_factor":float(applied_factor) if applied_factor is not None else None,
            "fit_start_m":float(xx[0]),"fit_end_m":float(xx[-1]),"selected_count":int(chosen.sum()),
            "pt_N_integral":nden,"td_N_integral":integral(tdN),"pt_M3_integral":mden,"td_M3_integral":integral(tdM)}
