"""Independent analytic / synthetic QA only, not a BG45 calculation."""
from copy import deepcopy
from io import BytesIO
from itertools import product
import math
import numpy as np
import pytest
from docx import Document
from test_sls_stress_review import fixture
from core.section_geometry import calculate_section_properties
from core.sls_stress_review import evaluate, save_review, current_review, section_basis
from core.principal_tension import geometry, principal_stress
from core.project_io import serialize_project_json_bytes,load_project_json_bytes
from core.design_summary import snapshot
from core.report_export import prepare_report
from core.report_style import REPORT_MODES

def adopt(p,outer,hole=None):
    rows=[]
    for name,poly in [("Structural Polygon 1",outer),("Opening Polygon 1",hole)]:
        if poly:rows.extend(dict(loop_name=name,point_no=i+1,x_mm=x,y_mm=y) for i,(x,y) in enumerate(poly))
    props=calculate_section_properties(rows)
    p["section"].update(coordinate_rows=rows,Ac_m2=props["A_m2"],I33_m4=props["I33_m4"],I22_m4=props["I22_m4"],S_top_m3=props["S_top_m3"],S_bottom_m3=props["S_bottom_m3"],xcg_from_left_m=props["xcg_from_left_m"],ycg_from_bottom_m=props["ycg_from_bottom_m"],yt_from_top_m=props["yt_from_top_m"],B_m=props["width_m"],D_m=props["depth_m"])

OUTER=[(0,0),(4000,0),(4000,2000),(0,2000)]
HOLE=[(300,300),(3700,300),(3700,1700),(300,1700)]

def box_fixture():
    p,c=fixture();adopt(p,OUTER,HOLE)
    # V2 and T extrema on different rows, lateral demand nonzero,
    # different stages, all repeated cut sides retained.
    for stage in ("transfer","service"):
        for r in p["fea_results"]["stage_imports"][stage]["records"]:
            v,t,l=(1000,200,10) if stage=="transfer" else (-1500,-100,12) if r["StepType"]=="Min" else (900,250,20)
            r.update(V2=v,V3=l,T=t)
    c["principal_tension"]=dict(enabled=True,confirmed=True,tmin_mm=300.,ao_min_m2=3.7*1.7,transverse_mpa=.2,other_tau_mpa=.1,
        geometry_reference="SYNTHETIC RECTANGULAR BOX",additional_stress_reference="SYNTHETIC ADDED STRESS BOUNDS",
        limits=[{"Stage":x["Stage"],"Case":x["Case"],"Limit (MPa)":.5 if x["Stage"]=="service" else 1.,"Reference":"SYNTHETIC LIMIT"} for x in c["limits"]])
    return p,c

def test_hollow_rectangle_q_and_full_cut_screen():
    p,c=box_fixture();r=evaluate(p,c);q=r["principal_tension"];g=q["geometry"]
    expected=(4000*2000**2-3400*1400**2)/8
    assert g["Qmax_mm3"]==pytest.approx(expected)
    assert g["I33_mm4"]==pytest.approx((4000*2000**3-3400*1400**3)/12)
    assert len(q["rows"])==8 and len(q["summaries"])==2
    a=next(x for x in q["rows"] if x["Stage"]=="service")
    assert (a["V2"],a["T"],a["V3"])==(1500,250,20)
    assert a["V2_source_row"]!=a["T_source_row"]
    assert a["tau_v_mpa"]==pytest.approx(1500e3*expected/(2*g["I33_mm4"]*300))
    assert a["tau_t_mpa"]==pytest.approx(250e6/(2*6.29e6*300))
    tau=a["tau_v_mpa"]+a["tau_t_mpa"]+.1
    assert a["principal_mpa"]==pytest.approx(max(0,np.linalg.eigvalsh([[a["sigma_x_mpa"],tau],[tau,.2]])[-1]))
    assert q["numeric_audit"]["case_cut_checks"]==8
    assert q["numeric_audit"]["max_abs_error_mpa"]<1e-9
    assert a["D/C"]==pytest.approx(a["principal_mpa"]/.5)
    assert a["Status"]=="BOUND EXCEEDS — REVIEW"

def test_principal_bound_covers_signed_combinations():
    for sx,sy,v,t,extra in product((-10.,-1.,2.),(-.4,.2),(-3.,0,4.),(-2.,0,1.),(-.3,.1)):
        bound=principal_stress(2.,.2,7.3)
        actual=np.linalg.eigvalsh([[sx,v+t+extra],[v+t+extra,sy]])[-1]
        assert bound>=actual-1e-12

def test_demand_only_and_missing_screen_explicit():
    p,c=box_fixture()
    del c["principal_tension"]
    save_review(p,c)
    assert any(a["Check"]=="Web principal tension" and a["Status"]=="NOT EVALUATED" for a in snapshot(p)["checks"])
    p,c=box_fixture();c["principal_tension"]["limits"][0].update({"Limit (MPa)":None,"Reference":""})
    r=save_review(p,c)
    assert r["principal_tension"]["summaries"][1]["D/C"] is None
    assert any(a["Status"]=="LIMIT NOT SET" and "principal" in a["Check"] for a in snapshot(p)["checks"])

