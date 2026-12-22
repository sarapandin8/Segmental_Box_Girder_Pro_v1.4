from copy import deepcopy
from io import BytesIO
from itertools import product
import numpy as np
import pytest
from docx import Document
from openpyxl import Workbook
from core.sls_stress_review import (_coefficient,_evaluate_group,case_limits_template,evaluate,save_review,current_review)
from core.fea_results import read_csibridge_force_workbook
from core.section_geometry import calculate_section_properties
from core.bg40_defaults import BG40_DEFAULT
from core.project_io import serialize_project_json_bytes,load_project_json_bytes
from core.design_review_report import build_review_docx

def workbook(stage):
    w=Workbook();s=w.active;s.title="Bridge Object Forces"
    s.append(["TABLE:  Bridge Object Forces"])
    s.append(["BridgeObj","SectCutNum","Distance","LocType","OutputCase","CaseType","StepType","P","V2","V3","T","M2","M3"])
    s.append(["Text","Unitless","m","Text","Text","Text","Text","KN","KN","KN","KN-m","KN-m","KN-m"])
    for cut,x,side in [(1,0.,"After"),(2,5.,"Before"),(3,5.,"After"),(4,10.,"Before")]:
        for step,P,M2,M3 in ([("",-6000,50,100)] if stage=="transfer" else [("Min",-6000,-100,-200),("Max",-3000,150,300)]):
            s.append(["B2_SPAN1",cut,x,side,"CASE_"+stage,"Combination",step,P,0,0,0,M2,M3])
    b=BytesIO();w.save(b);return b.getvalue()

def fixture():
    p=deepcopy(BG40_DEFAULT)
    # 4m × 2m solid rectangular section
    rows=[dict(loop_name="Structural Polygon 1",point_no=i+1,x_mm=x,y_mm=y) for i,(x,y) in enumerate([(0,0),(4000,0),(4000,2000),(0,2000)])]
    props=calculate_section_properties(rows)
    p["section"].update(coordinate_rows=rows,Ac_m2=props["A_m2"],I33_m4=props["I33_m4"],I22_m4=props["I22_m4"],S_top_m3=props["S_top_m3"],S_bottom_m3=props["S_bottom_m3"],xcg_from_left_m=props["xcg_from_left_m"],ycg_from_bottom_m=props["ycg_from_bottom_m"],yt_from_top_m=props["yt_from_top_m"],B_m=props["width_m"],D_m=props["depth_m"])
    p["project"].update(name="TEST",bridge_object="B2_SPAN1",span_m=11.)
    p["fea_results"]["stage_imports"]={s:read_csibridge_force_workbook(workbook(s),filename=s+".xlsx",stage=s) for s in ("transfer","service")}
    cfg=dict(confirmed=True,run_reference="TEST RUN",pt_basis="TEST CSI only",geometry_reference="TEST rectangle",start_m=0.,end_m=10.,m2_sign=-1,m3_sign=-1,limits=case_limits_template(p))
    return p,cfg

def test_rectangle_single_state_and_envelope():
    p,c=fixture();r=evaluate(p,c)
    # 6000 / 8 = 750 kPa; M3 / S3 = 37.5 kPa; M2 / S2 = 9.375 kPa.
    tr=r["summaries"][1]
    assert tr["Min (MPa)"]==pytest.approx(-.796875)
    assert tr["Max (MPa)"]==pytest.approx(-.703125)
    assert r["included_cuts"]==r["total_cuts"]==4 and r["span_m"]==10
    env=r["summaries"][0];assert env["Source mode"]=="INDEPENDENT COMPONENT BOUND"
    assert all(s["Status"]=="LIMIT NOT SET" for s in r["summaries"])
    assert env["Min (MPa)"]==pytest.approx(-.890625)
    assert env["Max (MPa)"]==pytest.approx(-.234375)
    assert tr["face_summary"]["Top min (MPa)"]==pytest.approx(-.796875)
    assert tr["face_summary"]["Bottom max (MPa)"]==pytest.approx(-.703125)
    assert len(set(env["max_governing"]["max_trace"]["source_rows"].values()))>=1

def test_bound_encloses_all_corner_vectors_unsymmetric():
    basis=dict(A_m2=3.,I22_m4=2.3,I33_m4=1.2,Ixy_m4=.4,cx_mm=100.,cy_mm=100.,verts_mm=[[0,0],[1000,0],[100,800]])
    coeff=_coefficient(basis,1,-1)
    rows=[dict(StepType=step,SourceState="COMPONENT ENVELOPE",SourceRow=n,P=P,M2=M2,M3=M3) for step,n,P,M2,M3 in [("Min",4,-50,-10,-20),("Max",5,25,30,60)]]
    a,b,*_=_evaluate_group(rows,coeff,basis["verts_mm"])
    values=np.array([coeff@x for x in product([-50,25],[-10,30],[-20,60])])
    assert a==pytest.approx(values.min()) and b==pytest.approx(values.max())

