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
    tl.pop("actual_schedule_sync_trace", None)
    return canonical


def _same_stressing_source(previous, current):
    """Re-use an actual sequence across explicit re-adoption only for the same
    physical tendon identities, span, profiles, end and material/load metadata.

    Area, force and derived strand labels may change. A different source span,
    end, route, member set or uncertain previous fingerprint needs actual review.
    """
    try:
        if not previous.get("valid") or not current.get("valid"):
            return False
        for k in ("active_bridge_object", "span_m", "imported_bridge_objects"):
            if previous.get(k) != current.get(k):
                return False
        allowed = {"area_m2", "area_mm2", "strand_count_140mm2", "strand_count",
                   "strand_label", "force_imported_kN", "force_kN", "jacking_stress_mpa"}
        def signature(model):
            ts = model["tendons"]
            result = {t["tendon"]: {k:v for k,v in t.items() if k not in allowed} for t in ts}
            if len(result) != len(ts) or not result:
                raise ValueError("Ambiguous tendon identities.")
            # Require actual profiles and stressing end, not merely matching names.
            if any(not t.get("vertical_profile") or not t.get("horizontal_profile") or not t.get("jack_from") for t in ts):
                raise ValueError("Incomplete stressing source.")
            return result
        return signature(previous) == signature(current)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def synchronize_adopted_schedule(project, *, previous_model=None):
    """Restore derived strand counts from immutable adopted CSI data.

    Preserve only a genuinely confirmed, complete, exact stage map and explicit
    per-strand size basis. The saved row count and saved CSI Aps/Pj are derived
    caches; use the current adopted area and force instead. A linked Materials
    schedule must still match 1.2; an explicitly confirmed manual/mixed model
    retains its per-row supplier sizes even if the general default differs.

    Same-fingerprint recovery supports old project JSON whose schedule counts
    were left at 24 strands after adopting 22. Cross-fingerprint reuse is
    allowed only at a controlled re-adoption with the prior snapshot and an
    unchanged physical stressing source. Never create or guess actual stages,
    infer supplier size from parser labels, or modify Materials/imported data.
    Return a compact trace only when an atomic, fully validated repair commits.
    """
    from core.tendon_adoption import adopted_tendon_area_basis, tendon_model_fingerprint
    try:
        tl = project.get("tendon_layout") or {}
        model = tl.get("adopted_model") or {}
        working = tl.get("model") or {}
        saved = tl.get("actual_strand_schedule") or {}
        if saved.get("confirmed") is not True or not adopted_tendon_area_basis(project)["ready"]:
            return None
        fp = tendon_model_fingerprint(model)
        if (not fp or model.get("model_fingerprint") != fp or not working.get("valid")
                or tendon_model_fingerprint(working) != fp):
            return None
        if saved.get("source_fingerprint") != fp:
            # Names alone are not proof that a previous stressing schedule
            # belongs to the current span. Only explicit, compatible re-adoption.
            if (not previous_model or not _same_stressing_source(previous_model, model)
                    or saved.get("source_fingerprint") != previous_model.get("model_fingerprint")
                    or tendon_model_fingerprint(previous_model) != saved.get("source_fingerprint")
                    or validate_schedule(previous_model, saved, project)[1]):
                return None
        ts = model["tendons"]
        old_rows = saved.get("rows")
        if not isinstance(old_rows, list) or len(old_rows) != len(ts) or not ts:
            return None
        by_name = {r["Tendon"]:r for r in old_rows}
        names = [t["tendon"] for t in ts]
        if len(by_name) != len(old_rows) or len(set(names)) != len(names) or set(by_name) != set(names):
            return None
        # Explicit linked basis must still be the current Materials source.
        # A manual schedule is a documented supplier exception, not an inference.
        basis = saved.get("material_basis")
        if "material_basis" in saved:
            expected = {"diameter_mm":float(project["materials"]["strand_diameter_mm"]),
                        "area_mm2":float(project["materials"]["strand_area_mm2"])}
            if basis != expected:
                return None
        rows, changes = [], []
        for t in ts:
            old = by_name[t["tendon"]]
            n, d, a, stage = (float(old[k]) for k in ("Count", "Diameter (mm)", "Strand area (mm²)", "Sequence"))
            if any(isinstance(old[k], bool) for k in ("Count", "Diameter (mm)", "Strand area (mm²)", "Sequence")):
                return None
            if not all(isfinite(x) and x>0 for x in (n,d,a,stage)) or n!=int(n) or stage!=int(stage):
                return None
            if "material_basis" in saved and (d!=basis["diameter_mm"] or a!=basis["area_mm2"]):
                return None
            area, pj = float(t["area_mm2"]), float(t["force_imported_kN"])
            if not all(isfinite(x) and x>0 for x in (area,pj)):
                return None
            count = round(area/a)
            if count<=0 or abs(count*a-area)>max(.01,1e-7*area):
                return None
            r = {"Tendon":t["tendon"], "Count":count, "Diameter (mm)":d,
                 "Strand area (mm²)":a, "Sequence":int(stage),
                 "CSI Aps (mm²)":area, "CSI Pj (kN)":pj}
            rows.append(r)
            if count!=int(n):
                changes.append({"Tendon":t["tendon"],"Previous strands":int(n),"Adopted strands":count})
        stages = sorted({r["Sequence"] for r in rows})
        if stages != list(range(1,len(stages)+1)):
            return None
        candidate = {**deepcopy(saved), "source_fingerprint":fp, "rows":rows}
        if validate_schedule(model,candidate,project)[1] or candidate == saved:
            return None
        # Valid schedules need no rewrite simply because an older JSON has
        # different row order or extra non-engineering metadata.
        if (saved.get("source_fingerprint")==fp and not changes
                and all(by_name[r["Tendon"]].get("CSI Aps (mm²)")==r["CSI Aps (mm²)"]
                        and by_name[r["Tendon"]].get("CSI Pj (kN)")==r["CSI Pj (kN)"] for r in rows)):
            return None
        trace = {"source_fingerprint":fp, "previous_source_fingerprint":saved.get("source_fingerprint"),
                 "changed_counts":changes,"tendon_count":len(rows),"stage_count":len(stages),
                 "total_area_mm2":sum(r["CSI Aps (mm²)"] for r in rows),
                 "total_force_kn":sum(r["CSI Pj (kN)"] for r in rows),
                 "size_basis":"Section 1.2 linked" if "material_basis" in saved else "Previously confirmed per-tendon supplier sizes"}
        # The normal editor validator is still the final gate. Invalidate
        # old results via the existing input fingerprints, not deletion.
        save_adopted_schedule(project,candidate)
        tl["actual_schedule_sync_trace"] = trace
        return trace
    except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError):
        # No partial mutations on failure; the existing explicit review gate remains.
        return None
