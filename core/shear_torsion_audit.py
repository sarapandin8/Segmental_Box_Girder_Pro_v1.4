"""Independent arithmetic/source checks of the EXISTING limited Chapter 7 models.

Not an independent code solution, full FE analysis, nonlinear contact solution,
or approval of any engineer-entered geometry, compression, or resistance basis.
"""
from collections import defaultdict
from itertools import product
from math import cos, radians, isclose, isfinite, sqrt, fsum
from core.fea_results import SOURCE_STATE_SINGLE, SOURCE_STATE_COMPONENT_ENVELOPE

KIP_KN = 4.4482216152605
IN_MM = 25.4
KSI_MPA = 6.894757293168


def equal(a, b, label, *, atol=1e-8):
    if not (isfinite(a) and isfinite(b) and isclose(a, b, rel_tol=2e-9, abs_tol=atol)):
        raise ValueError("Chapter 7 numerical audit: " + label + " mismatch.")
    return abs(a-b)


def group_key(r):
    return (r["OutputCase"], int(r["SectCutNum"]), float(r["Distance"]), r["LocType"])


def result_key(r):
    return (r["case"], r["cut"], r["x_m"], r["side"])


def groups(records):
    out = defaultdict(list)
    for r in records:
        out[group_key(r)].append(r)
    if not out:
        raise ValueError("Chapter 7 numerical audit: missing force groups.")
    return out


def corners(rs, fields):
    """Enumerate independent component corners; never assert concurrency."""
    steps = {r["StepType"]: r for r in rs}
    if len(steps) != len(rs) or len({r["SourceRow"] for r in rs}) != len(rs):
        raise ValueError("Chapter 7 numerical audit: duplicate source state.")
    if set(steps) == {""} and rs[0]["SourceState"] == SOURCE_STATE_SINGLE:
        values = [tuple(float(rs[0][k]) for k in fields)]
    elif set(steps) == {"Min", "Max"} and all(r["SourceState"] == SOURCE_STATE_COMPONENT_ENVELOPE for r in rs):
        bounds = [(float(steps["Min"][k]), float(steps["Max"][k])) for k in fields]
        if any(a > b for a,b in bounds):
            raise ValueError("Chapter 7 numerical audit: inverted component envelope.")
        values = list(product(*bounds))
    else:
        raise ValueError("Chapter 7 numerical audit: invalid source-state contract.")
    if not all(isfinite(v) for row in values for v in row):
        raise ValueError("Chapter 7 numerical audit: nonfinite force.")
    return values