def test_limits_stale_and_docx_roundtrip():
    p,c=fixture()
    for l in c["limits"]:l.update({"Compression limit (MPa)":.76,"Tension limit (MPa)":0.,"Limit reference":"Synthetic test only"})
    r=save_review(p,c)
    assert r["summaries"][0]["Status"]=="BOUND EXCEEDS — REVIEW"
    assert r["summaries"][1]["Status"]=="STRESS EXCEEDS LIMIT"
    p=load_project_json_bytes(serialize_project_json_bytes(p),"test.json")
    assert current_review(p)[0] is not None
    doc=Document(BytesIO(build_review_docx(p)))
    txt=" ".join(x.text for x in doc.paragraphs)+" ".join(c.text for t in doc.tables for r in t.rows for c in r.cells)
    assert "BOUND EXCEEDS" in txt and "DRAFT" in txt and "Excel rows" in txt
    p["materials"]["fc_mpa"]+=1
    assert current_review(p)[0] is None
    doc=Document(BytesIO(build_review_docx(p)))
    assert not any("BOUND EXCEEDS" in c.text for t in doc.tables for r in t.rows for c in r.cells)
    assert any("STALE" in x.text for x in doc.paragraphs)

@pytest.mark.parametrize("change,pattern",[
    ("geometry","reconcile"),("sign","axis"),("confirmation","Confirm"),("limits","reference"),("missing_M2","M2"),("inverted","inverted")])
def test_source_gates(change,pattern):
    p,c=fixture()
    if change=="geometry":p["section"]["Ac_m2"]+=.1
    if change=="sign":c["m2_sign"]=0
    if change=="confirmation":c["confirmed"]=False
    if change=="limits":c["limits"][0]["Compression limit (MPa)"]=1;c["limits"][0]["Tension limit (MPa)"]=0
    if change=="missing_M2":del p["fea_results"]["stage_imports"]["service"]["units"]["M2"]
    if change=="inverted":next(r for r in p["fea_results"]["stage_imports"]["service"]["records"] if r["StepType"]=="Min")["M2"]=1e6
    with pytest.raises(ValueError,match=pattern):evaluate(p,c)


def test_readonly_display_cache_refresh_does_not_invalidate():
    p,c=fixture();save_review(p,c)
    p["load_components"]["wind_c_ws"]=1.234
    p["prestress"]["V_over_S_in"]=2.345
    assert current_review(p)[0] is not None
    p["load_components"]["wind_dtot_ws_m"]+=.1
    assert current_review(p)[0] is None

def test_aashto2020_conservative_presets():
    from core.sls_stress_review import code_preset_limits, wall_reduction
    p,c=fixture()
    p["project"]["design_code"]="AASHTO LRFD 2020 Section 5 + EN Actions"
    p["materials"].update(fc_mpa=60.,fci_mpa=50.)
    choices=[{"Stage":x["Stage"],"Case":x["Case"],"Rule":"Temporary — 0.65 fci" if x["Stage"]=="transfer" else "Permanent + transient — 0.60 phi_w fc"} for x in c["limits"]]
    out=code_preset_limits(p,choices,20.,True)
    assert out[0]["Compression limit (MPa)"]==pytest.approx(32.5)
    assert out[1]["Compression limit (MPa)"]==pytest.approx(31.5)
    assert all(x["Tension limit (MPa)"]==0 for x in out)
    assert wall_reduction(15)==1 and wall_reduction(25)==.75 and wall_reduction(35)==.75
    for x in (0,35.1,None):
        with pytest.raises(ValueError):wall_reduction(x)
    choices[1]["Rule"]="Strict combined screen — min(0.45, 0.60 phi_w) fc"
    out=code_preset_limits(p,choices,20.,True)
    assert out[1]["Compression limit (MPa)"]==pytest.approx(27.)
    c.update(limit_mode="aashto_screen",preset_choices=choices,wall_slenderness=20.,normal_weight=True)
    r=save_review(p,c)
    assert all(x["Status"]=="WITHIN ENTERED LIMITS" for x in r["summaries"])
    assert current_review(load_project_json_bytes(serialize_project_json_bytes(p),"test.json"))[0]
    with pytest.raises(ValueError):code_preset_limits(p,choices,20.,False)
    with pytest.raises(ValueError):code_preset_limits(p,choices[:-1],20.,True)
