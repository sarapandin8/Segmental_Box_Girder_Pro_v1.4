from copy import deepcopy
from io import BytesIO
from math import cos, radians
import pytest
from docx import Document
from core.member_shear_torsion import evaluate, save as save_member, current as current_member
from core.joint_envelope import calculate, save as save_joint, current as current_joint
from core.shear_torsion_audit import member_audit, joint_demand_audit, contact_corner_check, corners
from core.shear_torsion_figures import ordered_rows
from core.design_review_report import build_review_docx
from test_joint_envelope import case, auto_config
from test_member_shear_torsion import cfg

def test_member_all_corners_and_cut_states(cfg):
    p,c=cfg;r=evaluate(p,c)
    a=r["numeric_audit"]
    assert a["case_cut_checks"]==len(r["rows"])
    assert a["corner_checks"]==8*len(r["rows"])
    assert a["max_dc_difference"]<1e-9
    assert a["max_steel_rate_difference"]<1e-9

@pytest.mark.parametrize("defect",["capacity","steel","trace","remove","governing","provided"])
def test_reject_corrupted_member(cfg,defect):
    p,c=cfg
    c.update(compare_reinforcement=True,reinforcement_confirmed=True,reinforcement_reference="QA",
             web_available_mm2_mm=5.,flange_available_mm2_mm=2.,al_available_mm2=10000.,provided_spacing_mm=150.)
    r=evaluate(p,c)
    if defect=="capacity":r["rows"][0]["dimension_dc"]*=.9
    elif defect=="steel":r["rows"][0]["web_combined_mm2_mm"]+=.1
    elif defect=="trace":r["rows"][0]["v_row"]=-100
    elif defect=="remove":r["rows"].pop()
    elif defect=="governing":r["requirements"]["dimension_dc"]+=.1
    else:r["provided"]["web_dc"]+=.1
    with pytest.raises(ValueError,match="numerical audit"):
        member_audit(p["joint_uls_source"]["records"],c,r,2000.)

def test_joint_global_bound_is_not_reduced(case):
    p,c=case;r=calculate(p,c)
    a=r["numeric_audit"]
    assert a["corner_checks"]==8*a["case_cut_checks"]
    assert a["local_governing"]["bound_kn"]<=r["demand_kn"]
    assert all(x["bound_kn"]<=r["demand_kn"] for x in a["rows"])
    assert a["global_margin_kn"]==pytest.approx(r["demand_kn"]-a["local_governing"]["bound_kn"])
    assert a["resistance_web_checks"]==0
    assert r["resistance"] is None

def test_separate_extrema_not_one_state(case):
    p,c=case
    records=deepcopy(p["joint_uls_source"]["records"])
    # Small isolated audit fixture. Max shear and max torque at different cuts.
    for rr in records:
        if rr["SectCutNum"]==1:
            rr["V2"]=400 if rr["StepType"]=="Max" else -300
            rr["T"]=10 if rr["StepType"]=="Max" else -20
        else:
            rr["V2"]=10 if rr["StepType"]=="Max" else -20
            rr["T"]=200 if rr["StepType"]=="Max" else -250
    ex={"components":{}}
    for field in ("V2","V3","T"):
        r=max(records,key=lambda z:abs(z[field]))
        ex["components"][field]=dict(absolute=abs(r[field]),signed=r[field],case=r["OutputCase"],cut=r["SectCutNum"],x_m=r["Distance"],side=r["LocType"],row=r["SourceRow"],step=r["StepType"] or "Single")
    g=400*.5/cos(radians(20))+100+250*2/10
    a=joint_demand_audit(records,c,ex,g)
    assert a["global_margin_kn"]>0
    with pytest.raises(ValueError,match="global demand"):joint_demand_audit(records,c,ex,g-1)

def test_reject_inverted_or_false_source_state(case):
    p,c=case;rows=deepcopy(p["joint_uls_source"]["records"][:2])
    rows[0]["SourceState"]="SINGLE STATE"
    with pytest.raises(ValueError,match="source-state"):corners(rows,("V2","T","V3"))
    rows[0]["SourceState"]="COMPONENT ENVELOPE"
    for row in rows:row["V2"]=0 if row["StepType"]=="Max" else 1
    with pytest.raises(ValueError,match="inverted"):corners(rows,("V2","T","V3"))

