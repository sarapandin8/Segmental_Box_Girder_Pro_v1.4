"""Project input reuse: proposals only until explicitly adopted."""
from copy import deepcopy
from math import isfinite
from core.segmental_loss import schedule_rows, suggest_lr_stages, validate_schedule

def linked_schedule(project, model, saved=None):
    """Derive physical counts from *current* nominal strand area and CSI Aps.
    Reject nonintegral counts, never change CSI Aps/Pj or attest actual stage order.
    """
    m=project["materials"]
    a=float(m["strand_area_mm2"]); d=float(m["strand_diameter_mm"])
    if not all(isfinite(x) and x>0 for x in (a,d)):
        raise ValueError("Review strand diameter and nominal area in 1.2 Materials.")
    rows=schedule_rows(model,saved)
    if not rows:raise ValueError("Adopt the tendon layout in 2.4.")
    problems=[]
    for r in rows:
        ratio=r["CSI Aps (mm²)"]/a
        n=round(ratio) if isfinite(ratio) else 0
        if n<=0 or abs(n*a-r["CSI Aps (mm²)"])>max(.01,1e-7*r["CSI Aps (mm²)"]):
            problems.append(f"{r['Tendon']}: CSI Aps {r['CSI Aps (mm²)']:g} mm² is not reconciled with the Section 1.2 strand area {a:g} mm².")
        r.update({"Count":n,"Diameter (mm)":d,"Strand area (mm²)":a})
    return rows, {"diameter_mm":d,"area_mm2":a}, problems

def linked_schedule_candidate(project,model,saved=None,*,paired=False):
    rows,basis,errors=linked_schedule(project,model,saved)
    if paired:
        stages=suggest_lr_stages(rows)
        if not stages:raise ValueError("Cannot infer complete L/R pairs; review actual stage order.")
        for r in rows:r["Sequence"]=stages[r["Tendon"]]
    return {"source_fingerprint":model["model_fingerprint"],"rows":rows,
            "confirmed":False,"material_basis":basis},errors

def saved_config(project,key):
    """Keep prior user input as an editable proposal, never auto-confirm stale reviews."""
    r=project.get(key) or {}
    return deepcopy(r.get("config") or {})

def retained_interval(old,L):
    """Old actual extents are not silently clamped to a different span."""
    try:
        a,b=float(old["start_m"]),float(old["end_m"])
        if 0<=a<b<=L:return a,b
    except (ValueError,KeyError,TypeError):pass
    return 0.,L

def member_geometry_proposal(project):
    """Gross-polygon candidates only. Confirm actual path and net dimensions.
    No inferred rebar availability or effective shear depth from a legacy model.
    """
    from core.design_autofill import section_proposal
    from core.section_geometry import section_loop_polygons,normalize_coordinate_rows
    from math import dist
    p=section_proposal(project);s=project["section"]
    note="Review actual net web thickness, shear-flow path and B-region exclusions. No automatic reinforcement or local effects."
    out={"note":note}
    w=p["wall"]
    if not w:return out
    poly=section_loop_polygons(normalize_coordinate_rows(s["coordinate_rows"],coordinate_unit="mm"))
    h=poly["hole"][0];o=poly["outer"][0]
    void=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(h,h[1:]+h[:1])))/2e6
    perimeter=sum(dist(a,b) for a,b in zip(o,o[1:]+o[:1]))/1000
    t=w["min_ligament_mm"]
    out.update(bv_total_mm=2*t,be_min_mm=t,ao_min_m2=void,ph_max_m=perimeter,shortest_dimension_mm=t,
        note=f"Section 2 gross polygon proposals: 2× minimum ligament = {2*t:.3f} mm; ligament {t:.3f} mm, inner void area {void:.4f} m² and outer perimeter {perimeter:.4f} m. Confirm actual effective net walls are at least these bounds, path encloses void, perimeter is bounded by outer perimeter, and spacing dimension is at least ligament. Ducts/openings and B-regions require review. Effective shear depth must be reviewed separately.")
    # dv is separately stored by the project, not derived here. It can be
    # inherited from a reference snapshot; explicitly flag its status.
    dv=s.get("dv_mm")
    if isinstance(dv,(int,float)) and isfinite(dv) and 0<dv<=float(s["D_m"])*1000:
        out["dv_min_mm"]=float(dv)
        out["note"]+=" dv is the stored Section 2 input, not an independently verified bound."
    return out


def inferred_nominal_area(model):
    """Expose the workbook parser's 140 mm² inference only if all exact
    area/count values reconcile. This is not supplier confirmation."""
    from core.tendon_layout import STRAND_NOMINAL_AREA_MM2
    a=float(STRAND_NOMINAL_AREA_MM2)
    try:
        ts=model["tendons"]
        if ts and all(int(t["strand_count"])>0 and abs(int(t["strand_count"])*a-float(t["area_mm2"]))<=max(.01,1e-7*float(t["area_mm2"])) for t in ts):
            return a
    except (KeyError,ValueError,TypeError,ArithmeticError):
        pass
    return None


def save_adopted_schedule(project, schedule, *, nominal_area_mm2=None):
    """Section 2.4 is the single editor; save only a valid, matching actual schedule.

    Optional explicit supplier-area reconciliation and the schedule commit together.
    No loss solver runs here. Previously calculated results stay as history and
    the existing current-result fingerprint rejects them if inputs have changed.
    """
    from core.tendon_adoption import adopted_tendon_area_basis, tendon_model_fingerprint
    tl = project["tendon_layout"]
    model = tl.get("adopted_model") or {}
    working = tl.get("model") or {}
    if (not adopted_tendon_area_basis(project)["ready"] or not working.get("valid")
            or tendon_model_fingerprint(working) != tendon_model_fingerprint(model)):
        raise ValueError("Adopt matching current Section 2.4 tendon model first.")
    proposed = {**project, "materials": dict(project["materials"])}
    if nominal_area_mm2 is not None:
        if (nominal_area_mm2 != inferred_nominal_area(model)
                or (schedule.get("material_basis") or {}).get("area_mm2") != nominal_area_mm2):
            raise ValueError("Selected nominal strand area does not reconcile with the imported areas.")
        proposed["materials"]["strand_area_mm2"] = float(nominal_area_mm2)
    rows, errors = validate_schedule(model, schedule, proposed)
    if errors:
        raise ValueError("Actual tendon schedule: " + "; ".join(errors))
    # Regenerate the immutable CSI Aps and Pj from the adopted model.
    canonical = {**deepcopy(schedule), "rows": rows}
    if nominal_area_mm2 is not None:
        project["materials"]["strand_area_mm2"] = proposed["materials"]["strand_area_mm2"]
    tl["actual_strand_schedule"] = canonical
    return canonical
