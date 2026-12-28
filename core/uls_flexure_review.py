"""Restricted PT-only major-axis P-M3 review. Not a complete AASHTO design."""
from bisect import bisect_right, bisect_left
from collections import defaultdict
from copy import deepcopy
import math
import numpy as np
from core.sls_stress_review import section_basis, wall_reduction, _finite, _hash
from core.section_geometry import normalize_coordinate_rows, section_loop_polygons
from core.tendon_adoption import adopted_tendon_area_basis, tendon_model_fingerprint
from core.fea_results import stage_integrity_gates, station_identity, SOURCE_STATE_SINGLE, SOURCE_STATE_COMPONENT_ENVELOPE
from core.prestress_handoff import current_loss_result
from core.flexure_numeric_audit import ClippedSection, new_summary, audit_endpoint, audit_bound

POLICY="ULS-PT-PM3-AUDIT-3"
LEGACY_POLICY="ULS-PT-PM3-AUDIT-2"
KSI=6.894757293168
K_UNBONDED=900*KSI
PHI=.90  # conditional tension-controlled external/unbonded girder trial, NOT verified strain classification
LIMITATIONS=[
    "Projected uniaxial PT-only resistance, not a biaxial P-M2-M3 interaction check. No bonded reinforcement credit; segment joints, local anchorage, ultimate profile/deviator behavior, effective width and stability require separate verification.",
    "AASHTO 2020 5.6.3.1.2 with simplified representative projected tendon area/depth and maximum anchor-to-anchor length for a confirmed simple span. This is an engineering idealization, not a general staged or nonlinear external-tendon analysis.",
    "Conditional tension-controlled unbonded flexure factor 0.90 (5.5.4.2); 5.6.2.1 net tensile strain classification is not demonstrated by this representative external tendon model. No automatic hollow-column phi_w multiplier (5.6.4.7); flange/web/local stability still requires verification.",
    "Both directional PT-only resistance bounds evaluated at every cut independently of demand. Zero credited resistance means the PT-only tensile branch cannot establish a positive bound; it is not a prediction of physical zero strength. No D/C is assigned for positive demand without positive resistance.",
    "Independent component envelopes are not coincident states. A capacity lower bound applies only within this representative uniaxial model. An exceedance or unsolved state requires further analysis.",
    "Independent clipping audit checks numerical agreement within the same representative model only; it is not independent code, material, tendon geometry or FEA validation.",
    "1.33 Mu is only a strict moment-resistance screen based on 5.6.3.3; the cracking-moment alternative and applicability at segment joints remain unchecked.",
]
def stress_block(fc):
    fc=_finite(fc,"fc")
    if not 0<fc<=15*KSI:raise ValueError("Normal-weight concrete fc must be >0 and ≤15 ksi.")
    return max(.75,.85-.02*max(0,fc/KSI-10)),max(.65,.85-.05*max(0,fc/KSI-4))

def review_sources(project):
    active=project["project"]["bridge_object"]
    p=project.get("fea_results",{}).get("stage_imports",{}).get("uls")
    if any(r["Status"]!="READY" for r in stage_integrity_gates(p,active)):
        raise ValueError("Import and reconcile the ULS Bridge Object Forces source.")
    if p.get("stage")!="uls" or p.get("bridge_objects")!=[active]:raise ValueError("ULS active bridge or stage mismatch.")
    if str(p.get("units",{}).get("M2","")).upper()!="KN-M":raise ValueError("ULS requires M2 in kN-m; re-import original workbook.")
    if any(r["BridgeObj"]!=active or not math.isfinite(float(r.get("M2",float("nan")))) for r in p["records"]):
        raise ValueError("Missing M2 or conflicting active bridge.")
    cuts=station_identity(p["records"]);x=[k[1] for k in cuts]
    if not x or abs(min(x))>1e-6 or max(x)<=0:raise ValueError("Invalid imported station reference.")
    tl=project.get("tendon_layout",{});a=adopted_tendon_area_basis(project)
    model=tl.get("adopted_model") or {}
    fp=tendon_model_fingerprint(model)
    if not a["ready"] or not fp or tl.get("adopted_model_fingerprint")!=fp or tendon_model_fingerprint(tl.get("model"))!=fp:
        raise ValueError("Adopt and reconcile the current Section 2.4 tendon source.")
    L=float(max(x))
    if abs(_finite(model.get("span_m"),"tendon span")-L)>1e-5:raise ValueError("Tendon extent differs from actual ULS section-cut extent.")
    return p,L,cuts,model

