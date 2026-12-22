from copy import deepcopy
from io import BytesIO
from pathlib import Path
import ezdxf
import pytest
from core.dxf_geometry_review import *
from core.dxf_geometry_review import _rect,_hash
from core.bg40_defaults import BG40_DEFAULT
from core.project_io import serialize_project_json_bytes,load_project_json_bytes

@pytest.fixture
def project():
    p=deepcopy(BG40_DEFAULT);p["project"].update(name="BG45",bridge_object="B2_SPAN2");p["materials"]["fc_mpa"]=50
    return p

@pytest.fixture
def recognized():
    return dict(kind="shear_keys",version=VERSION,drawing_fc_mpa=50,drawing_type="BG45",warnings=[],keys=[],summary=[],sources=[])

def test_mirrored_nested_rectangle_world_coordinates():
    d=ezdxf.new();b=d.blocks.new("KEY")
    b.add_lwpolyline([(0,0),(.335,0),(.335,.05),(0,.05)],close=True,dxfattribs={"layer":"BOX"})
    ins=d.modelspace().add_blockref("KEY",(10,20),dxfattribs={"yscale":-1})
    p=_rect(next(ins.virtual_entities()),1000,"trace")
    assert p["x"]==pytest.approx(10.1675)
    assert p["y"]==pytest.approx(19.975)
    assert p["w"]==pytest.approx(335)

def test_not_rectangular_or_bulged():
    d=ezdxf.new();m=d.modelspace()
    e=m.add_lwpolyline([(0,0),(1,0),(2,1),(0,1)])
    assert _rect(e,1000,"x") is None
    e=m.add_lwpolyline([(0,0,0.3),(1,0,0),(1,1,0),(0,1,0)],format="xyb")
    assert _rect(e,1000,"x") is None

def test_actual_source_no_auto_material_change(project,recognized):
    p=deepcopy(project);p["materials"]["fc_mpa"]=60
    before=deepcopy(p)
    with pytest.raises(ValueError,match="must match"):save_review(p,recognized,"actual",True,"rev 1")
    assert p==before

def test_actual_wrong_drawing_type(project,recognized):
    project["project"]["name"]="BG40"
    with pytest.raises(ValueError,match="Drawing type"):save_review(project,recognized,"actual",True,"rev 1")

def test_reference_excluded(project,recognized):
    recognized["drawing_fc_mpa"]=60
    r=save_review(project,recognized,"reference",True,"sample")
    assert not r["adopted_geometry"]
    assert current_record(project,"shear_keys")[1]=="REFERENCE ONLY"

def test_unconfirmed_not_saved(project,recognized):
    with pytest.raises(ValueError):save_review(project,recognized,"actual",False,"")
    assert "dxf_geometry_reviews" not in project

def test_ambiguity_blocks_adoption(project,recognized):
    recognized["warnings"]=["ambiguous"]
    with pytest.raises(ValueError,match="ambiguous"):save_review(project,recognized,"actual",True,"rev")

def test_project_roundtrip_and_stale(project,recognized):
    orig=deepcopy(project)
    save_review(project,recognized,"actual",True,"rev 1")
    assert all(project[k]==v for k,v in orig.items())
    b=serialize_project_json_bytes(project)
    p=load_project_json_bytes(b,"qa.json")
    assert current_record(p,"shear_keys")[0]["adopted_geometry"]
    p["materials"]["fc_mpa"]=55
    assert current_record(p,"shear_keys")[0] is None
    assert "STALE" in current_record(p,"shear_keys")[1]

def test_tampered_record(project,recognized):
    save_review(project,recognized,"actual",True,"rev")
    project["dxf_geometry_reviews"]["shear_keys"]["review"]["drawing_fc_mpa"]=60
    assert current_record(project,"shear_keys")[1]=="INVALID SAVED RECORD"

def test_rebar_is_never_adopted(project):
    r=dict(version=VERSION,kind="reinforcement",drawing_fc_mpa=50)
    a=save_review(project,r,"actual",True,"review")
    assert not a["adopted_geometry"]
    assert "UNADOPTED" in current_record(project,"reinforcement")[1]

def test_bad_dxf_and_scale():
    with pytest.raises(ValueError):read_dxf(b"not a dxf")
    with pytest.raises(ValueError):rebar_review(b"not a dxf","x.dxf",25.4)
