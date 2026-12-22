"""Read-only, same-station PT response review for straight-segment tendons.

The concrete-only section resultant is not the tendon force. A signed balance
is a diagnostic only: other axial reactions, constraints, element inclusion and
section discretization have not been established. No loss/factor is fitted.
"""
import numpy as np
from core.tendon_response_audit import tendon_arc_length, integrate
from core.section_force_handoff import read_section_cases

# Export distances are rounded to 4 decimals, section stations to 5.
SNAP_M = .00011
FEATURE_TOL_M = .02

def _geometry(t):
    tendon_arc_length(t)  # strict domain and linear segment gate
    v,h=t["vertical_profile"],t["horizontal_profile"]
    x=np.unique([float(r["x_m"]) for r in v+h])
    y=np.interp(x,[r["x_m"] for r in h],[r["horiz_off_m"] for r in h])
    z=np.interp(x,[r["x_m"] for r in v],[r["dp_top_m"] for r in v])
    d=np.diff(np.column_stack((x,y,z)),axis=0)
    lengths=np.linalg.norm(d,axis=1)
    u=d/lengths[:,None]
    arc=np.r_[0.,np.cumsum(lengths)]
    angles=np.arctan2(np.linalg.norm(np.cross(u[:-1],u[1:]),axis=1),np.sum(u[:-1]*u[1:],axis=1))
    features=[(float(x[0]),"ANCHOR",None),*( (float(st),"INFERRED BEND",float(a)) for st,a in zip(x[1:-1],angles) if a>1e-6 ),(float(x[-1]),"ANCHOR",None)]
    return x,arc,u[:,0],features

def _limits(x, values, q, side, *, snap=SNAP_M):
    """Exact repeated station retains side; interpolate only between nodes."""
    if side not in ("Before","After"): raise ValueError("Invalid side.")
    if q<x[0]-snap or q>x[-1]+snap: raise ValueError("Force station outside export.")
    i=int(np.searchsorted(x,q))
    neighbors=[j for j in (i-1,i) if 0<=j<len(x)]
    near=min(neighbors,key=lambda j:abs(x[j]-q))
    if abs(x[near]-q)<=snap:
        node=x[near]
        j=np.searchsorted(x,node,side="left" if side=="Before" else "right")-(side=="After")
        return float(values[j]),True
    if i<=0 or i>=len(x): raise ValueError("Force interpolation outside export.")
    f=(q-x[i-1])/(x[i]-x[i-1])
    return float(values[i-1]+f*(values[i]-values[i-1])),False

def _profile(t, profile):
    x,arc,cos,features=_geometry(t)
    rows=profile["rows"]
    d=np.array([r["Distance (m)"] for r in rows],float)
    f=np.array([r["PT-only (kN)"] for r in rows],float)
    if len(d)<2 or not np.isfinite(np.r_[d,f]).all() or np.any(f<=0) or abs(d[0])>1e-6 or np.any(np.diff(d)<0):
        raise ValueError("Invalid positive PT-only force profile.")
    if np.max(np.unique(d,return_counts=True)[1])>2 or abs(d[-1]-arc[-1])>max(.005,1e-5*arc[-1]):
        raise ValueError("Tendon response arc mismatch.")
    # Map actual measured arc to adopted station, not a length-ratio stretch.
    # End rounding is clipped only at anchor; explicit allowance recorded.
    sx=np.interp(d,arc,x)
    sx[d==d[-1]]=x[-1];sx[d==d[0]]=x[0]
    if np.max(np.unique(sx,return_counts=True)[1])>2:
        raise ValueError("Arc mapping collapses multiple response stations.")
    return dict(x=x,arc=arc,cos=cos,features=features,sx=sx,d=d,f=f,rows=rows,
                source=profile["source"],arc_delta=float(d[-1]-arc[-1]))

def _at(p,q,side,snap=SNAP_M):
    f,exact=_limits(p["sx"],p["f"],q,side,snap=snap)
    # Snap geometry vertices independently (rounding only).
    x=p["x"];i=int(np.argmin(abs(x-q)))
    if abs(x[i]-q)<=snap: q=x[i]
    j=int(np.clip(np.searchsorted(x,q,side="left" if side=="Before" else "right")-1,0,len(p["cos"])-1))
    return f,f*float(p["cos"][j]),exact

def _mean(p,a,b):
    # Union of force and geometry breakpoints. Use unsnapped interpolation for
    # integration; a rounding-scale separation is retained, not stretched.
    xx=np.unique(np.r_[a,b,p["sx"][(p["sx"]>a)&(p["sx"]<b)],p["x"][(p["x"]>a)&(p["x"]<b)]])
    out=np.zeros(2)
    for l,r in zip(xx[:-1],xx[1:]):
        fl=np.array(_at(p,l,"After",snap=1e-10)[:2]);fr=np.array(_at(p,r,"Before",snap=1e-10)[:2])
        out+=(r-l)*(fl+fr)/2
    return out/(b-a)