def source_fingerprint(project):
    p,L,cuts,model=review_sources(project)
    ps={k:v for k,v in project.get("prestress",{}).items() if k not in {"crsh_Ac_m2","u_total_m","V_over_S_m","V_over_S_mm","V_over_S_in","h0_m","h0_in"}}
    lc={k:v for k,v in project.get("load_components",{}).items() if k not in {"wind_vb_m_s","wind_c_ws","wind_c_ws_wl"}}
    loss=current_loss_result(project)
    return _hash({"project":project["project"],"criteria":project.get("criteria"),"section":project["section"],"materials":project["materials"],
        "tendon":tendon_model_fingerprint(model),"schedule":project["tendon_layout"].get("actual_strand_schedule"),
        "prestress":ps,"loads":project.get("loads"),"rail_loads":project.get("rail_loads"),"load_components":lc,
        "loss":loss,"source":{k:p[k] for k in ("sha256","units","records")}})

def linked_fpe(project):
    r=current_loss_result(project)
    if not r:return None
    try:
        ts=r["tendons"];model=project["tendon_layout"]["adopted_model"]
        src={t["tendon"]:t for t in model["tendons"]}
        values={}
        for t in ts:
            name=t["Tendon"];area=_finite(t["Aps (mm²)"],"tendon area")
            local=_finite(t["fpe min (MPa)"],"local final fpe");avg=_finite(t["fpe avg (MPa)"],"mean final fpe")
            pe=_finite(t["Pe (kN)"],"final force")
            if (name in values or name not in src or area<=0 or not 0<local<=avg+1e-6
                    or not math.isclose(area,_finite(src[name]["area_mm2"],"source area"),abs_tol=1e-5)
                    or not math.isclose(avg,1000*pe/area,rel_tol=1e-8,abs_tol=1e-5)):
                return None
            values[name]=local
        if set(values)!=set(src) or not values:return None
        return min(values.values())
    except (KeyError,TypeError,ValueError,ArithmeticError,AttributeError):return None

def _width(poly,z):
    xs=[]
    for (x1,y1),(x2,y2) in zip(poly,poly[1:]+poly[:1]):
        if min(y1,y2)<z<max(y1,y2):
            xs.append(x1+(z-y1)*(x2-x1)/(y2-y1))
    xs.sort()
    if len(xs)%2:raise ValueError("Invalid section polygon intersection.")
    return sum(b-a for a,b in zip(xs[::2],xs[1::2]))

class CompressionBlock:
    """Exact integration of piecewise-linear net horizontal polygon width."""
    def __init__(self,outer,holes,top):
        ymin=min(y for x,y in outer);ymax=max(y for x,y in outer)
        self.depth=ymax-ymin
        def convert(poly):return [(x,ymax-y if top else y-ymin) for x,y in poly]
        polys=[convert(p) for p in [outer,*holes]]
        self.knots=sorted({z for poly in polys for x,z in poly})
        self.slabs=[];A=Q=0.
        for lo,hi in zip(self.knots,self.knots[1:]):
            h=hi-lo
            def width(z):return _width(polys[0],z)-sum(_width(p,z) for p in polys[1:])
            v1,v2=width(lo+h*.25),width(lo+h*.75)
            slope=(v2-v1)/(.5*h);w0=v1-slope*h*.25
            if min(w0,w0+slope*h)<-1e-5:raise ValueError("Holes exceed outer compression polygon.")
            self.slabs.append((lo,A,Q,w0,slope))
            da=w0*h+slope*h*h/2
            Q+=lo*da+w0*h*h/2+slope*h**3/3;A+=da
        self.area=A;self.centroid=Q/A
    def integrate(self,a):
        a=min(max(0.,a),self.depth)
        lo,A,Q,w,slope=self.slabs[min(bisect_right(self.knots,a)-1,len(self.slabs)-1)]
        h=a-lo;da=w*h+slope*h*h/2
        A+=da;Q+=lo*da+w*h*h/2+slope*h**3/3
        return A, Q/A if A>0 else 0.