@pytest.mark.parametrize("change,match",[
    ("solid","one void"),("asymmetry","symmetric"),("no_confirmation","Confirm"),("zero_thickness","thickness"),
    ("oversized_area","implausible"),("no_lateral_bound","nonzero V3"),("no_ref","reference"),
    ("negative_transverse","transverse"),("zero_limit","limit"),("missing_limit_mapping","map every"),
    ("bad_units","import and reconcile"),("inverted","inverted")])
def test_reject_unsupported_or_unreviewed_input(change,match):
    p,c=box_fixture();pc=c["principal_tension"]
    if change=="solid":adopt(p,OUTER)
    if change=="asymmetry":adopt(p,OUTER,[(x+5,y) for x,y in HOLE])
    if change=="no_confirmation":pc["confirmed"]=False
    if change=="zero_thickness":pc["tmin_mm"]=0.
    if change=="oversized_area":pc["ao_min_m2"]=100.
    if change=="no_lateral_bound":pc["other_tau_mpa"]=0.
    if change=="no_ref":pc["additional_stress_reference"]=""
    if change=="negative_transverse":pc["transverse_mpa"]=-1.
    if change=="zero_limit":pc["limits"][0]["Limit (MPa)"]=0.
    if change=="missing_limit_mapping":pc["limits"].pop()
    if change=="bad_units":p["fea_results"]["stage_imports"]["transfer"]["units"]["T"]="KN"
    if change=="inverted":next(r for r in p["fea_results"]["stage_imports"]["service"]["records"] if r["StepType"]=="Min")["V2"]=10000.
    with pytest.raises(ValueError,match=match):evaluate(p,c)

def test_snapshot_roundtrip_and_source_change():
    p,c=box_fixture();save_review(p,c)
    q=load_project_json_bytes(serialize_project_json_bytes(p))
    r,state=current_review(q)
    assert r and r["principal_tension"]
    q["fea_results"]["stage_imports"]["service"]["records"][0]["V2"]-=1
    assert current_review(q)[0] is None
    assert all(a["Value"] is None for a in snapshot(q)["checks"])

def test_report_modes_share_principal_results(tmp_path):
    p,c=box_fixture();save_review(p,c);rows=[]
    for mode in REPORT_MODES:
        bundle=prepare_report(p,mode)
        d=Document(BytesIO(bundle.word))
        assert any(a.text=="8.9 Web principal tensile stress" for a in d.paragraphs)
        body=" ".join(x.text for t in d.tables for row in t.rows for x in row.cells)
        assert "Principal tensile bound" in body and "SYNTHETIC" in " ".join(a.text for a in d.paragraphs)
        assert "Service web principal tension" in bundle.markdown and "Service web principal tension" in bundle.csv.decode("utf-8-sig")
        rows.append([[[x.text for x in row.cells] for row in t.rows] for t in d.tables[:3]])
    assert rows[0]==rows[1]==rows[2]


def use_preset(p,c):
    p["materials"].update(fc_mpa=50.,fci_mpa=40.)
    pc=c["principal_tension"]
    pc["normal_weight_confirmed"]=True
    for a in pc["limits"]:
        a.update({"Limit (MPa)":None,"limit_source":"aashto_2020_normal_weight","Reference":"SYNTHETIC CASE AND AGE CONFIRMED"})
    return pc

def test_normal_weight_preset_is_stage_specific_and_traced():
    p,c=box_fixture();use_preset(p,c)
    from core.principal_tension import preset_limit
    expected={s:.110*math.sqrt(6.89475729316836*fc) for s,fc in (("transfer",40.),("service",50.))}
    for stage,v in expected.items():assert preset_limit(p,stage,True)["limit_mpa"]==pytest.approx(v)
    r=save_review(p,c)["principal_tension"]
    for a in r["rows"]:
        assert a["limit_mpa"]==pytest.approx(expected[a["Stage"]])
        assert a["D/C"]==pytest.approx(a["principal_mpa"]/expected[a["Stage"]])
        assert a["limit_basis"]["strength_field"]==("fci_mpa" if a["Stage"]=="transfer" else "fc_mpa")
        assert "5.9.2.3.3" in a["limit_ref"]
    q=load_project_json_bytes(serialize_project_json_bytes(p))
    assert current_review(q)[0]["principal_tension"]["summaries"]==r["summaries"]
    d=Document(BytesIO(prepare_report(q,"standard").word))
    assert any(cell.text=="Derived principal limit" for t in d.tables for row in t.rows for cell in row.cells)
    q["materials"]["fci_mpa"]-=1
    assert current_review(q)[0] is None

@pytest.mark.parametrize("change,match",[
    ("normalweight","normal-weight"),("wrongcode","design basis"),("age","strength range"),
    ("explicitref","case, material age"),("mixed","manual limit"),("unknown","Unknown")])
def test_preset_cannot_be_implicitly_applied(change,match):
    p,c=box_fixture();pc=use_preset(p,c)
    if change=="normalweight":pc["normal_weight_confirmed"]=False
    if change=="wrongcode":p["project"]["design_code"]="EN"
    if change=="age":p["materials"]["fci_mpa"]=60.
    if change=="explicitref":pc["limits"][0]["Reference"]=""
    if change=="mixed":pc["limits"][0]["Limit (MPa)"]=1.
    if change=="unknown":pc["limits"][0]["limit_source"]="unrecognized"
    with pytest.raises(ValueError,match=match):evaluate(p,c)
