"""Numerical cross-checks; not independent verification of the engineering model.

The main stress solver uses coefficient signs and a matrix solve. This audit
enumerates the force-box corners using a closed-form 2x2 inertia inverse.
The displacement audit enumerates signed ordinate/support combinations.
"""
from itertools import product
from math import fsum, isclose, isfinite


def _check(actual, expected, label):
    if not isfinite(actual) or not isfinite(expected) or not isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-9):
        raise ValueError(f"Serviceability numeric audit mismatch: {label}. Recheck calculation.")


def stress_audit(rows, basis, m2, m3, result):
    components=("P", "M2", "M3")
    low=next((r for r in rows if r["StepType"] in ("", "Min")))
    high=next((r for r in rows if r["StepType"] in ("", "Max")))
    vectors=list(product(*(sorted({float(low[k]), float(high[k])}) for k in components)))
    a, ix, iy, ixy=(basis[k] for k in ("A_m2","I33_m4","I22_m4","Ixy_m4"))
    det=ix*iy-ixy*ixy
    def coeff(v):
        x=(v[0]-basis["cx_mm"])/1000; y=(v[1]-basis["cy_mm"])/1000
        return (1/a/1000, m2*(ix*x-ixy*y)/det/1000, m3*(iy*y-ixy*x)/det/1000)
    verts=basis["verts_mm"]
    values=[(v,[fsum(c*f for c,f in zip(coeff(v),w)) for w in vectors]) for v in verts]
    errors=[]
    ymax=max(v[1] for v in verts); ymin=min(v[1] for v in verts)
    for scope in ("Stress","Top","Bottom"):
        selected=values if scope=="Stress" else [(v,vs) for v,vs in values if abs(v[1]-(ymax if scope=="Top" else ymin))<=1e-6]
        for name,fn in (("min",min),("max",max)):
            expected=fn(n for _,vs in selected for n in vs)
            actual=result[f"{scope} {name} (MPa)"]
            _check(actual,expected,f"{scope} {name}")
            errors.append(abs(actual-expected))
    for name in ("min","max"):
        tr=result[f"{name}_trace"]
        v=[tr["x_mm"],tr["y_mm"]]
        if v not in verts:raise ValueError("Stress trace vertex not in adopted geometry.")
        q=coeff(v)
        for k,c in zip(components,q):
            _check(tr["coefficients_mpa"][k],c,"stress coefficient")
            if not any(r["SourceRow"]==tr["source_rows"][k] and float(r[k])==tr["components"][k] for r in rows):
                raise ValueError("Stress trace does not match source component row.")
        _check(fsum(c*tr["components"][k] for c,k in zip(q,components)),result[f"Stress {name} (MPa)"],"stress substitution")
    return {"vertex_corner_checks":len(verts)*len(vectors),"max_abs_error_mpa":max(errors)}


def criteria_governing(rows):
    """Separate normalized criteria from zero-tension excess (MPa)."""
    output=[]
    for stage in ("transfer","service"):
        rr=[r for r in rows if r["Stage"]==stage]
        for field,criterion,unit in [
            ("Compression D/C","Compression","D/C"),
            ("Tension D/C","Tension (positive allowable)","D/C"),
            ("Zero tension excess (MPa)","Zero tension","MPa")]:
            eligible=[r for r in rr if r[field] is not None]
            if not eligible:continue
            g=max(eligible,key=lambda r:r[field])
            v=g[field]
            def exceeds(r):
                if field=="Compression D/C":return r["Stress min (MPa)"] < -r["Compression limit (MPa)"]-1e-9
                return r["Stress max (MPa)"] > r["Tension limit (MPa)"]+1e-9
            output.append({"Stage":stage,"Criterion":criterion,"Value":v,"Unit":unit,
                "Case":g["Case"] if v>0 else "—","Station (m)":g["Station (m)"] if v>0 else None,
                "Cut":g["Cut"] if v>0 else None,"Side":g["Side"] if v>0 else "—",
                "Status":"EXCEEDS — REVIEW" if any(exceeds(r) for r in eligible) else "WITHIN ENTERED CRITERION"})
    return output


def displacement_audit(source_rows,result,config,limit):
    rows=result["rows"]
    if len(rows)!=len(source_rows):raise ValueError("Displacement audit sample coverage mismatch.")
    left,right=source_rows[0],source_rows[-1]
    def bounds(r):return sorted({r["lo_mm"],r["hi_mm"]})
    errors=[];lows=[];highs=[];count=0
    for i,(r,out) in enumerate(zip(source_rows,rows)):
        if any(out[k]!=v for k,v in r.items()):raise ValueError("Displacement audit source trace mismatch.")
        t=(r["x_m"]-config["start_m"])/(config["end_m"]-config["start_m"])
        _check(out["t"],max(0,min(1,t)),"station fraction")
        if config["basis"]=="chord":
            if i in (0,len(rows)-1):vals=[0.]
            else:
                vals=[fsum((u,-(1-t)*l,-t*h)) for u,l,h in product(bounds(r),bounds(left),bounds(right))]
        else:vals=bounds(r)
        lo,hi=min(vals),max(vals);count+=len(vals)
        for k,v in (("review_lo_mm",lo),("review_hi_mm",hi)):
            _check(out[k],v,"displacement bound")
            errors.append(abs(out[k]-v))
        lows.append(lo);highs.append(hi)
    dn=max(0,-min(lows));up=max(0,max(highs))
    _check(result["down_mm"],dn,"downward maximum")
    _check(result["up_mm"],up,"upward maximum")
    demand=dn if config["direction"]=="downward" else max(dn,up)
    _check(result["demand_mm"],demand,"selected displacement demand")
    if result["role"]=="live":_check(result["dc"],demand/limit,"LL utilization")
    return {"sample_checks":len(rows),"corner_checks":count,"max_abs_error_mm":max(errors)}
