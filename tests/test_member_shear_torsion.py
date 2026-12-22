from copy import deepcopy
from io import BytesIO
from math import sqrt
import pytest
from docx import Document
from core.member_shear_torsion import evaluate,save,current,KSI
from core.project_io import serialize_project_json_bytes,load_project_json_bytes
from core.design_review_report import build_review_docx
from test_joint_envelope import case

@pytest.fixture
def cfg(case):
    p,_=case
    p["project"]["design_code"]="AASHTO LRFD 2020"
    p["materials"]["fy_mpa"]=390.
    c=dict(confirmed=True,normal_weight=True,run_reference="QA ONLY",geometry_reference="QA ONLY",resistance_reference="QA ONLY",fpc_reference="QA ONLY",
           phi=.85,fpc_min_mpa=2,bv_total_mm=600.,be_min_mm=250.,ao_min_m2=5.,ph_max_m=10.,dv_min_mm=1500.,shortest_dimension_mm=1500.,start_m=0.,end_m=10.,compare_reinforcement=False)
    return p,c

def test_si_us_equivalence(cfg):
    p,c=cfg;r=evaluate(p,c);q=r["requirements"]
    # Independent US customary expression, conversion at end.
    fc=50/KSI;fy=390/KSI;fpc=2/KSI;bv=600/25.4;d=1600/25.4;be=250/25.4
    ao=5e6/25.4**2;ph=10000/25.4;kip=4.4482216152605
    k=min(2,1+fpc/(.0632*sqrt(fc)))
    vc=.0632*k*sqrt(fc)*bv*d*kip
    cap=.379*sqrt(fc)*bv*d*kip
    assert r["vc_kn"]==pytest.approx(vc)
    assert r["vn_cap_kn"]==pytest.approx(cap)
    v=400/kip;t=250*1000/(kip*25.4)
    assert q["v_cap_dc"]==pytest.approx(v*kip/(.85*cap))
    assert q["dimension_dc"]==pytest.approx((v/(bv*d)+t/(2*ao*be))/(.474*sqrt(fc)))
    assert q["at_mm2_mm"]==pytest.approx(t/(2*.85*ao*fy)*25.4)
    assert q["al_mm2"]==pytest.approx(t*ph/(2*.85*ao*fy)*25.4**2)
    assert q["web_combined_mm2_mm"]==pytest.approx(q["av_web_mm2_mm"]+q["at_mm2_mm"])
    assert r["provided"] is None

@pytest.mark.parametrize("key,value",[("phi",.9),("fpc_min_mpa",-1),("normal_weight",False),("confirmed",False),("start_m",.1),("end_m",20),("ao_min_m2",10),("be_min_mm",500),("ph_max_m",2),("fpc_reference","")])
def test_input_guards(cfg,key,value):
    p,c=cfg;c[key]=value
    with pytest.raises(ValueError):evaluate(p,c)

def test_provided_and_staleness(cfg):
    p,c=cfg
    c.update(compare_reinforcement=True,reinforcement_confirmed=True,reinforcement_reference="QA ONLY",web_available_mm2_mm=5.,flange_available_mm2_mm=2.,al_available_mm2=10000.,provided_spacing_mm=150.)
    r=save(p,c)["result"]
    assert r["provided"]["web_dc"]==pytest.approx(r["requirements"]["web_combined_mm2_mm"]/5)
    q=load_project_json_bytes(serialize_project_json_bytes(p))
    assert current(q)[0]
    d=Document(BytesIO(build_review_docx(q)))
    assert any("7.1 Member shear" in v.text for v in d.paragraphs)
    assert any("7.3 Shear and torsion reinforcement" in v.text for v in d.paragraphs)
    assert len(d.inline_shapes)>=2
    q["materials"]["fc_mpa"]+=1
    assert "STALE" in current(q)[1]

def test_no_automatic_steel_from_dxf(cfg):
    p,c=cfg;c["compare_reinforcement"]=True
    with pytest.raises(ValueError,match="reinforcement"):evaluate(p,c)

def test_source_role_conflict(cfg):
    p,c=cfg
    p["fea_results"]["stage_imports"]["uls"]=deepcopy(p["joint_uls_source"])
    with pytest.raises(ValueError,match="source-role conflict"):evaluate(p,c)
