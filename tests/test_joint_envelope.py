from copy import deepcopy
from io import BytesIO
from math import cos,radians,sqrt
import pytest
from openpyxl import load_workbook
from docx import Document
from core.fea_results import read_csibridge_force_workbook
from core.dxf_geometry_review import save_review, VERSION as DXF_VERSION
from core.joint_envelope import calculate, save, current, source_extrema
from core.project_io import load_project_json_bytes,serialize_project_json_bytes
from core.design_review_report import build_review_docx
from test_sls_stress_review import fixture,workbook

@pytest.fixture
def case():
    p,_=fixture()
    p["materials"]["fc_mpa"]=50.
    w=load_workbook(BytesIO(workbook("uls")));s=w.active
    for row in range(4,s.max_row+1):
        for col,v in ((9,400 if row%2 else -300),(10,50 if row%2 else -100),(11,200 if row%2 else -250)):
            s.cell(row,col,v)
    out=BytesIO();w.save(out)
    p["joint_uls_source"]=read_csibridge_force_workbook(out.getvalue(),filename="review.xlsx",stage="uls")
    r=dict(kind="shear_keys",version=DXF_VERSION,drawing_fc_mpa=50,drawing_type="TEST",warnings=[],width_mm=4000,depth_mm=2000,title="TEST",sources=[],keys=[],outer=[],void=[],
           summary=[dict(type="C",left=16,right=16,total=32,base_width_mm=360,base_height_mm=100,base_area_mm2=32*360*100,tip_width_mm=335,tip_height_mm=50,depth_mm=35)])
    save_review(p,r,"actual",True,"QA")
    c=dict(source="dedicated",source_confirmed=True,run_reference="QA ONLY",bounds_confirmed=True,bound_reference="QA ONLY",joint_type="match-cast dry",
           ao_min_m2=5.,web_length_max_m=2.,theta_max_deg=20.,g2=.5,g3=1.,resistance_mode="none")
    return p,c

def test_independent_extrema_and_demand(case):
    p,c=case
    r=calculate(p,c)
    assert r["demand_kn"]==pytest.approx(400*.5/cos(radians(20))+250*2/10+100)
    assert r["extrema"]["components"]["T"]["signed"]==-250
    assert r["resistance"] is None
    assert "DEMAND ONLY" in r["status"]

def test_legacy_si_and_no_friction(case):
    p,c=case
    c.update(resistance_mode="legacy_dry",contact_confirmed=True,capacity_reference="QA ONLY",min_compression_mpa=2,phi_key=.75,eta_group=.8,contact_mode="external_verified",external_contact_reference="QA",effective_area_reference="QA",left_effective_area_m2=.576,right_effective_area_m2=.576)
    r=calculate(p,c);t=r["resistance"]
    nominal=1000*.576*sqrt(50)*(.9961+.2048*2)
    assert t["left_kn"]==pytest.approx(nominal*.75*.8)
    assert t["left_dc"]==pytest.approx(r["demand_kn"]/t["left_kn"])
    assert t["legacy"]["smooth_friction_kn"]==0
    assert "REVIEW ONLY" in r["status"] and "LEGACY" in r["status"]
    c["joint_type"]="match-cast epoxy"
    with pytest.raises(ValueError,match="cannot be used"):calculate(p,c)

def test_approved_external_and_stale(case):
    p,c=case;c.update(resistance_mode="external",contact_confirmed=True,capacity_reference="QA",min_compression_mpa=2,left_r_kn=100,right_r_kn=500,contact_mode="external_verified",external_contact_reference="QA")
    original=deepcopy(p);r=save(p,c)
    assert all(p[k]==v for k,v in original.items())
    assert "EXCEEDS" in r["result"]["status"]
    q=load_project_json_bytes(serialize_project_json_bytes(p))
    assert current(q)[0] is not None
    doc=Document(BytesIO(build_review_docx(q)))
    assert any("7.7 Typical joint" in v.text for v in doc.paragraphs)
    q["materials"]["fc_mpa"]=60
    assert current(q)[0] is None
    assert "STALE" in current(q)[1]

@pytest.mark.parametrize("key,value",[
    ("source_confirmed",False),("bounds_confirmed",False),("joint_type","Choose joint type"),("ao_min_m2",0),("ao_min_m2",9),
    ("web_length_max_m",0),("theta_max_deg",90),("g2",.49),("g3",-1)])
