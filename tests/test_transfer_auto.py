"""Synthetic model only. Independent equilibrium and input-gate tests."""
from copy import deepcopy
from io import BytesIO
import math
import pytest
import numpy as np
from docx import Document
from test_principal_tension import adopt,OUTER,HOLE,box_fixture
from test_segmental_loss import fixture,paired_fixture
from core.segmental_loss import solve,input_fingerprint,schedule_rows
from core.loss_engineering_audit import compare_loss
from core.transfer_auto import evaluate,save,current,_stress_limits
from core.tendon_adoption import tendon_model_fingerprint
from core.project_io import serialize_project_json_bytes,load_project_json_bytes
from core.design_summary import snapshot
from core.report_export import prepare_report

def example(*,sloped=False,paired=False,wobble=0.,slip=0.,jack_end=False,asymmetric=False):
    p,_=box_fixture()
    _,model,s,lc=(paired_fixture() if paired else fixture())
    p["project"].update(bridge_object="S1",span_m=11.,tendon_system="External / Unbonded PT",design_code="AASHTO LRFD 2020")
    p["materials"].update(fc_mpa=50.,fci_mpa=40.,fpu_mpa=1860.,fpy_mpa=1674.,Ep_mpa=197000.,gamma_c_kn_m3=25.)
    for t in model["tendons"]:
        t["jack_from"]="End" if jack_end else "Start"
        for row in t["vertical_profile"]:row["dp_top_m"]=1.
        if sloped:
            t["vertical_profile"].insert(1,{"x_m":5.,"dp_top_m":1.5,"seg_type":"Linear"})
        if paired:
            # two mirrored simultaneous pairs, all positions inside void
            for row in t["horizontal_profile"]:row["horiz_off_m"]*=.5
    if asymmetric:
        for row in model["tendons"][0]["horizontal_profile"]:row["horiz_off_m"]+=.1
    s["rows"]=schedule_rows(model)
    if paired:
        for i,row in enumerate(s["rows"]):row["Sequence"]=i//2+1
    model["total_area_mm2"]=sum(t["area_mm2"] for t in model["tendons"])
    model["model_fingerprint"]=tendon_model_fingerprint(model)
    s["source_fingerprint"]=model["model_fingerprint"]
    p["tendon_layout"]={"model":deepcopy(model),"adopted_model":model,"actual_strand_schedule":s}
    p["fea_results"]["stage_imports"]={}
    p["prestress"].update(mu_external=.15 if sloped else 0.,wobble_external_per_m=wobble,anchor_set_mm=slip,RH_percent=75.)
    lc["self_weight_kn_m"]=p["section"]["Ac_m2"]*25.
    if sloped:lc["deviator_allowance_rad"]=.04
    r=solve(p,model,s,lc,cells=160,steps=100)
    r["input_fingerprint"]=input_fingerprint(p,model,s,lc);r["convergence_loss_pct_points"]=.001
    r["engineering_audit"]=compare_loss(p,model,s,lc,r);r["engineering_audit"]["input_fingerprint"]=r["input_fingerprint"]
    assert r["engineering_audit"]["passed"],r["engineering_audit"]["delta_loss_pp"]
    p["prestress"].update(segmental_time_step_inputs=lc,segmental_time_step_result=r)
    c=dict(confirmed=True,reference="SYNTHETIC simple supports and B-regions only",ranges=[[1.,4.],[6.,9.]],
        tmin_mm=300.,transverse_mpa=0.,other_tau_mpa=0.,limit_source="aashto_2020_normal_weight",normal_weight_confirmed=True)
    return p,c,r

@pytest.fixture(scope="module")
def straight():
    return example()
@pytest.fixture(scope="module")
def drape():
    return example(sloped=True,paired=True,slip=2.,wobble=.001)

def test_straight_centered_no_fea_analytic(straight):
    p,c,loss=deepcopy(straight);r=save(p,c)
    assert not p["fea_results"]["stage_imports"]
    assert r["span_m"]==10 and r["covered_m"]==6
    assert r["q_kn_m"]==pytest.approx(3.24*25)
    assert r["reaction_kn"]==pytest.approx(r["q_kn_m"]*5)
    for a in r["rows"]:
        x=a["x_m"];assert a["V_mid_kn"]==pytest.approx(r["q_kn_m"]*(5-x))
        assert a["P_mid_kn"]==pytest.approx(-loss["release_pe_kn"])
        assert a["M_mid_knm"]==pytest.approx(r["q_kn_m"]*x*(10-x)/2)
        assert a["Vpt_max_kn"]==pytest.approx(0)
    assert current(p)[0]["governing"]==r["governing"]
    assert any(z["Check"]=="Automatic transfer web principal tension" for z in snapshot(p)["checks"])
    q=load_project_json_bytes(serialize_project_json_bytes(p));assert current(q)[0]
    q["materials"]["gamma_c_kn_m3"]+=1
    assert current(q)[0] is None

def test_draped_paired_projection_once_and_interval_bound(drape):
    p,c,loss=deepcopy(drape)
    r=evaluate(p,c)
    # Downward tangent initially, upward after midspan. Physical stress
    # model is separated from this independent signed free-body test.
    for a in r["rows"]:
        x=a["x_m"]
        assert a["Vpt_min_kn"]<0 if x<5 else a["Vpt_min_kn"]>0
        assert a["V_min_kn"]==pytest.approx(a["Vg_min_kn"]+a["Vpt_min_kn"])
        assert a["V_max_kn"]==pytest.approx(a["Vg_max_kn"]+a["Vpt_max_kn"])
        assert a["M_max_knm"]==pytest.approx(a["M_g_max_knm"]+a["Mpt_max_knm"])
        assert a["P_min_kn"]<=a["P_mid_kn"]<=a["P_max_kn"]
        assert a["V_min_kn"]<=a["V_mid_kn"]<=a["V_max_kn"]
        assert a["M_min_knm"]<=a["M_mid_knm"]<=a["M_max_knm"]
        assert a["dc"]==pytest.approx(a["principal_mpa"]/r["limit_mpa"])
    assert all(not (a["start_m"]<5<a["end_m"]) for a in r["rows"])

