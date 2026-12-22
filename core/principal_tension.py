"""Conservative gross-section web principal-tension screen, not a full plate/joint check.

Only reviewed symmetric single-cell prismatic B-regions. Engineer bounds effective
wall thickness, median shear-flow area, other local shear and transverse tension,
and selects the applicable service/transfer limits. All inputs refer to the
same actual cuts and concrete-only analysis as the longitudinal stress review.
"""
from collections import defaultdict
import math
import numpy as np
from core.section_geometry import section_loop_polygons, normalize_coordinate_rows
from core.fea_results import SOURCE_STATE_SINGLE, SOURCE_STATE_COMPONENT_ENVELOPE
from core.flexure_numeric_audit import ClippedSection
from core.aashto_units import KSI_TO_MPA

POLICY = "SLS-WEB-PRINCIPAL-BOUND-1"

def _number(v, label, *, positive=False, nonnegative=False):
    if isinstance(v, bool):
        raise ValueError(f"Invalid {label}.")
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"Enter {label}.") from None
    if not math.isfinite(x) or (positive and x <= 0) or (nonnegative and x < 0):
        raise ValueError(f"Invalid {label}.")
    return x

def _reference(cfg, key):
    value = cfg.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Principal tension: enter {key.replace('_', ' ')}.")
    return value.strip()

def geometry(project, basis):
    # Imported lazily: this shares the independently audited polygon integration
    # engine, not the ULS resistance model.
    from core.uls_flexure_review import CompressionBlock, _mirror_polygon
    loops = section_loop_polygons(normalize_coordinate_rows(project["section"]["coordinate_rows"], coordinate_unit="mm"))
    if len(loops["outer"]) != 1 or len(loops["hole"]) != 1:
        raise ValueError("Principal tension screen requires one outer polygon and one void.")
    outer, hole = loops["outer"][0], loops["hole"][0]
    cx, cy = basis["cx_mm"], basis["cy_mm"]
    if not all(_mirror_polygon(p, cx, tol=1e-4) for p in (outer, hole)) or abs(basis["Ixy_m4"]) > 1e-8*math.sqrt(basis["I33_m4"]*basis["I22_m4"]):
        raise ValueError("Principal tension screen requires a symmetric section about the vertical centroidal axis.")
    d = max(y for x,y in outer)-cy
    block=CompressionBlock(outer,[hole],True)
    audit=ClippedSection(outer,[hole],True)
    area,c=block.integrate(d); aa,ca=audit.integrate(d)
    q=area*(d-c); qa=aa*(d-ca)
    if q <= 0 or not math.isclose(q,qa,rel_tol=1e-9,abs_tol=1e-3):
        raise ValueError("Principal tension: first moment integration does not reconcile.")
    # Upper maximum of positive first moment over the full net section, at NA.
    # Guard plausible upper limits only; actual flow path and effective wall
    # thickness (incl. ducts) still require engineering evidence.
    outer_area=ClippedSection(outer,[],True).area
    ymin=min(y for x,y in outer); ymax=max(y for x,y in outer)
    width=max(x for x,y in outer)-min(x for x,y in outer)
    return {"Qmax_mm3":max(q,qa),"Q_audit_mm3":qa,"Q_difference_mm3":abs(q-qa),
            "I33_mm4":basis["I33_m4"]*1e12,"outer_area_mm2":outer_area,
            "width_mm":width,"depth_mm":ymax-ymin}

def principal_stress(sigma_x, sigma_y, tau):
    return (sigma_x+sigma_y)/2+math.hypot((sigma_x-sigma_y)/2,tau)

def _absolute_bounds(rows):
    steps={r["StepType"]:r for r in rows}
    if (len(steps)!=len(rows) or not (
        set(steps)=={""} and rows[0]["SourceState"]==SOURCE_STATE_SINGLE or
        set(steps)=={"Min","Max"} and all(r["SourceState"]==SOURCE_STATE_COMPONENT_ENVELOPE for r in rows)
    )):
        raise ValueError("Principal tension: inconsistent source group.")
    result={}
    for k in ("V2","V3","T"):
        vals=[(_number(r.get(k),k),int(r["SourceRow"])) for r in rows]
        if "Min" in steps and _number(steps["Min"].get(k),k)>_number(steps["Max"].get(k),k):
            raise ValueError(f"Principal tension: inverted {k} envelope.")
        v,row=max(vals,key=lambda a:abs(a[0]))
        result[k]=abs(v);result[k+"_source_row"]=row
    return result

LIMIT_PRESET = "aashto_2020_normal_weight"