def test_bounds_block(case,key,value):
    p,c=case;c[key]=value
    with pytest.raises(ValueError):save(p,c)
    assert "joint_envelope_review" not in p

@pytest.mark.parametrize("key,value",[("contact_confirmed",False),("capacity_reference",""),("min_compression_mpa",0),("phi_key",0),("eta_group",1.1)])
def test_legacy_resistance_requires_evidence(case,key,value):
    p,c=case;c.update(resistance_mode="legacy_dry",contact_confirmed=True,capacity_reference="QA",min_compression_mpa=2,phi_key=.75,eta_group=.8,contact_mode="external_verified",external_contact_reference="QA",effective_area_reference="QA",left_effective_area_m2=.576,right_effective_area_m2=.576);c[key]=value
    with pytest.raises(ValueError):calculate(p,c)

def test_source_missing_v3_blocked(case):
    p,c=case;del p["joint_uls_source"]["units"]["V3"]
    with pytest.raises(ValueError,match="V3"):source_extrema(p,"dedicated")

def test_source_change_stale_and_tamper(case):
    p,c=case;save(p,c)
    q=deepcopy(p);q["joint_uls_source"]["records"][0]["V2"]+=10
    assert "STALE" in current(q)[1]
    p["joint_envelope_review"]["result"]["demand_kn"]=1
    assert "INVALID" in current(p)[1]

def auto_config(c):
    c.update(contact_mode="elastic_uls",contact_start_m=0.,contact_end_m=10.,
             contact_m2_sign=1,contact_m3_sign=1,contact_reserve_mpa=.05,
             uls_min_mpa=.1,uls_max_mpa=1.2,contact_geometry_confirmed=True,
             contact_geometry_reference="Synthetic rectangle only",
             review_service_contact=True,service_source_confirmed=True,
             service_reference="Synthetic service only",service_min_mpa=.1,service_max_mpa=1.2,
             resistance_mode="legacy_dry",contact_confirmed=True,capacity_reference="Synthetic QA only",
             phi_key=.75,eta_group=.8,left_effective_area_m2=.5,right_effective_area_m2=.4,
             effective_area_reference="Synthetic effective area")
    return c

def test_auto_contact_uses_biaxial_cut_bounds_and_effective_area(case):
    p,c=case;auto_config(c)
    r=save(p,c)["result"]
    assert r["contact"]["min_mpa"]==pytest.approx(.234375-.05)
    assert r["contact"]["max_mpa"]==pytest.approx(.890625+.05)
    assert r["contact"]["screen_ok"] and r["service_contact"]["screen_ok"]
    assert r["contact"]["included_cuts"]==4
    assert r["contact"]["min_governing"]["mode"]=="INDEPENDENT COMPONENT BOUND"
    assert r["resistance"]["min_compression_mpa"]==pytest.approx(.184375)
    expected=1000*.4*sqrt(50)*(.9961+.2048*.184375)*.75*.8
    assert r["resistance"]["right_kn"]==pytest.approx(expected)
    assert r["resistance"]["right_dc"]==pytest.approx(r["demand_kn"]/expected)
    q=load_project_json_bytes(serialize_project_json_bytes(p))
    assert current(q)[0]
    doc=Document(BytesIO(build_review_docx(q)))
    assert any("Joint contact and compression bounds" in v.text for v in doc.paragraphs)
    assert any("Effective failure area basis" in v.text for v in doc.paragraphs)
    assert len(doc.inline_shapes)>=2

@pytest.mark.parametrize("field,value",[("uls_min_mpa",.3),("uls_max_mpa",.9),("service_min_mpa",.3),("service_max_mpa",.9),("contact_reserve_mpa",.5)])
def test_contact_outside_limits_withholds_dc(case,field,value):
    p,c=case;auto_config(c);c[field]=value
    r=calculate(p,c)
    assert r["resistance"] is None and "WITHHELD" in r["status"]

@pytest.mark.parametrize("field,value",[("contact_end_m",9.9),("contact_start_m",.1),("contact_m3_sign",0),("contact_geometry_confirmed",False),("contact_geometry_reference",""),("service_source_confirmed",False),("left_effective_area_m2",.577),("right_effective_area_m2",0),("effective_area_reference","")])
def test_contact_and_effective_area_guards(case,field,value):
    p,c=case;auto_config(c);c[field]=value
    with pytest.raises(ValueError):calculate(p,c)