@pytest.mark.parametrize("delta",[
    {"confirmed":False},{"reference":""},{"ranges":[[1,11]]},{"ranges":[[1,4],[3,5]]},{"ranges":[]},
    {"tmin_mm":0},{"transverse_mpa":None},{"other_tau_mpa":-1},{"normal_weight_confirmed":False}])
def test_review_guards(straight,delta):
    p,c,r=deepcopy(straight);c.update(delta)
    with pytest.raises(ValueError):evaluate(p,c)

def test_asymmetric_and_stale_release_rejected(drape):
    p,c,r=deepcopy(drape)
    # Even if historical result looks current, the real model must be mirrored.
    model=p["tendon_layout"]["adopted_model"]
    for z in model["tendons"][0]["horizontal_profile"]:z["horiz_off_m"]+=.1
    p["tendon_layout"]["model"]=deepcopy(model)
    with pytest.raises(ValueError,match="mirror|loss result|fingerprint"):evaluate(p,c)
    p,c,r=deepcopy(drape);p["prestress"]["segmental_time_step_result"]["tendons"][0]["Pe release (kN)"]+=100
    with pytest.raises(ValueError,match="reconcile"):evaluate(p,c)

def test_analytic_seating_peak_enclosed():
    # F_j exp(-h) and trial exp(h) intersect within the chord; endpoints alone
    # cannot bound the maximum. Include it explicitly.
    path=dict(u=np.array([[1.,0,0]]),arc=np.array([0.,10.]),knots=np.array([0.,10.]),
        mu=0.,k=.1,angle=np.array([0.,0.]),bend=np.array([0,0]),end="start",fj=1000.,allow=0.,seat=500.,offset=(-20.,-10.))
    lo,hi=_stress_limits(path,0,0.,10.)
    sample=[min(1000*math.exp(-x/10),500*math.exp(x/10)) for x in np.linspace(0,10,10000)]
    assert lo<=min(sample)-20 and hi>=max(sample)-10
    assert hi==pytest.approx(math.sqrt(500000)-10)

def test_export_report_and_manual_limit(straight):
    p,c,r=deepcopy(straight);c.update(limit_source="manual",limit_mpa=None)
    save(p,c);b=prepare_report(p,"standard")
    assert "Automatic transfer web principal tension" in b.markdown
    d=Document(BytesIO(b.word))
    assert any("8.10 Automatic transfer" in a.text for a in d.paragraphs)
    assert any("Spatial tendon force trace" in a.text for a in d.paragraphs)
    c.update(limit_mpa=.001,limit_reference="QA")
    r=evaluate(p,c);assert r["status"].startswith("BOUND EXCEEDS")

def test_fresh_asymmetric_schedule_blocks_automatic():
    p,c,r=example(sloped=True,paired=True,asymmetric=True)
    with pytest.raises(ValueError,match="mirror tendon"):evaluate(p,c)

def test_end_jacking_and_analytic_seating():
    from core.transfer_auto import _seat_exact
    seat,mean=_seat_exact(np.array([0.,10.]),np.array([0.,0.]),np.array([0,0]),"end",0.,0.,0.,1395.,6.,197000.)
    assert mean==pytest.approx(1395-197000*.006/10)
    assert seat==pytest.approx(mean)
    p,c,r=example(sloped=True,paired=True,slip=2.,wobble=.001,jack_end=True)
    a=evaluate(p,c)
    assert a["governing"]["principal_mpa"]>=0

def test_existing_csi_diagnostic_cut_sides_and_staleness(straight):
    from openpyxl import load_workbook
    from test_sls_stress_review import workbook
    from core.fea_results import read_csibridge_force_workbook
    from core.transfer_auto import comparison_cases
    p,c,r=deepcopy(straight)
    # Modify synthetic CSI workbook to have common stations 4 and 6, preserving
    # Before/After identity at the two ends of separately reviewed regions.
    w=load_workbook(BytesIO(workbook("transfer")));s=w.active
    for row in range(4,s.max_row+1):
        s.cell(row,1,"S1")
    s.cell(5,3,4.);s.cell(6,3,6.)
    buf=BytesIO();w.save(buf)
    p["fea_results"]["stage_imports"]["transfer"]=read_csibridge_force_workbook(buf.getvalue(),filename="QA transfer.xlsx",stage="transfer")
    assert comparison_cases(p,10)==["CASE_transfer"]
    c.update(compare_case="CASE_transfer",compare_confirmed=False)
    with pytest.raises(ValueError,match="Confirm the existing"):evaluate(p,c)
    c["compare_confirmed"]=True
    a=save(p,c);cp=a["comparison"]
    assert [(v["cut"],v["side"]) for v in cp["rows"]]==[(2,"Before"),(3,"After")]
    assert cp["max_p_delta_kn"]>0
    assert cp["max_m2_knm"]==50
    assert current(p)[0]
    p["fea_results"]["stage_imports"]["transfer"]["records"][1]["P"]-=1
    assert current(p)[0] is None