def _mirror_polygon(poly,cx,tol=.5):
    arr=np.array(poly,float); mirrored=arr.copy();mirrored[:,0]=2*cx-arr[:,0]
    # Distance to mirrored perimeter, allowing extra collinear vertices.
    a=arr;b=np.roll(arr,-1,axis=0);d=b-a;den=np.maximum((d*d).sum(axis=1),1e-20)
    for v in mirrored:
        t=np.clip(((v-a)*d).sum(axis=1)/den,0,1)
        if np.min(np.linalg.norm(v-a-t[:,None]*d,axis=1))>tol:return False
    return True

def build_profiles(model,L,depth,fpu):
    out=[];names=set()
    for t in model["tendons"]:
        name=str(t["tendon"])
        if name in names:raise ValueError("Duplicate adopted tendon name.")
        names.add(name)
        if not math.isclose(_finite(t.get("fpu_mpa"),"tendon fpu"),fpu,rel_tol=.001,abs_tol=.1):
            raise ValueError("Imported tendon fpu disagrees with adopted material; reconcile before review.")
        axes=[]
        for field,value in (("vertical_profile","dp_top_m"),("horizontal_profile","horiz_off_m")):
            rows=t[field]
            xx=[_finite(r["x_m"],"profile x") for r in rows];yy=[_finite(r[value],field) for r in rows]
            if len(xx)<2 or abs(xx[0])>1e-6 or abs(xx[-1]-L)>1e-5 or any(b<=a for a,b in zip(xx,xx[1:])):
                raise ValueError(f"{name}: full-span ordered profile required.")
            if any(str(r.get("seg_type","")).lower() not in {"linear","linear to end of tendon"} for r in rows[1:]):
                raise ValueError(f"{name}: only piecewise-linear tendon paths are supported.")
            axes.append((xx,yy))
        xx=sorted(set(axes[0][0]+axes[1][0]))
        v,h=[np.interp(xx,*a).tolist() for a in axes]
        if min(v)<-1e-6 or max(v)>depth/1000+1e-6:raise ValueError(f"{name}: tendon depth outside section envelope.")
        seg=[math.sqrt((b-a)**2+(vb-va)**2+(hb-ha)**2) for a,b,va,vb,ha,hb in zip(xx,xx[1:],v,v[1:],h,h[1:])]
        area=_finite(t["area_mm2"],"tendon area")
        if area<=0:raise ValueError("Invalid tendon area.")
        out.append(dict(name=name,x=xx,v=v,h=h,length=sum(seg),cos=[(b-a)/s for a,b,s in zip(xx,xx[1:],seg)],area=area))
    # Match one equal-area mirrored profile for every off-center tendon.
    pending=list(out)
    while pending:
        t=pending.pop()
        if max(abs(h) for h in t["h"])<=.0005:continue
        def matches(u):
            x=sorted(set(t["x"]+u["x"]))
            return math.isclose(t["area"],u["area"],abs_tol=.1,rel_tol=1e-6) and np.max(np.abs(np.interp(x,t["x"],t["v"])-np.interp(x,u["x"],u["v"])))<=.0005 and np.max(np.abs(np.interp(x,t["x"],t["h"])+np.interp(x,u["x"],u["h"])))<=.0005
        idx=next((i for i,u in enumerate(pending) if matches(u)),None)
        if idx is None:raise ValueError("Tendon layout is not mirror-symmetric; uniaxial route blocked.")
        pending.pop(idx)
    return out