def test_contact_and_resistance_numerical_trace(case):
    p,c=case;auto_config(c);r=calculate(p,c)
    for k in ("contact","service_contact"):
        a=r[k]["numeric_audit"]
        assert a["max_difference_mpa"]<1e-10 and a["vertex_corner_checks"]>0
    assert r["numeric_audit"]["resistance_web_checks"]==2

def test_independent_contact_inertia_coupling():
    # Distinct centroidal axes and Ixy; explicit unit-force and normal stress.
    rs=[dict(StepType="",SourceState="SINGLE STATE",SourceRow=8,P=-1000.,M2=100.,M3=-150.)]
    b=dict(A_m2=2.,I33_m4=3.,I22_m4=2.,Ixy_m4=.5,cx_mm=0.,cy_mm=0.,
           verts_mm=[[-1000.,-1000.],[1000.,-1000.],[1000.,1000.],[-1000.,1000.]])
    gx=(300.+75.)/5.75;gy=(-300.-50.)/5.75
    lo=.5-(abs(gx)+abs(gy))/1000
    hi=.5+(abs(gx)+abs(gy))/1000
    n,d=contact_corner_check(rs,b,1,1,lo,hi)
    assert n==4 and d<1e-10
    with pytest.raises(ValueError,match="contact minimum"):contact_corner_check(rs,b,1,1,lo+.01,hi)

def test_before_after_order_and_no_case_mixing():
    x=[dict(case="A",cut=1,x_m=1.,side="After",bound_kn=30.),
       dict(case="A",cut=8,x_m=1.,side="Before",bound_kn=10.),
       dict(case="B",cut=8,x_m=1.,side="Before",bound_kn=100.)]
    z=ordered_rows(x,["bound_kn"],"A")
    assert [r["bound_kn"] for r in z]==[10,30]
    assert [r["side"] for r in z]==["Before","After"]
    assert ordered_rows(x,["bound_kn"])[0]["bound_kn"]==100.

def test_review_versions_and_report_modes(cfg):
    p,c=cfg;save_member(p,c)
    # reuse actual synthetic DXF in p; member and joint share dedicated force role only
    j=dict(source="dedicated",source_confirmed=True,run_reference="QA ONLY",bounds_confirmed=True,bound_reference="QA ONLY",
           joint_type="match-cast dry",ao_min_m2=5.,web_length_max_m=2.,theta_max_deg=20.,g2=.5,g3=1.,resistance_mode="none")
    save_joint(p,j)
    for mode in ("compact","standard","detailed"):
        d=Document(BytesIO(build_review_docx(p,mode=mode)))
        text="\n".join(q.text for q in d.paragraphs)
        assert "Independent member numerical audit" in text and "Global envelope arithmetic verification" in text
        assert "not reduced to the largest local diagnostic" in text
    old=deepcopy(p);old["member_shear_torsion_review"]["result"]["version"]=1
    assert current_member(old)[0] is None
    old=deepcopy(p);old["joint_envelope_review"]["result"]["version"]=3
    assert current_joint(old)[0] is None

def test_dxf_dimension_difference_withholds_resistance(case):
    from core.dxf_geometry_review import save_review
    p,c=case
    r=deepcopy(p["dxf_geometry_reviews"]["shear_keys"]["review"])
    r["depth_mm"]+=100
    save_review(p,r,"actual",True,"QA")
    assert calculate(p,c)["geometry_reconciliation"]["review_required"]
    c.update(resistance_mode="external",contact_confirmed=True,capacity_reference="QA",min_compression_mpa=2.,
             left_r_kn=400.,right_r_kn=500.,contact_mode="external_verified",external_contact_reference="QA")
    with pytest.raises(ValueError,match="dimension difference"):calculate(p,c)
    c["geometry_reconciliation_reference"]="QA: documented difference in datum, not an actual bridge."
    assert calculate(p,c)["resistance"] is not None
