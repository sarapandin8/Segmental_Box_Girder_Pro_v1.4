"""Front-matter report tests: source fidelity and withheld stale/invalid inputs."""
from copy import deepcopy
from docx import Document
import pytest
from core.report_frontmatter import (add_criteria,add_model,add_section,_ready_stages,
    _tendon_profile_data,_sdl,_rail_actions)
from core.design_review_report import _table
from core.calculation_sheet import calculation_sheet,HEADERS
from core.report_style import apply_profile
from core.tendon_adoption import tendon_model_fingerprint
from core.load_models import sdl_totals,en_dynamic_factor_standard_maintenance
from test_sls_stress_review import fixture
from test_uls_flexure_review import uls_fixture

def document(p):
    d=Document();apply_profile(d,p["project"]);return d

def text(d):
    return "\n".join(p.text for p in d.paragraphs)+"\n"+"\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)

def result(d,label):
    for t in d.tables:
        if tuple(c.text for c in t.rows[0].cells)==HEADERS:
            for r in t.rows[1:]:
                if r.cells[0].text==label:return r.cells[3].text
    return None

def test_stored_sdl_and_difference_are_distinct():
    p,_=fixture();lc=p["load_components"];b=p["bridge_model"];b["number_of_tracks"]="Double Track"
    lc["sdl_components"].append({"Component":"Excluded custom","Single Track (kN/m)":1000,"Double Track (kN/m)":2000,"Include":False,"Archived":True,"Source":"QA"})
    totals=sdl_totals(lc["sdl_components"])
    lc["design_sdl_double_kn_m"]=totals["double_total"]+7
    d=document(p);_sdl(d,lc,b,_table,calculation_sheet)
    assert result(d,"Double track total")==f"{totals['double_total']:,.2f}"
    assert result(d,"Difference")=="7.00"
    assert "differs from the component schedule" in text(d)
    assert "Excluded custom" in text(d) and "Archived / excluded" in text(d)

@pytest.mark.parametrize("change",["negative","archived_conflict","bad_track"])
def test_sdl_invalid_or_unselected_withheld(change):
    p,_=fixture();lc,b=p["load_components"],p["bridge_model"]
    if change=="negative":lc["sdl_components"][0]["Single Track (kN/m)"]=-10
    if change=="archived_conflict":lc["sdl_components"][0]["Archived"]=True
    if change=="bad_track":b["number_of_tracks"]="Unknown"
    d=document(p);_sdl(d,lc,b,_table,calculation_sheet)
    assert result(d,"Entered FEA SDL") is None and "REVIEW" in text(d)

def test_dynamic_factor_keeps_entered_distinct_and_suppresses_invalid():
    p,_=fixture();lc=p["load_components"]
    lc["dynamic_factor_design"]=1.01
    d=document(p);_rail_actions(d,lc,p["rail_loads"],p["project"],_table,calculation_sheet)
    expected=en_dynamic_factor_standard_maintenance(lc["dynamic_L_left_m"],lc["dynamic_L_right_m"])["phi"]
    assert result(d,"Calculated factor φ")==f"{expected:,.4f}"
    assert result(d,"Entered factor")=="1.0100" and "below the app's calculated value" in text(d)
    lc["dynamic_L_left_m"]=0
    d=document(p);_rail_actions(d,lc,p["rail_loads"],p["project"],_table,calculation_sheet)
    assert result(d,"Calculated factor φ") is None

def test_case_list_only_from_ready_payload_no_invented_factors():
    p,_=fixture();assert set(_ready_stages(p))=={"transfer","service"}
    d=document(p);add_criteria(d,p,_table,calculation_sheet)
    assert "CASE_transfer" in text(d) and "CASE_service" in text(d)
    assert "Actual combination definitions, factors" in text(d)
    p["fea_results"]["stage_imports"]["service"]["summary"]["rows"]=0
    assert "service" not in _ready_stages(p)
    d=document(p);add_criteria(d,p,_table,calculation_sheet)
    assert "CASE_service" not in text(d)

def test_reconciled_coordinate_derivation_and_stale_guard():
    p,_=fixture();d=document(p);add_section(d,p,_table,calculation_sheet)
    assert len(d.inline_shapes)==1
    assert result(d,"Net concrete area")=="8.00000"
    assert result(d,"Centroid x")=="2.0000"
    assert result(d,"Horizontal I33")=="2.66667"
    p["section"]["Ac_m2"]+=.1
    d=document(p);add_section(d,p,_table,calculation_sheet)
    assert len(d.inline_shapes)==0
    assert result(d,"Net concrete area") is None
    assert "No reconciled section diagram" in text(d)

def test_nominal_and_source_extent_not_interchangeable():
    p,_=fixture()
    p["project"]["span_m"]=45
    p["bridge_model"]["support_conditions"]=[
        {"Support":"Left (x = 0 m)"},{"Support":"Right (x = 40 m)"}]
    p["project"]["tendon_system"]="External / Unbonded PT"
    p["bridge_model"]["tendon_element"]="Internal Tendon Objects"
    d=document(p);add_model(d,p,_table,calculation_sheet)
    assert "40.000 m differs from nominal span 45.000 m" in text(d)
    assert "internal-tendon representation conflicts" in text(d)
    assert "Section-cut end (m)" in text(d)
    assert len(d.inline_shapes)==0

def test_tendon_locked_plot_counts_source_not_inferred():
    p,_=uls_fixture()
    model,basis,length,rows=_tendon_profile_data(p)
    assert length==10 and basis["count"]==2 and basis["total_area_mm2"]==6160
    assert rows[0]["vertical_profile"][2] is True
    d=document(p);add_model(d,p,_table,calculation_sheet)
    assert len(d.inline_shapes)==1 and "6,160.0 mm²" in text(d)
    assert "Actual strand sizes and jack sequence are not confirmed" in text(d)
    p["tendon_layout"]["model"]["tendons"][0]["vertical_profile"][1]["dp_top_m"]+=.1
    d=document(p);add_model(d,p,_table,calculation_sheet)
    assert len(d.inline_shapes)==0 and "No current adopted profile" in text(d)

@pytest.mark.parametrize("breakage",["nonmonotone","truncated","wrong_span","missing_fingerprint"])
def test_invalid_tendon_profiles_not_plotted(breakage):
    p,_=uls_fixture();tl=p["tendon_layout"]
    if breakage=="missing_fingerprint":
        tl.pop("adopted_model_fingerprint")
    else:
        model=tl["adopted_model"];x=model["tendons"][0]["vertical_profile"]
        if breakage=="nonmonotone":x[1]["x_m"]=0
        if breakage=="truncated":x.pop()
        if breakage=="wrong_span":model["span_m"]=11
        tl["model"]=deepcopy(model);tl["adopted_model_fingerprint"]=tendon_model_fingerprint(model)
    with pytest.raises(ValueError):_tendon_profile_data(p)

def test_nonlinear_profile_is_points_only():
    p,_=uls_fixture();tl=p["tendon_layout"];model=tl["adopted_model"]
    model["tendons"][0]["vertical_profile"][1]["seg_type"]="Parabolic"
    tl["model"]=deepcopy(model);tl["adopted_model_fingerprint"]=tendon_model_fingerprint(model)
    assert not _tendon_profile_data(p)[3][0]["vertical_profile"][2]