def member_audit(records, c, result, depth_mm):
    """Recompute member results in US customary units; compare mapped SI data."""
    c={**c,**{k:float(c[k]) for k in ("fpc_min_mpa","phi","bv_total_mm","be_min_mm","ao_min_m2","ph_max_m","dv_min_mm","shortest_dimension_mm","start_m","end_m")}}
    fc = result["fc_mpa"]/KSI_MPA
    fy = result["fy_mpa"]/KSI_MPA
    fpc = c["fpc_min_mpa"]/KSI_MPA
    phi = c["phi"]
    bv = c["bv_total_mm"]/IN_MM
    be = c["be_min_mm"]/IN_MM
    ao = c["ao_min_m2"]*1e6/IN_MM**2
    ph = c["ph_max_m"]*1000/IN_MM
    d = .8*depth_mm/IN_MM
    k = min(2., 1+fpc/(.0632*sqrt(fc)))
    vc = .0632*k*sqrt(fc)*bv*d
    cap = .379*sqrt(fc)*bv*d
    limit = .474*sqrt(fc)
    avmin = max(.0316*sqrt(fc)*bv/(2*fy), .4/12*max(1.,60/fy))
    spacing = min(.4*c["dv_min_mm"]/IN_MM,12.,.5*c["shortest_dimension_mm"]/IN_MM)
    for field,value in (
        ("k",k),("vc_kn",vc*KIP_KN),("vn_cap_kn",cap*KIP_KN),
        ("dimension_limit_mpa",limit*KSI_MPA),("d_mm",d*IN_MM),
        ("av_min_web_mm2_mm",avmin*IN_MM),("spacing_screen_mm",spacing*IN_MM)):
        equal(result[field],value,"member "+field,atol=1e-6)
    source = groups([r for r in records if c["start_m"]-1e-6<=float(r["Distance"])<=c["end_m"]+1e-6])
    mapped = {result_key(r):r for r in result["rows"]}
    if len(mapped)!=len(result["rows"]) or set(mapped)!=set(source):
        raise ValueError("Chapter 7 numerical audit: member case/cut coverage mismatch.")
    expected = {}
    deltas = defaultdict(float)
    n_corners = 0
    for key,rs in source.items():
        vals = corners(rs,("V2","T","V3"))
        n_corners += len(vals)
        vmax,tmax,lmax = [max(abs(v[i]) for v in vals) for i in range(3)]
        trial = []
        for v,t,l in vals:
            v=abs(v)/KIP_KN
            t=abs(t)*1000/(KIP_KN*IN_MM)
            av=max(avmin,(v/phi-vc)/(2*fy*d))
            at=t/(2*phi*ao*fy)
            stress=v/(bv*d)+t/(2*ao*be)
            trial.append(dict(v_cap_dc=v/(phi*cap),dimension_dc=stress/limit,
                              dimension_mpa=stress*KSI_MPA,av_web_mm2_mm=av*IN_MM,
                              at_mm2_mm=at*IN_MM,web_combined_mm2_mm=(av+at)*IN_MM,
                              al_mm2=at*ph*IN_MM**2))
        e={k:max(q[k] for q in trial) for k in trial[0]}
        e.update(vu_kn=vmax,tu_knm=tmax,v3_kn=lmax)
        row=mapped[key]
        for f,v in e.items():
            deltas[f]=max(deltas[f],equal(row[f],v,"member "+f,atol=1e-6))
        mode="SINGLE" if len(rs)==1 else "COMPONENT BOUND"
        if row["source_mode"]!=mode:
            raise ValueError("Chapter 7 numerical audit: member source mode mismatch.")
        for symbol,field in (("v","V2"),("t","T")):
            src=[r for r in rs if r["SourceRow"]==row[symbol+"_row"] and (r["StepType"] or "Single")==row[symbol+"_step"]]
            if len(src)!=1:
                raise ValueError("Chapter 7 numerical audit: member source trace mismatch.")
            equal(float(src[0][field]),row[symbol+"_signed_kn"+("m" if symbol=="t" else "")],"signed "+field)
            equal(abs(float(src[0][field])),vmax if symbol=="v" else tmax,"governing "+field)
        expected[key]=e
    checks={"Concrete shear cap":"v_cap_dc","Section dimensions":"dimension_dc",
            "Shear per web Av/s":"av_web_mm2_mm","Torsion per wall At/s":"at_mm2_mm",
            "Combined each web":"web_combined_mm2_mm","Additional perimeter Al":"al_mm2",
            "Lateral shear (not checked)":"v3_kn"}
    for label,field in checks.items():
        highest=max(e[field] for e in expected.values())
        equal(result["requirements"][field],highest,"member governing "+field,atol=1e-6)
        g=result["governing"][label]
        if result_key(g) not in expected or g!=mapped[result_key(g)]:
            raise ValueError("Chapter 7 numerical audit: governing member trace mismatch.")
        equal(expected[result_key(g)][field],highest,"member governing location "+field,atol=1e-6)
    provided=result["provided"]
    if provided is not None:
        for field,num,den in (
            ("web_dc","web_combined_mm2_mm","web_available_mm2_mm"),
            ("flange_dc","at_mm2_mm","flange_available_mm2_mm"),
            ("al_dc","al_mm2","al_available_mm2")):
            equal(provided[den],float(c[den]),"provided "+den)
            equal(provided[field],max(r[num] for r in expected.values())/float(c[den]),field)
        equal(provided["provided_spacing_mm"],float(c["provided_spacing_mm"]),"provided spacing")
        equal(provided["spacing_dc"],float(c["provided_spacing_mm"])/(spacing*IN_MM),"spacing D/C")
    if (provided is not None)!=(c.get("compare_reinforcement") is True):
        raise ValueError("Chapter 7 numerical audit: reinforcement comparison mismatch.")
    return {"method":"US customary conversion + independent component corners",
            "case_cut_checks":len(source),"corner_checks":n_corners,
            "max_dc_difference":max(deltas["v_cap_dc"],deltas["dimension_dc"]),
            "max_steel_rate_difference":max(deltas[f] for f in ("av_web_mm2_mm","at_mm2_mm","web_combined_mm2_mm")),
            "max_al_difference_mm2":deltas["al_mm2"]}