def preset_limit(project, stage, normal_weight_confirmed):
    """AASHTO LRFD 9th Ed. Art. 5.9.2.3.3 limit in ksi, converted to MPa.
    Transfer uses the lower verified fci as a conservative early-age screen,
    not a claim that a transfer case represents every construction stage.
    Application and actual case definition must be confirmed separately.
    """
    if normal_weight_confirmed is not True:
        raise ValueError("Confirm normal-weight concrete (lambda = 1) for the principal-tension preset.")
    code=str(project["project"].get("design_code",""))
    if "AASHTO" not in code or "2020" not in code:
        raise ValueError("The principal-tension preset requires the AASHTO LRFD 2020 design basis.")
    if stage not in ("transfer","service"):
        raise ValueError("Invalid principal-tension preset stage.")
    material=project["materials"]
    fc=_number(material.get("fc_mpa"),"fc (MPa)",positive=True)
    fci=_number(material.get("fci_mpa"),"fci (MPa)",positive=True)
    if not 0<fci<=fc<=15*KSI_TO_MPA:
        raise ValueError("Principal-tension preset strength range: 0 < fci ≤ fc ≤ 15 ksi.")
    strength=fci if stage=="transfer" else fc
    ksi=strength/KSI_TO_MPA
    limit=0.110*math.sqrt(ksi)*KSI_TO_MPA
    # Independent direct SI form.
    if not math.isclose(limit,0.110*math.sqrt(KSI_TO_MPA)*math.sqrt(strength),rel_tol=1e-12):
        raise ValueError("Principal-tension criterion SI conversion does not reconcile.")
    return {"source":LIMIT_PRESET,"strength_field":"fci_mpa" if stage=="transfer" else "fc_mpa",
            "strength_mpa":strength,"strength_ksi":ksi,"lambda":1.0,"limit_mpa":limit,
            "clause":"AASHTO LRFD 2020 Art. 5.9.2.3.3; 0.110 lambda sqrt(fc in ksi), ksi; "+("conservative early-age fci substitution" if stage=="transfer" else "final-service fc")}