def cut_basis(profiles,x,side,depth,top):
    area=Q=0
    for t in profiles:
        # Exact knot side, with small numerical rounding tolerance.
        j=bisect_left(t["x"],x-1e-7)-1 if side=="Before" else bisect_right(t["x"],x+1e-7)-1
        j=max(0,min(len(t["cos"])-1,j))
        ap=t["area"]*t["cos"][j]
        dp=float(np.interp(x,t["x"],t["v"]))*1000
        area+=ap;Q+=ap*(dp if top else depth-dp)
    return area,Q/area

def solve(block,area,dp,le,fpe,fpy,fc,pu,phi):
    """Pu compression positive; solve C - T = Pu/phi. Units mm, MPa, kN."""
    alpha,beta=stress_block(fc);pn=pu/phi
    if not 0<dp<=block.depth or not 0<fpe<=fpy or min(area,le,phi)<=0:return None
    def at(c):
        fps=min(fpy,fpe+K_UNBONDED*(dp-c)/le)
        ac,zc=block.integrate(beta*c)
        C=alpha*fc*ac/1000;T=area*fps/1000
        return dict(c=c,a=beta*c,fps=fps,Ac=ac,zc=zc,C=C,T=T,residual=C-T-pn)
    lo=0.;hi=dp
    if at(lo)["residual"]>=0 or at(hi)["residual"]<=0:return None
    for _ in range(48):
        m=(lo+hi)/2
        if at(m)["residual"]<0:lo=m
        else:hi=m
    r=at((lo+hi)/2)
    r["Mr"]=phi*(r["T"]*(dp-block.centroid)+r["C"]*(block.centroid-r["zc"]))/1000
    return r

def bound_capacity(lo,hi,d0,dp,phi):
    # T nonincreasing and C, compression centroid nondecreasing with c.
    # Rectangle bound for all axial states in the interval, not a coincidence.
    return phi*(min(lo["T"]*(dp-d0),hi["T"]*(dp-d0))+
                min(C*(d0-z) for C in (lo["C"],hi["C"]) for z in (lo["zc"],hi["zc"])))/1000

def capacity_credit(block, area, dp, le, fpe, fpy, fc, pu_lo, pu_hi, phi, lo, hi, bound):
    """A displayable conservative credit, not a full-section strength claim.

    No tension-side root (c >= dp) is distinguished from other unsupported
    axial states. In either case D/C remains unresolved for demanded faces.
    A zero credit marks the absence of a demonstrated positive bound, not
    an assertion that actual section strength is zero.
    """
    if lo is not None and hi is not None:
        return (bound,"POSITIVE PT-ONLY BOUND") if bound>0 else (0.,"ZERO CREDIT — nonpositive PT-only bound")
    if not 0<dp<=block.depth:return None,"UNRESOLVED — invalid tensile depth"
    alpha,beta=stress_block(fc)
    ac,_=block.integrate(beta*dp)
    for pu,sol in ((pu_lo,lo),(pu_hi,hi)):
        if sol is not None:continue
        r0=-area*min(fpy,fpe+K_UNBONDED*dp/le)/1000-pu/phi
        rd=alpha*fc*ac/1000-area*fpe/1000-pu/phi
        if r0>=0 or rd>0:return None,"UNRESOLVED — no valid axial equilibrium"
    return 0.,"ZERO CREDIT — no root in tensile branch c < dp"