def test_contact_without_resistance_is_not_acceptance(case):
    p,c=case;auto_config(c);c["resistance_mode"]="none"
    r=calculate(p,c);assert r["resistance"] is None and r["contact"]["screen_ok"]
    assert r["status"].startswith("DEMAND ONLY")

def test_manual_contact_requires_separate_evidence(case):
    p,c=case;auto_config(c);c["contact_mode"]="external_verified";c["min_compression_mpa"]=2.
    with pytest.raises(ValueError,match="Separate verified"):calculate(p,c)
    c["external_contact_reference"]="Synthetic analysis"
    assert calculate(p,c)["resistance"]["min_compression_mpa"]==2.

def test_contact_service_source_invalidation(case):
    p,c=case;auto_config(c);save(p,c)
    p["fea_results"]["stage_imports"]["service"]["records"][0]["P"]+=1
    assert "STALE" in current(p)[1]

def test_legacy_old_record_requires_recalculation(case):
    p,c=case;save(p,c)
    p["joint_envelope_review"]["result"]["version"]=1
    assert current(p)[0] is None


def test_same_force_file_cannot_be_both_roles(case):
    p,c=case
    p["fea_results"]["stage_imports"]["uls"]=deepcopy(p["joint_uls_source"])
    with pytest.raises(ValueError,match="source-role conflict"):save(p,c)
    p["joint_uls_source"]["sha256"]="a"*64
    with pytest.raises(ValueError,match="source-role conflict"):save(p,c)
    c["source"]="existing"
    with pytest.raises(ValueError,match="separate concrete-only"):save(p,c)


def enable_transfer(c):
    c.update(review_transfer_contact=True,transfer_source_confirmed=True,
        transfer_reference="Synthetic transfer / age / project limits only",transfer_min_mpa=.6,transfer_max_mpa=1.)
    return c

def test_transfer_contact_uses_actual_stage_and_withholds_if_outside(case):
    p,c=case;enable_transfer(auto_config(c))
    r=save(p,c)["result"];t=r["transfer_contact"]
    assert t["stage"]=="transfer" and t["included_cuts"]==4 and t["cases"]==1
    assert t["min_mpa"]==pytest.approx(.703125-.05)
    assert t["max_mpa"]==pytest.approx(.796875+.05)
    assert t["screen_ok"] and r["resistance"] is not None
    assert r["resistance"]["min_compression_mpa"]==r["contact"]["min_mpa"] # do not use transfer as ULS capacity input
    q=load_project_json_bytes(serialize_project_json_bytes(p));assert current(q)[0]["result"]["transfer_contact"]==t
    from core.design_summary import snapshot
    assert any(x["Check"]=="Transfer contact" and x["Status"]=="WITHIN SCREEN ONLY" for x in snapshot(q)["checks"])
    d=Document(BytesIO(build_review_docx(q)))
    assert any("Transfer source/limits" in para.text for para in d.paragraphs)
    c["transfer_min_mpa"]=.7
    r=calculate(p,c)
    assert not r["transfer_contact"]["screen_ok"] and r["resistance"] is None
    assert "TRANSFER CONTACT SCREEN NOT SATISFIED" in r["status"]
    c["resistance_mode"]="none"
    assert "DEMAND ONLY" in calculate(p,c)["status"]
    q["fea_results"]["stage_imports"]["transfer"]["records"][0]["P"]+=1
    assert current(q)[0] is None

@pytest.mark.parametrize("field,value",[
    ("transfer_source_confirmed",False),("transfer_reference",""),("transfer_min_mpa",0.),("transfer_max_mpa",.5)])
def test_transfer_contact_requires_stage_specific_evidence(case,field,value):
    p,c=case;enable_transfer(auto_config(c));c[field]=value
    with pytest.raises(ValueError):calculate(p,c)

def test_transfer_disabled_is_not_assessed(case):
    p,c=case;auto_config(c);save(p,c)
    from core.design_summary import snapshot
    assert current(p)[0]["result"]["transfer_contact"] is None
    assert any(x["Check"]=="Transfer contact" and x["Status"]=="NOT EVALUATED IN APP" for x in snapshot(p)["checks"])
    # A previous schema-4 record lacking the newly optional key remains readable.
    from core.joint_envelope import digest
    r=p["joint_envelope_review"];del r["result"]["transfer_contact"]
    r["fingerprint"]=digest({k:v for k,v in r.items() if k!="fingerprint"})
    assert current(p)[0] and any(x["Check"]=="Transfer contact" and x["Status"]=="NOT EVALUATED IN APP" for x in snapshot(p)["checks"])
