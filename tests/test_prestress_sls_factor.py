"""Synthetic unit checks for a linear case multiplier, not an actual CSI analysis."""
from copy import deepcopy
import math
import pytest
from test_prestress_handoff import project
from core.prestress_handoff import (
    linear_sls_factor, estimated_linear_sls_factor, save_linear_sls_factor,
    saved_linear_sls_factor, prepare_handoff, handoff_status,
)


def test_linear_case_multiplier_excludes_signed_permanent_contribution():
    r=linear_sls_factor(840,900,20)
    assert r["factor"]==pytest.approx(820/900)
    assert r["predicted_pe_kn"]==pytest.approx(840)
    assert r["factor"]!=pytest.approx(840/920)
    assert linear_sls_factor(840,900,-20)["factor"]==pytest.approx(860/900)


def test_zero_contribution_and_no_additional_loss():
    assert linear_sls_factor(840,900,0)["factor"]==pytest.approx(840/900)
    assert linear_sls_factor(920,900,20)["factor"]==1.0


@pytest.mark.parametrize("args", [
    (840,0,0),(840,-900,0),(840,900,840),(1000,900,0),
    (840,900,float("nan")),(float("inf"),900,0),(840,None,0),(0,900,0),
    (100,90,-100)
])
def test_invalid_or_non_reduction_input_blocked(args):
    with pytest.raises(ValueError): linear_sls_factor(*args)


def test_app_proxy_separates_permanent_elastic_gain_and_time_loss():
    r={"pj_kn":1000.,"pe_kn":830.,"tendons":[
        {"Tendon":"T1","Aps (mm²)":1000.,"Pj (kN)":1000.,"Pe (kN)":830.,
        "friction (MPa)":50.,"anchorage (MPa)":20.,"Jacking ES (MPa)":30.,
        "elastic (MPa)":10.,"creep (MPa)":90.,"shrinkage (MPa)":0.,"relaxation (MPa)":0.}
    ]}
    e=estimated_linear_sls_factor(r)
    # PT = 900, permanent strain causes +20, TD loss 90.
    assert e["pt_case_kn"]==900
    assert e["permanent_case_kn"]==20
    assert e["factor"]==pytest.approx(.9)
    assert e["predicted_pe_kn"]==830
    assert e["rows"][0]["Target difference (%)"]==pytest.approx(0)
    r["tendons"][0]["elastic (MPa)"]=11
    with pytest.raises(ValueError,match="reconciliation"): estimated_linear_sls_factor(r)


def test_real_solver_components_and_common_factor_reconcile():
    p,r=project()
    e=estimated_linear_sls_factor(r)
    assert e["predicted_pe_kn"]==pytest.approx(r["pe_kn"])
    assert sum(t["Pe at common trial factor (kN)"] for t in e["rows"])==pytest.approx(r["pe_kn"])
    assert sum(t["Time-dependent loss (kN)"] for t in e["rows"])==pytest.approx(e["unscaled_pe_kn"]-r["pe_kn"])


def test_scope_and_explicit_case_review():
    p,r=project()
    with pytest.raises(ValueError): prepare_handoff(p,"elements_linear","run",True)
    with pytest.raises(ValueError): save_linear_sls_factor(p,"app_proxy","",True)
    with pytest.raises(ValueError): save_linear_sls_factor(p,"app_proxy","test",False)
    rec=save_linear_sls_factor(p,"app_proxy","test linear cases",True)
    assert rec==saved_linear_sls_factor(p)
    assert rec["basis"]=="app_proxy"
    handoff=prepare_handoff(p,"elements_linear","test handoff",True)
    assert handoff["sls_factor_id"]==rec["id"]
    assert handoff_status(p)["status"]=="AWAITING RE-EXPORT"
    rec2=save_linear_sls_factor(p,"csi_totals","synthetic PT/DC case extract",True,pt_case_kn=4200.,permanent_case_kn=0.)
    assert rec2["factor"]==pytest.approx(r["pe_kn"]/4200.)
    assert rec2==saved_linear_sls_factor(deepcopy(p))
    assert handoff_status(p)["status"]=="HANDOFF STALE"
    prepare_handoff(p,"elements_linear","test revised",True)
    assert handoff_status(p)["status"]=="AWAITING RE-EXPORT"
    p["criteria"]={"combination_basis":"revised"}
    assert saved_linear_sls_factor(p) is None
    assert handoff_status(p)["status"]=="HANDOFF STALE"


def test_factor_cannot_be_rewritten_silently_or_change_original_pj():
    p,r=project()
    original=deepcopy(p["tendon_layout"])
    rec=save_linear_sls_factor(p,"app_proxy","fixture only",True)
    assert p["tendon_layout"]==original
    assert p["prestress"]["segmental_time_step_result"]==r
    rec["factor"]=.12345
    assert saved_linear_sls_factor(p) is None