def evaluate(project, basis, src, stress_rows, cfg):
    if not cfg or cfg.get("enabled") is not True:
        return None
    if cfg.get("confirmed") is not True:
        raise ValueError("Confirm principal tension screening assumptions and bounds.")
    g=geometry(project,basis)
    t=_number(cfg.get("tmin_mm"),"minimum effective web thickness (mm)",positive=True)
    ao=_number(cfg.get("ao_min_m2"),"minimum enclosed median shear-flow area (m²)",positive=True)*1e6
    sy=_number(cfg.get("transverse_mpa"),"upper bound transverse tensile normal stress (MPa)",nonnegative=True)
    extra=_number(cfg.get("other_tau_mpa"),"additional absolute shear bound (MPa)",nonnegative=True)
    if t>=min(g["width_mm"]/2,g["depth_mm"]) or ao>=g["outer_area_mm2"]:
        raise ValueError("Principal tension: implausible entered effective thickness or median enclosed area.")
    geometry_ref=_reference(cfg,"geometry_reference")
    stress_ref=_reference(cfg,"additional_stress_reference")
    expected={(r["Stage"],r["Case"]) for r in stress_rows}
    limits={}
    for item in cfg.get("limits",[]):
        key=(item["Stage"],item["Case"])
        if key not in expected or key in limits:
            raise ValueError("Principal tension: case map does not match current SLS review.")
        raw=item.get("Limit (MPa)")
        ref=item.get("Reference") or ""
        route=item.get("limit_source","manual")
        if route==LIMIT_PRESET:
            if raw is not None:
                raise ValueError("Principal tension: preset cannot also have a manual limit.")
            if not isinstance(ref,str) or not ref.strip():
                raise ValueError("Principal tension: confirm actual case, material age and project criterion reference.")
            derived=preset_limit(project,key[0],cfg.get("normal_weight_confirmed"))
            limits[key]=(derived["limit_mpa"],derived["clause"]+"; case/age applicability: "+ref.strip(),derived)
        elif route=="manual":
            if raw is None and not ref:limits[key]=None
            elif not isinstance(ref,str) or not ref.strip():
                raise ValueError("Principal tension: entered criterion requires a project/code reference.")
            else:limits[key]=(_number(raw,"principal tensile limit (MPa)",positive=True),ref.strip(),{"source":"manual"})
        else:raise ValueError("Unknown principal-tension limit source.")
    if set(limits)!=expected:
        raise ValueError("Principal tension: map every reviewed stage/case (or leave its limit blank).")
    groups=defaultdict(list)
    for stage in ("transfer","service"):
        for k,unit in (("V2","KN"),("V3","KN"),("T","KN-M")):
            if str(src[stage]["units"].get(k,"")).upper()!=unit:
                raise ValueError(f"Principal tension requires {stage} {k} in {unit}.")
        for r in src[stage]["records"]:
            groups[(stage,r["OutputCase"],int(r["SectCutNum"]),float(r["Distance"]),r["LocType"])].append(r)
    out=[];errors=[]
    for normal in stress_rows:
        identity=(normal["Stage"],normal["Case"],normal["Cut"],normal["Station (m)"],normal["Side"])
        force=_absolute_bounds(groups[identity])
        tau_v=force["V2"]*1000*g["Qmax_mm3"]/(2*g["I33_mm4"]*t)
        tau_t=force["T"]*1e6/(2*ao*t)
        tau=tau_v+tau_t+extra
        sx=normal["Stress max (MPa)"]
        sigma=max(0.,principal_stress(sx,sy,tau))
        # Independent SI-unit shear conversion and symmetric matrix eigenvalue.
        vm=force["V2"]*(g["Q_audit_mm3"]/1e9)/(2*(g["I33_mm4"]/1e12)*(t/1000))/1000
        tm=force["T"]/(2*(ao/1e6)*(t/1000))/1000
        tau_ref=vm+tm+extra
        sig_ref=max(0.,float(np.linalg.eigvalsh([[sx,tau_ref],[tau_ref,sy]])[-1]))
        for actual,ref in ((tau_v,vm),(tau_t,tm),(sigma,sig_ref)):
            if not math.isclose(actual,ref,rel_tol=1e-9,abs_tol=1e-9):
                raise ValueError("Principal tension independent SI/eigenvalue audit mismatch.")
            errors.append(abs(actual-ref))

        limit=limits[identity[:2]]
        dc=sigma/limit[0] if limit else None
        if not all(math.isfinite(v) for v in (tau_v,tau_t,tau,sigma)) or (dc is not None and not math.isfinite(dc)):
            raise ValueError("Principal tension: non-finite computed result.")
        # Lateral shear is not in the V2/T equation. A positive independent
        # stress bound is essential if the selected section cuts have V3.
        if force["V3"]>1e-9 and extra<=0:
            raise ValueError("Principal tension: nonzero V3; provide reviewed additional shear bound including lateral/distortional effects.")
        out.append({**{k:normal[k] for k in ("Stage","Case","Cut","Station (m)","Side","Source mode")},
                    **force,"sigma_x_mpa":sx,"sigma_x_source_rows":normal["max_trace"]["source_rows"],
                    "sigma_y_mpa":sy,"tau_v_mpa":tau_v,"tau_t_mpa":tau_t,"tau_extra_mpa":extra,"tau_mpa":tau,
                    "principal_mpa":sigma,"limit_mpa":limit[0] if limit else None,"limit_ref":limit[1] if limit else "", "limit_basis":limit[2] if limit else None,
                    "D/C":dc,"Status":"LIMIT NOT SET" if dc is None else "BOUND EXCEEDS — REVIEW" if dc>1.0 else "WITHIN SCREEN ONLY"})
    by=defaultdict(list)
    for row in out:by[(row["Stage"],row["Case"])].append(row)
    summaries=[]
    for key,rs in sorted(by.items()):
        governing=max(rs,key=lambda r:r["principal_mpa"])
        summaries.append({**governing,"Cuts":len(rs)})
    return {"policy":POLICY,"geometry":g,"tmin_mm":t,"ao_min_mm2":ao,"geometry_reference":geometry_ref,
            "additional_stress_reference":stress_ref,"rows":out,"summaries":summaries,
            "numeric_audit":{"case_cut_checks":len(out),"max_abs_error_mpa":max(errors)},
            "limitations":["Conditional upper bound from gross-section normal stress and symmetric vertical shear-flow sharing plus closed-cell torsion; independent maxima, not simultaneous stresses.",
                           "Minimum effective web thickness must cover both webs, including applicable deductions; median area is the minimum actual closed shear-flow area.",
                           "Engineer-entered bounds must include transverse tension, lateral shear and additional local shear applicable to this restricted B-region. No credit for transverse compression.",
                           "Not a plate, distortion, warping, deviator, diaphragm, joint, crack or local anchorage analysis. Excluded cuts and missing criteria are not evaluated; no code acceptance."]}
