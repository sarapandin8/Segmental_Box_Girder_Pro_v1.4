from copy import deepcopy
import math
import pytest
import numpy as np
from test_segmental_loss import fixture, paired_fixture
from test_prestress_handoff import project
from core.segmental_loss import solve,input_fingerprint
from core.prestress_handoff import current_loss_result
from core.loss_engineering_audit import _functions, reference_loss, compare_loss, sensitivity_review, audit_is_current


def test_material_independent_hand_calculation():
    phi,sh,p=_functions(60.,75.,6.44,7.,1.,1.)
    # AASHTO 2020, hand calculation in ksi (60/6.894757293...).
    assert p["ks"]==1.
    assert p["tau_days"]==pytest.approx(27.2553868,rel=1e-7)
    assert phi(27000,30)==pytest.approx(.62861214,rel=1e-7)
    assert sh(27000)*1e6==pytest.approx(234.7596496,rel=1e-7)
    assert (sh(27000)-sh(30))*1e6==pytest.approx(127.21050435,rel=1e-7)
    assert sh(7)==0. and phi(30,30)==0.
    _,early,_=_functions(60.,75.,6.44,3.,1.,1.)
    # same elapsed drying period; 20% early-drying adjustment
    assert early(103)==pytest.approx(1.2*sh(107))


def test_straight_anchor_analytic_and_elongation():
    p,m,s,c=fixture();p["prestress"]["anchor_set_mm"]=6.
    r=reference_loss(p,m,s,c)
    assert r["components"]["friction"]==pytest.approx(0,abs=1e-9)
    assert r["components"]["anchorage"]==pytest.approx(197000*.006/10,abs=1e-8)
    t=r["rows"][0]
    assert t["Friction elongation (mm)"]==pytest.approx((4297*1000/3080)/197000*10*1000)
    assert t["Inferred bends"]==0 and abs(t["Seating residual (mm)"])<1e-10


def test_single_real_bend_friction_with_added_angle_and_reversal():
    p,m,s,c=fixture()
    t=m["tendons"][0]
    t["vertical_profile"]=[
        {"x_m":0.,"dp_top_m":1.2,"seg_type":"Start of Tendon"},
        {"x_m":5.,"dp_top_m":1.2,"seg_type":"Linear"},
        {"x_m":10.,"dp_top_m":2.2,"seg_type":"Linear"}]
    p["prestress"]["mu_external"]=.25
    c["deviator_allowance_rad"]=.04
    L1=5.;L2=math.sqrt(25+1)
    angle=math.atan(.2);fj=4297*1000/3080
    expected=fj*(1-math.exp(-.25*(angle+.04)))
    a=reference_loss(p,m,s,c)
    assert a["rows"][0]["Inferred bends"]==1
    assert a["rows"][0]["Physical bend angle (rad)"]==pytest.approx(angle)
    assert a["components"]["friction"]==pytest.approx(expected*L2/(L1+L2))
    m["tendons"][0]["jack_from"]="End"
    b=reference_loss(p,m,s,c)
    assert b["components"]["friction"]==pytest.approx(expected*L1/(L1+L2))


def test_reference_agrees_on_grouped_elastic_and_all_six_components():
    p,m,s,c=paired_fixture()
    p["prestress"]["anchor_set_mm"]=6.
    r=solve(p,m,s,c,cells=160,steps=200)
    a=compare_loss(p,m,s,c,r)
    assert a["passed"] and a["delta_loss_pp"]<.05
    assert a["reference"]["jacking_es_mpa"]==pytest.approx(r["jacking_es_avg_mpa"],abs=.005)
    rows=a["reference"]["rows"]
    assert rows[0]["Jacking ES (MPa)"]==pytest.approx(rows[1]["Jacking ES (MPa)"])
    assert rows[2]["Jacking ES (MPa)"]==pytest.approx(0.)


def test_wobble_seat_and_nonuniform_geometry_independence():
    p,m,s,c=fixture()
    p["prestress"].update(mu_external=.15,wobble_external_per_m=.001,anchor_set_mm=4.)
    m["tendons"][0]["horizontal_profile"].insert(1,{"x_m":4.,"horiz_off_m":.5,"seg_type":"Linear"})
    c["self_weight_kn_m"]=30.;c["sdl_kn_m"]=15.
    r=solve(p,m,s,c,cells=160,steps=200)
    a=compare_loss(p,m,s,c,r)
    assert a["passed"]
    assert a["reference"]["max_anchor_residual_mm"]<1e-8


def test_numeric_discrepancy_detected_even_if_total_unchanged():
    p,m,s,c=fixture();r=solve(p,m,s,c,cells=160,steps=200)
    r["components"]["creep"]+=5;r["components"]["relaxation"]-=5
    a=compare_loss(p,m,s,c,r)
    assert not a["passed"] and a["delta_loss_pp"]<.01


def test_missing_or_tampered_audit_cannot_handoff():
    p,r=project()
    assert audit_is_current(r)
    missing=deepcopy(p);missing["prestress"]["segmental_time_step_result"].pop("engineering_audit")
    assert current_loss_result(missing) is None
    altered=deepcopy(p);altered["prestress"]["segmental_time_step_result"]["tendons"][0]["creep (MPa)"]+=5
    assert current_loss_result(altered) is None
    altered=deepcopy(p);altered["prestress"]["segmental_time_step_result"]["engineering_audit"]["input_fingerprint"]="wrong"
    assert current_loss_result(altered) is None


def test_sensitivity_not_adoption_and_same_initial_factor_denominator():
    p,m,s,c=fixture()
    p["prestress"]["mu_external"]=.15
    old=deepcopy((p,m,s,c));base=reference_loss(p,m,s,c)
    rows=sensitivity_review(p,m,s,c,base)
    assert (p,m,s,c)==old
    assert rows[0]["Net loss (%)"]==base["loss_pct"]
    assert rows[0]["App-only factor"]==base["factor"]
    d={r["Scenario"]:r for r in rows}
    assert d["Drier environment (illustrative)"]["Net loss (%)"]>base["loss_pct"]
    assert d["More humid environment (illustrative)"]["Net loss (%)"]<base["loss_pct"]
    assert d["Relaxation isolated (not a design case)"]["Relaxation (MPa)"]==0.


def test_reference_permanent_load_gain_is_separate():
    p,m,s,c=fixture();p["section"]["yt_from_top_m"]=.8
    c.update(self_weight_kn_m=60.,sdl_kn_m=20.)
    r=reference_loss(p,m,s,c)
    assert r["gravity_kn"]>0
    assert r["gross_pct"]-100*r["gravity_kn"]/4297==pytest.approx(r["loss_pct"])
    assert 0<r["factor"]<1


def test_same_linear_strain_case_explains_jack_target_difference_analytically():
    p,m,s,c=fixture()
    r=reference_loss(p,m,s,c)
    # Single centroidal straight tendon, simultaneous strain loading:
    # actual stress = target/(1+Ep*Ap/(Eci*Ac)).
    h=p["materials"]["Ep_mpa"]*3080/(c["eci_mpa"]*p["section"]["Ac_m2"]*1e6)
    proxy=r["linear_strain_case"]
    assert proxy["nominal_seated_kn"]==pytest.approx(4297.)
    assert proxy["pt_only_kn"]==pytest.approx(4297/(1+h))
    assert r["jacking_es_mpa"]==0.
    assert proxy["compatibility_reduction_kn"]>0
