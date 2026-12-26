"""Read-only design-input proposals. No automatic engineering attestation.

The enclosed-wall geometric candidate is deliberately a coarse bound from the
gross polygon, not the exact AASHTO clear wall length or effective flange
width. Actual applicability, ducts, openings and the inspected interval must
be reviewed. The existing resistance/stress equations are unchanged.
"""
from itertools import combinations
from math import dist, isfinite, ceil
from core.section_geometry import (section_loop_polygons,normalize_coordinate_rows,
    point_in_polygon,_segment_intersection,_distance_point_to_segment)
from core.sls_stress_review import section_basis,_hash,wall_reduction

ERRORS=(ValueError,KeyError,TypeError,ArithmeticError,AttributeError)

def section_proposal(project):
    sec=section_basis(project)
    s=project["section"]
    p=section_loop_polygons(normalize_coordinate_rows(s["coordinate_rows"],coordinate_unit="mm"))
    out,holes=p["outer"][0],p["hole"]
    result=dict(width_m=float(s["B_m"]),depth_m=float(s["D_m"]),area_m2=sec["A_m2"],
        geometry_hash=_hash(s["coordinate_rows"]),wall=None,
        wall_note="No single enclosed void; use an independently reviewed wall ratio.")
    if len(holes)!=1:return result
    h=holes[0]
    if not all(point_in_polygon(v,out) for v in h):
        result["wall_note"]="Opening is not strictly contained; review geometry."
        return result
    oe=list(zip(out,out[1:]+out[:1]));he=list(zip(h,h[1:]+h[:1]))
    if any(_segment_intersection(a,b,c,d) for a,b in oe for c,d in he):
        result["wall_note"]="Opening touches or intersects the exterior; review geometry."
        return result
    longest=max(dist(a,b) for a,b in combinations(h,2))
    # For disjoint line segments the minimum distance occurs at an endpoint of
    # at least one segment (parallel interior minima have equal endpoint minima).
    t=min(min(_distance_point_to_segment(v,a,b) for v in h for a,b in oe),
          min(_distance_point_to_segment(v,a,b) for v in out for a,b in he))
    if not (isfinite(longest) and isfinite(t) and t>1e-6 and longest>0):return result
    raw=longest/t
    ratio=ceil(raw*1000)/1000 # never round the geometric bound down
    result["wall"]=dict(void_diameter_mm=longest,min_ligament_mm=t,ratio=ratio)
    result["wall_note"]=("Gross polygon bound: maximum opening chord / minimum inner-to-outer ligament. "
        "Use only if all applicable straight enclosed-wall clear lengths and net thicknesses are bounded by these dimensions; "
        "unmodeled holes, ducts, overhangs, variable sections and local effects are not verified.")
    return result

def source_identifier(payload):
    return f"{payload['filename']} [SHA-256 {payload['sha256'][:12]}]"

def run_proposal(project,payloads):
    from core.prestress_handoff import handoff_status
    h=handoff_status(project)
    att=(h.get("record") or {}).get("reanalysis") or {}
    if h["status"]=="REANALYSIS RECORDED" and str(att.get("run_reference","")).strip():
        # Only the actual three-file attestation, not arbitrary matching text.
        hashes=att.get("source_hashes",{})
        if all(hashes.get(p["stage"])==p["sha256"] for p in payloads):
            return dict(reference=att["run_reference"],mode="recorded_handoff",note="Current recorded Section 4.6 reanalysis reference; not independent proof of the run.")
    return dict(reference="; ".join(source_identifier(p) for p in payloads)+" — analysis run ID not recorded",
        mode="workbook_only",note="Workbook identity supplied; actual analysis run ID is not established by export metadata.")

def common_proposal(project,payloads):
    geo=section_proposal(project)
    src="; ".join(source_identifier(p) for p in payloads)
    model=project.get("bridge_model",{})
    return dict(section=geo,run=run_proposal(project,payloads),source=src,
        geometry_reference=(f"Section 2.3 adopted polygon ({geo['geometry_hash'][:12]}); "
          f"B = {geo['width_m']:.4g} m, D = {geo['depth_m']:.4g} m. "
          "Review actual section applicability and excluded regions."),
        model_hash=_hash(model),model_description=str(model.get("bridge_type","Not recorded")),
        support_descriptions=[str(s.get("Support","")) for s in model.get("support_conditions",[]) if isinstance(s,dict)])

def uls_proposal(project,src,L,model):
    from core.uls_flexure_review import linked_fpe
    p=common_proposal(project,[src])
    value=linked_fpe(project)
    p.update(fpe=value,cases=sorted({r["OutputCase"] for r in src["records"]}),
        start_m=0.,end_m=L,fc_mpa=float(project["materials"]["fc_mpa"]),
        fpy_mpa=float(project["materials"]["fpy_mpa"]),tendon_count=len(model["tendons"]),
        area_mm2=sum(float(t["area_mm2"]) for t in model["tendons"]),
        pt_basis=(p["source"]+"; reviewed tendon-inclusive entire-section, actual factored external + secondary resultants only; "
                  "primary PT not added again (engineer confirmation required)."),
        fpe_reference=("Section 4.6 current reconciled final-age loss ledger; minimum sampled local final fpe across adopted tendons; "
                       "representative estimate requires engineer adoption." if value is not None else ""))
    return p

def usable_wall(p):
    w=p["section"]["wall"]
    if w is None:return None
    try:wall_reduction(w["ratio"])
    except ValueError:return None
    return w["ratio"]

def wall_trace(p):
    w=p["section"]["wall"]
    if w is None:return p["section"]["wall_note"]
    return (f"Gross polygon wall candidate: {w['void_diameter_mm']:.6f} mm / "
            f"{w['min_ligament_mm']:.6f} mm = {w['ratio']:.3f} (rounded upward). "+
            p["section"]["wall_note"])

def validate_auto_basis(project,cfg,src,L,model):
    """Saved new UI provenance cannot silently drift. Legacy configs unchanged."""
    b=cfg.get("auto_basis")
    if b is None:return
    p=uls_proposal(project,src,L,model)
    if b.get("model_hash")!=p["model_hash"]:raise ValueError("Section 2 model description changed; reconfirm ULS assumptions.")
    if b.get("geometry_hash")!=p["section"]["geometry_hash"]:raise ValueError("Adopted polygon changed; reconfirm ULS scope.")
    route=b.get("run_mode")
    if route in ("recorded_handoff","workbook_only"):
        # An unrecorded run may remain unrecorded after a new handoff, but a
        # formerly linked run must remain current. Reconfirm when route changes.
        if route!=p["run"]["mode"] or cfg["run_reference"]!=p["run"]["reference"]:
            raise ValueError("Linked analysis reference changed; reconfirm ULS sources.")
    elif route!="manual":raise ValueError("Invalid ULS run reference route.")
    if b.get("wall_mode")=="polygon_bound":
        if usable_wall(p) is None or cfg["wall_slenderness"]!=usable_wall(p) or b.get("wall_trace")!=wall_trace(p):
            raise ValueError("Linked polygon wall candidate changed or unavailable; reconfirm.")
    elif b.get("wall_mode")!="manual":raise ValueError("Invalid ULS wall input route.")
    elif not str(b.get("wall_note","") or "").strip():raise ValueError("Manual wall ratio requires reviewed wall-dimension reference.")