def _components(rows):
    steps={r["StepType"]:r for r in rows}
    if len(steps)==len(rows)==1 and set(steps)=={""} and rows[0]["SourceState"]==SOURCE_STATE_SINGLE:
        return rows[0],rows[0],"SINGLE STATE"
    if len(rows)==2 and set(steps)=={"Min","Max"} and all(r["SourceState"]==SOURCE_STATE_COMPONENT_ENVELOPE for r in rows):
        a,b=steps["Min"],steps["Max"]
        if any(a[k]>b[k] for k in ("P","M2","M3")):raise ValueError("Inverted component envelope.")
        return a,b,"INDEPENDENT COMPONENT BOUND"
    raise ValueError("Unsupported or incomplete ULS source state.")

def evaluate(project,cfg):
    missing=[label for k,label in (("run_reference","analysis source reference"),("pt_basis","strength/PT basis"),("geometry_reference","geometry applicability"),("fpe_reference","effective stress reference")) if not str(cfg.get(k,"") or "").strip()]
    if cfg.get("confirmed") is not True:missing.insert(0,"engineer confirmation")
    if missing:raise ValueError("Confirm ULS basis; missing: "+", ".join(missing)+".")
    pr=project["project"];code=str(pr.get("design_code",""))
    if "AASHTO" not in code or "2020" not in code or "unbonded" not in str(pr.get("tendon_system","")).lower() or "external" not in str(pr.get("tendon_system","")).lower():
        raise ValueError("Restricted to AASHTO 2020 external/unbonded post-tensioning.")
    src,L,cuts,model=review_sources(project);sec=section_basis(project)
    if cfg.get("auto_basis") is not None:
        from core.design_autofill import validate_auto_basis
        validate_auto_basis(project,cfg,src,L,model)
    a,b=_finite(cfg.get("start_m"),"start"),_finite(cfg.get("end_m"),"end")
    if not 0<=a<b<=L+1e-8:raise ValueError("Review interval outside imported extent.")
    if cfg.get("normal_weight") is not True or cfg.get("simple_span") is not True:raise ValueError("Confirm normal-weight concrete and a simply supported span with full-span anchorages (Ns=0).")
    sign=cfg.get("m3_sign")
    if sign not in (-1,1):raise ValueError("Confirm CSI M3 sign.")
    m=project["materials"];fc=_finite(m["fc_mpa"],"fc");fpy=_finite(m["fpy_mpa"],"fpy");fpu=_finite(m["fpu_mpa"],"fpu")
    if not 0<fpy<=fpu:raise ValueError("Invalid prestressing steel fpy/fpu.")
    alpha,beta=stress_block(fc)
    # Retain the existing restricted geometric scope gate, not a resistance
    # multiplier. The hollow-column factor is not a general girder factor.
    wall_reduction(cfg.get("wall_slenderness"))
    phi=PHI;wall=1.0
    mode=cfg.get("fpe_mode")
    fpe=linked_fpe(project) if mode=="linked_minimum" else _finite(cfg.get("fpe_mpa"),"reviewed fpe") if mode=="manual" else None
    if fpe is None or not 0<fpe<=fpy:raise ValueError("Current positive effective stress ≤ fpy required; no legacy fpe substitution.")
    poly=section_loop_polygons(normalize_coordinate_rows(project["section"]["coordinate_rows"],coordinate_unit="mm"))
    if not all(_mirror_polygon(p,sec["cx_mm"]) for p in poly["outer"]+poly["hole"]):raise ValueError("Section is not symmetric about its vertical centroidal axis; uniaxial route blocked.")
    blocks={side:CompressionBlock(poly["outer"][0],poly["hole"],side=="Top") for side in ("Top","Bottom")}
    for side,block in blocks.items():
        expected=project["section"]["yt_from_top_m" if side=="Top" else "ycg_from_bottom_m"]*1000
        if not math.isclose(block.area/1e6,sec["A_m2"],rel_tol=1e-7) or not math.isclose(block.centroid,expected,abs_tol=.001):
            raise ValueError("Compression polygon integration does not reconcile with adopted geometry.")
    refs={side:ClippedSection(poly["outer"][0],poly["hole"],side=="Top") for side in ("Top","Bottom")}
    for side,ref in refs.items():
        if not math.isclose(ref.area,blocks[side].area,rel_tol=1e-8,abs_tol=.05) or not math.isclose(ref.centroid,blocks[side].centroid,abs_tol=1e-5):
            raise ValueError("Flexure numerical audit: full net section differs.")
    audit=new_summary()
    depth=blocks["Top"].depth
    profiles=build_profiles(model,L,depth,fpu);le=max(t["length"] for t in profiles)*1000
    if fpe>min(_finite(t["jacking_stress_mpa"],"jacking stress") for t in model["tendons"])+1e-8:raise ValueError("Reviewed fpe exceeds imported jacking stress.")
    cases=sorted({r["OutputCase"] for r in src["records"]});selected=cfg.get("cases",[])
    if not selected or len(selected)!=len(set(selected)) or not set(selected)<=set(cases):raise ValueError("Select one or more actual factored strength cases.")
    groups=defaultdict(list)
    for r in src["records"]:
        x=float(r["Distance"])
        if a-1e-8<=x<=b+1e-8 and r["OutputCase"] in selected:groups[(r["OutputCase"],int(r["SectCutNum"]),x,r["LocType"])].append(r)
    included={(cut,x,side) for _,cut,x,side in groups}
    if len(included)<2:raise ValueError("Review at least two actual cuts.")
    rows=[];capacity_rows=[];cache={}
    for (case,cut,x,side),rr in sorted(groups.items()):
        lo,hi,source=_components(rr)
        plo,phi_ax=-float(hi["P"]),-float(lo["P"])
        for face,s in (("Top",sign),("Bottom",-sign)):
            moment=max(s*float(lo["M3"]),s*float(hi["M3"]))
            mu=moment if moment>=0 else None;block=blocks[face]
            key=(cut,x,side,face,plo,phi_ax)
            if key not in cache:
                ap,dp=cut_basis(profiles,x,side,depth,face=="Top")
                rl=solve(block,ap,dp,le,fpe,fpy,fc,plo,phi)
                rh=rl if plo==phi_ax else solve(block,ap,dp,le,fpe,fpy,fc,phi_ax,phi)
                mr=None if rl is None or rh is None else bound_capacity(rl,rh,block.centroid,dp,phi)
                # Recompute the geometry and equilibrium arithmetic at each
                # distinct endpoint independently, including unresolved roots.
                params=dict(area=ap,dp=dp,le=le,fpe=fpe,fpy=fpy,fc=fc,phi=phi,alpha=alpha,beta=beta,k=K_UNBONDED)
                al=audit_endpoint(refs[face],rl,audit,pu=plo,**params)
                ah=al if plo==phi_ax else audit_endpoint(refs[face],rh,audit,pu=phi_ax,**params)
                audit_bound(al,ah,refs[face],dp,phi,mr,audit)
                credit,cap_status=capacity_credit(block,ap,dp,le,fpe,fpy,fc,plo,phi_ax,phi,rl,rh,mr)
                cache[key]=(ap,dp,rl,rh,mr,credit,cap_status)
            ap,dp,rl,rh,mr,credit,cap_status=cache[key]
            ratio=mu/mr if mu is not None and mr is not None and mr>0 else None
            status="NO DEMAND — D/C N/A" if mu is None else "NO POSITIVE CAPACITY IN SCOPE" if ratio is None else ("BOUND EXCEEDS — REVIEW" if source!="SINGLE STATE" else "PROJECTION EXCEEDS — REVIEW") if ratio>1 else "WITHIN φ=0.90 TRIAL — STRAIN REVIEW"
            # This is a geometric section strain indicator only, never an
            # external tendon net tensile strain or a verified phi decision.
            eps=[.003*(dp-q["c"])/q["c"] for q in (rl,rh) if q is not None]
            row={"Case":case,"Cut":cut,"Station (m)":x,"Side":side,"Compression face":face,"Source mode":source,
                "Pu min (kN)":plo,"Pu max (kN)":phi_ax,"Mu (kN·m)":mu,"|M2|max (kN·m)":max(abs(lo["M2"]),abs(hi["M2"])),
                "Mr bound (kN·m)":mr if mr is not None and mr>0 else None,"Mr credit (kN·m)":credit,"Resistance status":cap_status,"D/C":ratio,
                "φ trial":phi,"Section strain proxy min":min(eps) if len(eps)==2 else None,
                "1.33 Mu screen":"SATISFIED — SCREEN ONLY" if ratio is not None and mr>=1.33*mu else "Mcr / APPLICABILITY REVIEW",
                "Status":status,"Aps projected (mm²)":ap,"dp (mm)":dp,"d0 (mm)":block.centroid,
                "P min Excel row":int(hi["SourceRow"]),"P max Excel row":int(lo["SourceRow"]),"M3 Excel row":int((hi if s==1 else lo)["SourceRow"]),
                "low":rl,"high":rh}
            capacity_rows.append(row)
            if mu is not None:rows.append(row)
    summaries=[]
    for case in selected:
        rr=[r for r in rows if r["Case"]==case]
        if { (r["Cut"],r["Station (m)"],r["Side"]) for r in rr}!=included:raise ValueError("Incomplete selected case coverage.")
        gov=max(rr,key=lambda r:math.inf if r["D/C"] is None else r["D/C"])
        summaries.append(dict(Case=case,Cuts=len(included),**{"No solution":sum(r["D/C"] is None for r in rr),"Exceeds":sum(r["D/C"] is not None and r["D/C"]>1 for r in rr),"Max |M2| (kN·m)":max(r["|M2|max (kN·m)"] for r in rr),"Governing station (m)":gov["Station (m)"],"D/C":gov["D/C"],"Status":gov["Status"],"governing":gov}))
    return dict(policy=POLICY,config=deepcopy(cfg),source_fingerprint=source_fingerprint(project),span_m=L,included_cuts=len(included),total_cuts=len(cuts),excluded_cases=[c for c in cases if c not in selected],rows=rows,capacity_rows=capacity_rows,summaries=summaries,fpe=fpe,fpy=fpy,fc=fc,alpha=alpha,beta=beta,phi=PHI,phi_w=wall,phi_basis="CONDITIONAL TENSION-CONTROLLED TRIAL — strain classification not verified",le_mm=le,area_mm2=sum(t["area"] for t in profiles),tendon_count=len(profiles),numerical_audit=audit,section_outline=poly,limitations=LIMITATIONS)

def save_review(project,cfg):
    r=evaluate(project,cfg)
    project["uls_flexure_review"]={"policy":POLICY,"config":deepcopy(cfg),"source_fingerprint":r["source_fingerprint"],"config_fingerprint":_hash(cfg)}
    return r

def confirmed_basis(project):
    """Fingerprint gate only; does not evaluate the saved configuration."""
    rec=project.get("uls_flexure_review")
    if not rec:return None,'NOT EVALUATED'
    try:
        if rec["policy"] not in (POLICY,LEGACY_POLICY) or rec["config_fingerprint"]!=_hash(rec["config"]) or rec["source_fingerprint"]!=source_fingerprint(project):
            return None,'STALE — RECONFIRM SOURCES'
        return _hash({"record":rec,"current_trial_policy":POLICY}),"CONFIRMED BASIS"
    except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError,IndexError):return None,'STALE / INVALID — REVIEW REQUIRED'


def current_review(project):
    token,state=confirmed_basis(project)
    if token is None:return None,state
    try:
        rec=project.get("uls_flexure_review")
        r=evaluate(project,rec["config"])
        return r,'ULS P–M3 REVIEW CURRENT'
    except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError,IndexError):return None,'STALE / INVALID — REVIEW REQUIRED'
