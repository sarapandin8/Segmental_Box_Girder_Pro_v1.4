from copy import deepcopy
import pytest
from core.bg40_defaults import BG40_DEFAULT
from core.segmental_inputs import linked_inputs, drying_geometry, stage_modulus_estimate, POLICY
from core.segmental_loss import input_fingerprint
from core.section_geometry import calculate_section_properties
import pandas as pd

def project():
    p=deepcopy(BG40_DEFAULT)
    ps=p["prestress"];sec=p["section"]
    # Simple hollow rectangle in mm, exact adopted geometry.
    rows=[]
    for name,coords in [
        ("Structural Polygon 1",[(0,0),(4000,0),(4000,3000),(0,3000)]),
        ("Opening Polygon 1",[(500,500),(3500,500),(3500,2500),(500,2500)])]:
        rows.extend(dict(loop_name=name,point_no=i,x_mm=x,y_mm=y) for i,(x,y) in enumerate(coords,1))
    g=calculate_section_properties(pd.DataFrame(rows))
    sec.update(coordinate_rows=rows,Ac_m2=g["A_m2"],I33_m4=g["I33_m4"],I22_m4=g["I22_m4"])
    ps.update(segment_age_at_transport_days=32.,span_assembly_duration_days=3.,tf_days=27000.,
              crsh_construction_method="Span-by-span segmental with precast segments",
              crsh_time_step_age_source="Adopt computed prestressing age t_jack from 4.5 construction map",
              crsh_drying_perimeter_basis="Outer + inner void perimeter")
    p["bridge_model"]["number_of_tracks"]="Double Track"
    p["load_components"]["design_sdl_double_kn_m"]=100.
    p["load_components"]["design_sdl_single_kn_m"]=65.
    return p

def test_linked_sources_resolve_without_editing_project():
    p=project();old=deepcopy(p);a=linked_inputs(p)
    assert p==old
    assert a["jack_age_days"]==35
    assert a["final_age_days"]==27000
    assert a["sdl_kn_m"]==100
    assert a["self_weight_kn_m"]==pytest.approx(6*p["materials"]["gamma_c_kn_m3"])
    assert a["drying"]["outer_m"]==14
    assert a["drying"]["inner_m"]==10
    assert a["vs_in"]==pytest.approx(6/24/.0254)
    assert a["relaxation_80_pct"]==p["materials"]["relaxation_80_pct"]

def test_single_track_and_outer_perimeter_source_update():
    p=project()
    p["bridge_model"]["number_of_tracks"]="Single Track"
    p["prestress"]["crsh_drying_perimeter_basis"]="Outer perimeter only"
    a=linked_inputs(p)
    assert a["sdl_kn_m"]==65
    assert a["vs_in"]==pytest.approx(6/14/.0254)

def test_inconsistent_polygon_blocks_not_silent_fallback():
    p=project();p["section"]["Ac_m2"]*=1.10
    with pytest.raises(ValueError,match="do not match"): drying_geometry(p)

def test_modulus_scope_and_actual_fci():
    a=stage_modulus_estimate(60,24.5)
    assert a["nominal_density"] and a["wc_kcf"]==.145
    assert a["value_mpa"]==pytest.approx(35523.429,rel=1e-6)
    assert stage_modulus_estimate(45,23)["value_mpa"]<stage_modulus_estimate(60,23)["value_mpa"]
    with pytest.raises(ValueError,match="exceeds"):stage_modulus_estimate(120,23)

def test_linked_stale_result_fingerprint_on_source_changes():
    p=project()
    config={"input_policy":POLICY,"source_trace":linked_inputs(p)}
    a=input_fingerprint(p,{}, {},config)
    for group,key,value in [
        ("load_components","design_sdl_double_kn_m",110),
        ("bridge_model","number_of_tracks","Single Track"),
        ("prestress","segment_age_at_transport_days",40),
        ("prestress","tf_days",30000),
        ("prestress","crsh_drying_perimeter_basis","Outer perimeter only"),
        ("materials","relaxation_80_pct",3.5)]:
        q=deepcopy(p);q[group][key]=value
        assert input_fingerprint(q,{}, {},config)!=a


def test_poorly_ventilated_internal_cell_half_perimeter():
    p=project()
    p["prestress"]["crsh_drying_perimeter_basis"]="Outer + 50% inner void perimeter"
    a=linked_inputs(p)
    assert a["drying"]["inner_fraction"]==.5
    assert a["drying"]["total_m"]==19
    assert a["vs_in"]==pytest.approx(6/19/.0254)