def joint_demand_audit(records, c, extrema, demand):
    """Global maxima remain the design screen. Local bounds are diagnostics."""
    source=groups(records)
    g2=float(c["g2"])/cos(radians(float(c["theta_max_deg"])))
    gt=float(c["web_length_max_m"])/(2*float(c["ao_min_m2"]))
    g3=float(c["g3"])
    results=[]; n=0
    # Separate maxima and signed source trace.
    for field in ("V2","T","V3"):
        e=extrema["components"][field]
        equal(e["absolute"],max(abs(float(r[field])) for r in records),"joint global "+field)
        src=[r for r in records if group_key(r)==(e["case"],e["cut"],e["x_m"],e["side"]) and
             r["SourceRow"]==e["row"] and (r["StepType"] or "Single")==e["step"]]
        if len(src)!=1:
            raise ValueError("Chapter 7 numerical audit: joint source trace mismatch.")
        equal(float(src[0][field]),e["signed"],"joint signed "+field)
        equal(abs(e["signed"]),e["absolute"],"joint extrema "+field)
    expected=fsum([g2*extrema["components"]["V2"]["absolute"],gt*extrema["components"]["T"]["absolute"],
                   g3*extrema["components"]["V3"]["absolute"]])
    delta=equal(demand,expected,"joint global demand",atol=1e-6)
    for (case,cut,x,side),rs in sorted(source.items()):
        vals=corners(rs,("V2","T","V3"))
        n+=len(vals)
        bound=max(fsum((g2*abs(v),gt*abs(t),g3*abs(l))) for v,t,l in vals)
        if bound>demand+max(1e-6,1e-9*demand):
            raise ValueError("Chapter 7 numerical audit: global joint bound below local bound.")
        results.append(dict(case=case,cut=cut,x_m=x,side=side,mode="SINGLE" if len(rs)==1 else "COMPONENT BOUND",bound_kn=bound))
    gov=max(results,key=lambda r:r["bound_kn"])
    return dict(case_cut_checks=len(results),corner_checks=n,global_difference_kn=delta,
                local_governing=gov,global_margin_kn=max(0.,demand-gov["bound_kn"]),rows=results)


def contact_corner_check(rs,basis,m2_sign,m3_sign,compression_min,compression_max):
    """Independent closed-form stress gradients and explicit load corners."""
    a,ix,iy,ixy=(basis[k] for k in ("A_m2","I33_m4","I22_m4","Ixy_m4"))
    det=ix*iy-ixy**2
    vals=corners(rs,("P","M2","M3"))
    low=float("inf");high=-float("inf")
    for p,m2,m3 in vals:
        gx=(ix*m2_sign*m2-ixy*m3_sign*m3)/det
        gy=(iy*m3_sign*m3-ixy*m2_sign*m2)/det
        for x,y in basis["verts_mm"]:
            stress=-(p/a+gx*(x-basis["cx_mm"])/1000+gy*(y-basis["cy_mm"])/1000)/1000
            low=min(low,stress);high=max(high,stress)
    delta=max(equal(compression_min,low,"joint contact minimum"),equal(compression_max,high,"joint contact maximum"))
    return len(vals)*len(basis["verts_mm"]),delta


def resistance_audit(result,c,geometry):
    """Check factored comparison and area bookkeeping, not effective area physics."""
    if result is None:return 0
    t=result
    if t["legacy"]:
        q=t["legacy"]
        stress=sqrt(geometry["drawing_fc_mpa"])*(.9961+.2048*t["min_compression_mpa"])
        equal(q["key_stress_mpa"],stress,"key stress")
        equal(q["phi_key"],float(c["phi_key"]),"key phi")
        equal(q["eta_group"],float(c["eta_group"]),"key group factor")
        equal(q["smooth_friction_kn"],0.,"smooth friction")
        for side in ("left","right"):
            area=q[side+"_area_m2"]
            geometrical=geometry["web_base_area_m2"]*geometry[side+"_keys"]/(geometry["left_keys"]+geometry["right_keys"])
            equal(q[side+"_geometric_area_m2"],geometrical,side+" footprint")
            if not 0<area<=geometrical+1e-9:
                raise ValueError("Chapter 7 numerical audit: key effective area outside footprint.")
            equal(area,min(float(c[side+"_effective_area_m2"]),geometrical),side+" effective area")
            nominal=area*1e6*stress/1000
            equal(q[side+"_nominal_kn"],nominal,side+" nominal key resistance")
            equal(t[side+"_kn"],nominal*float(c["phi_key"])*float(c["eta_group"]),side+" factored key resistance")
    else:
        for side in ("left","right"):
            equal(t[side+"_kn"],float(c[side+"_r_kn"]),side+" external resistance")
    return 2