def _section_mean(x,p,a,b):
    xx=np.unique(np.r_[a,b,x[(x>a)&(x<b)]])
    return sum((r-l)*(_limits(x,p,l,"After",snap=1e-10)[0]+_limits(x,p,r,"Before",snap=1e-10)[0])/2 for l,r in zip(xx[:-1],xx[1:]))/(b-a)

def audit_spatial(data, model, batch, *, confirmed=False, cases=None):
    if confirmed is not True:
        raise ValueError("Confirm same isolated PT run, concrete-only cuts and straight aligned longitudinal station reference; no force equivalence is assumed.")
    tendons=model["tendons"]
    names={t["tendon"] for t in tendons}
    if not names or len(names)!=len(tendons) or names!=set(batch["profiles"]):
        raise ValueError("All adopted tendons require a validated batch response.")
    pp={t["tendon"]:_profile(t,batch["profiles"][t["tendon"]]) for t in tendons}
    L=float(next(iter(pp.values()))["x"][-1])
    if any(abs(p["x"][-1]-L)>1e-6 for p in pp.values()):
        raise ValueError("Tendon station extents differ.")
    section=read_section_cases(data,model["active_bridge_object"],L,cases)
    keys=section["keys"]; x=np.array([k[1] for k in keys]); pc=section["values"]["PT"][:,0]
    if abs(x[-1]-L)>1e-4 or abs(x[0])>1e-5: raise ValueError("Section domain mismatch.")
    # Only actual endpoint rounding, not interior re-stationing.
    x[0]=0.;x[-1]=L
    cuts=[]
    for (cut,dist,side),q,pcon in zip(keys,x,pc):
        vals=[_at(p,float(q),side) for p in pp.values()]
        raw,proj,exact=np.sum(vals,axis=0)
        cuts.append({"Cut":cut,"Station (m)":dist,"Side":side,"Concrete P (kN)":float(pcon),
                     "Concrete compression (kN)":-float(pcon),"Tendon tension (kN)":float(raw),
                     "Projected tendon tension (kN)":float(proj),"Signed sum P + Tcos (kN)":float(proj+pcon),
                     "Exact response nodes":int(exact),"Interpolated tendons":len(pp)-int(exact)})
    jumps=[]
    for name,p in pp.items():
        for i in np.flatnonzero((np.diff(p["d"])==0)&(abs(np.diff(p["f"]))>1e-6)):
            q=float(p["sx"][i]); feature,kind,angle=min(p["features"],key=lambda a:abs(a[0]-q))
            match=abs(feature-q)<=FEATURE_TOL_M
            before,after=p["rows"][i:i+2]
            a,b=before["After Other Losses (kN)"],after["After Other Losses (kN)"]
            jumps.append({"Tendon":name,"Source":p["source"],"Station (m)":q,"Arc (m)":float(p["d"][i]),
                          "PT before (kN)":float(p["f"][i]),"PT after (kN)":float(p["f"][i+1]),
                          "PT jump (kN)":float(p["f"][i+1]-p["f"][i]),"Nominal jump (kN)":None if a is None or b is None else b-a,
                          "Nearest feature":kind if match else "NO NEAR GEOMETRY FEATURE",
                          "Feature station (m)":feature,"Offset (m)":q-feature,
                          "Bend angle (rad)":angle if match else None})
    zones=[]
    for label,a,b in [("Full span",0.,L),("Left 0–20%",0.,.2*L),("Interior 20–80%",.2*L,.8*L),("Right 80–100%",.8*L,L)]:
        raw,proj=np.sum([_mean(p,a,b) for p in pp.values()],axis=0)
        concrete=-_section_mean(x,pc,a,b)
        if concrete<=0: raise ValueError("Expected compressive mean concrete P in every review interval.")
        zones.append({"Interval":label,"From (m)":a,"To (m)":b,"Concrete compression (kN)":concrete,"Tendon tension (kN)":float(raw),
                      "Projected tendon tension (kN)":float(proj),"Signed sum P + Tcos (kN)":float(proj-concrete),
                      "Residual / compression (%)":float(100*(proj-concrete)/concrete)})
    return {"cuts":cuts,"zones":zones,"jumps":jumps,
            "arc_average_kn":sum(integrate(p["d"],p["f"]) for p in pp.values()),
            "max_arc_difference_m":max(abs(p["arc_delta"]) for p in pp.values()),
            "section_sha256":section["sha256"],"batch_sha256":batch["archive_sha256"],
            "direct":batch["direct"],"mirrored":batch["mirrored"],"review_only":True}
