"""Live input links for the representative segmental-loss review.

Every derived value has a source. Unconfirmed construction/material data and
code estimates remain review-only and cannot authorize a CSiBridge handoff.
"""
from __future__ import annotations
import math
import pandas as pd
from core.section_geometry import calculate_section_properties
from core.load_models import sdl_totals
from core.aashto_units import KIP_TO_KN, FT_TO_M, KSI_TO_MPA

KCF_TO_KN_M3 = KIP_TO_KN / FT_TO_M**3
POLICY = "linked-inputs-v1"
DRYING_FRACTIONS = {"Outer perimeter only":0., "Outer + 50% inner void perimeter":.5, "Outer + inner void perimeter":1.}


def _number(v, name, *, positive=False):
    n = float(v)
    if not math.isfinite(n) or (n <= 0 if positive else n < 0):
        raise ValueError(f"Invalid {name}.")
    return n


def stage_modulus_estimate(fci_mpa, gamma_kn_m3):
    """5.4.2.4-1 normal-weight estimate, K1=1; explicit nominal option
    when the DL unit weight lies outside the equation's density range.
    Never extrapolate the equation beyond its specified range.
    """
    strength = _number(fci_mpa, "fci", positive=True) / KSI_TO_MPA
    gamma = _number(gamma_kn_m3, "concrete unit weight", positive=True)
    if strength > 15:
        raise ValueError("fci exceeds the AASHTO normal-weight modulus estimate range; provide a measured stage modulus.")
    wc = gamma / KCF_TO_KN_M3
    nominal = not .090 <= wc <= .155
    if nominal:
        wc = .145
    value = 120000 * wc**2 * strength**.33 * KSI_TO_MPA
    return {"value_mpa": value, "wc_kcf": wc, "nominal_density": nominal,
            "source": "AASHTO 5.4.2.4-1; K1=1" + ("; nominal normal-weight 0.145 kcf (review)" if nominal else "; Materials unit weight")}


def drying_geometry(project):
    """Prefer active adopted polygon; never mix nonmatching preview and A.
    If no coordinates exist, keep explicitly labelled report/entered perimeter.
    """
    ps, sec = project["prestress"], project["section"]
    area = _number(sec["Ac_m2"], "section area", positive=True)
    basis = ps.get("crsh_drying_perimeter_basis", "Outer + inner void perimeter")
    if basis not in DRYING_FRACTIONS:
        raise ValueError("Select the exposed drying perimeter basis in 3.8.")
    rows = sec.get("coordinate_rows") or []
    if rows:
        g = calculate_section_properties(pd.DataFrame(rows))
        if not g.get("valid") or any("outside" in x.lower() or "unknown type" in x.lower() for x in g.get("warnings", [])):
            raise ValueError("Review the imported section loops in 2.3 before using their drying perimeter.")
        for current, computed in (("Ac_m2","A_m2"),("I33_m4","I33_m4"),("I22_m4","I22_m4")):
            if not math.isclose(float(sec[current]), float(g[computed]), rel_tol=.005, abs_tol=1e-8):
                raise ValueError("Active section properties do not match the current coordinate polygon; reconcile/adopt in 2.3.")
        outer = sum(l.perimeter_mm for l in g["loops"] if l.loop_type == "outer") / 1000
        inner = sum(l.perimeter_mm for l in g["loops"] if l.loop_type == "hole") / 1000
        source = "2.3 matching imported polygon + 3.8 exposure basis"
    else:
        outer = _number(ps.get("u_outer_m",0), "outer drying perimeter", positive=True)
        inner = _number(ps.get("u_inner_m",0), "inner drying perimeter")
        source = "3.8 saved report/entered perimeter (review; no polygon available)"
    fraction = DRYING_FRACTIONS[basis]
    total = outer + fraction * inner
    if not total > 0:
        raise ValueError("Exposed drying perimeter must be positive.")
    return {"area_m2": area, "outer_m": outer, "inner_m": inner, "total_m": total,
            "vs_in": area / total / .0254, "basis": basis, "inner_fraction":fraction, "source": source}


def linked_inputs(project):
    """Return read-only sources and explicit discrepancy notices."""
    ps, m, sec = project["prestress"], project["materials"], project["section"]
    stage = str(ps.get("crsh_time_step_age_source", "Adopt computed prestressing age t_jack from 4.5 construction map"))
    if not stage.startswith(("Adopt computed", "Use computed")):
        raise ValueError("Select the computed construction age in 4.5 (3.8 ti is a reference only).")
    if not str(ps.get("crsh_construction_method","Span-by-span segmental with precast segments")).startswith("Span-by-span segmental"):
        raise ValueError("Representative loss model requires span-by-span precast construction.")
    transport = _number(ps["segment_age_at_transport_days"], "transport age", positive=True)
    assembly = _number(ps["span_assembly_duration_days"], "assembly duration")
    final = _number(ps["tf_days"], "final age", positive=True)
    if final <= transport+assembly:
        raise ValueError("Final age must exceed stressing age; review 3.8/4.5.")
    dry = drying_geometry(project)
    track = project["bridge_model"]["number_of_tracks"]
    if track not in ("Single Track","Double Track"):
        raise ValueError("Select the track configuration in 3.2.")
    lc = project["load_components"]
    key = "design_sdl_single_kn_m" if track == "Single Track" else "design_sdl_double_kn_m"
    totals = sdl_totals(lc["sdl_components"])
    total = totals["single_total" if track=="Single Track" else "double_total"]
    adopted = _number(lc[key], "adopted SDL")
    gamma = _number(m["gamma_c_kn_m3"], "concrete unit weight", positive=True)
    try:
        mod = stage_modulus_estimate(m["fci_mpa"], gamma)
    except ValueError as e:
        mod = {"value_mpa":None,"source":str(e),"nominal_density":False,"wc_kcf":None}
    return {"jack_age_days": transport+assembly, "final_age_days": final,
            "self_weight_kn_m": dry["area_m2"]*gamma, "sdl_kn_m":adopted,
            "vs_in":dry["vs_in"], "relaxation_70_pct":_number(m["relaxation_70_pct"],"70% relaxation"),
            "relaxation_80_pct":_number(m["relaxation_80_pct"],"80% relaxation"),
            "drying":dry,"modulus":mod,"track":track,"sdl_schedule":total,
            "transport_age":transport,"assembly_days":assembly}
