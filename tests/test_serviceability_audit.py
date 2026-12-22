"""Tests for numerical audit and interpretation, all synthetic, not design values."""
from copy import deepcopy
import pytest
from core.serviceability_audit import stress_audit, criteria_governing, displacement_audit
from core.sls_stress_review import evaluate, save_review, current_review
from core.deflection_review import evaluate as deflect, save as save_deflection, current, validate_source, digest
from test_sls_stress_review import fixture
from test_deflection_review import model, source, store_source


def test_stress_audit_all_cuts_and_positive_limits():
    p,c=fixture()
    for l in c["limits"]:l.update({"Compression limit (MPa)":1.,"Tension limit (MPa)":0.2,"Limit reference":"QA only"})
    r=evaluate(p,c)
    assert r["numeric_audit"]["case_cut_checks"]==8
    assert r["numeric_audit"]["vertex_corner_checks"]==144
    assert r["numeric_audit"]["max_abs_error_mpa"]<1e-9
    assert r["summaries"][0]["Compression D/C"]==pytest.approx(.890625)
    assert r["summaries"][0]["Tension D/C"]==0
    assert all(x["Zero tension excess (MPa)"] is None for x in r["rows"])


def test_criteria_rank_ratios_not_absolute_stress():
    def row(case,lo,hi,c,t):
        return {"Stage":"service","Case":case,"Stress min (MPa)":lo,"Stress max (MPa)":hi,"Compression limit (MPa)":c,"Tension limit (MPa)":t,"Compression D/C":-lo/c,"Tension D/C":hi/t if t else None,"Zero tension excess (MPa)":hi if t==0 else None,"Cut":1,"Side":"After","Station (m)":0.}
    r=criteria_governing([row("LARGEST STRESS",-30,4,40,5),row("LARGEST DC",-21,2,20,1),row("ZERO TENSION",-2,.5,20,0)])
    assert [g["Case"] for g in r]==["LARGEST DC","LARGEST DC","ZERO TENSION"]
    assert [g["Value"] for g in r]==[1.05,2.,.5]
    assert all(g["Status"]=="EXCEEDS — REVIEW" for g in r)


@pytest.mark.parametrize("corrupt",["Stress min (MPa)","Top max (MPa)","source_rows","coefficients_mpa"])
def test_stress_audit_detects_fault(corrupt):
    p,c=fixture();r=evaluate(p,c);z=deepcopy(r["rows"][0])
    rows=[a for a in p["fea_results"]["stage_imports"][z["Stage"]]["records"] if a["SectCutNum"]==z["Cut"] and a["LocType"]==z["Side"]]
    if corrupt in z:z[corrupt]+=.01
    else:z["min_trace"][corrupt]["P"]+=1
    with pytest.raises(ValueError):stress_audit(rows,r["section"],c["m2_sign"],c["m3_sign"],z)


def test_stress_old_review_reconfirmation():
    p,c=fixture();save_review(p,c);p["sls_elastic_review"]["policy"]="SLS-ELASTIC-REVIEW-1"
    assert current_review(p)[0] is None


def test_stress_null_confirmation():
    p,c=fixture();c["run_reference"]=None
    with pytest.raises(ValueError,match="Confirm"):evaluate(p,c)


def test_deflection_audit_counts(model):
    p,c=model;r=deflect(p,c)
    assert r["numeric_audit"]["sample_checks"]==12
    assert r["numeric_audit"]["corner_checks"]==26
    assert r["numeric_audit"]["max_abs_error_mm"]<1e-9
    assert r["governing_dc"]==pytest.approx(1.2)


@pytest.mark.parametrize("fault",["review_lo_mm","lo_row","dc"])
def test_deflection_audit_detects_fault(model,fault):
    p,c=model;r=deflect(p,c);z=deepcopy(next(q for q in r["results"] if q["role"]=="live"))
    ss=next(q for q in p["deflection_sources"] if q["role"]=="live")
    if fault=="dc":z["dc"]+=.001
    else:z["rows"][1][fault]+=.001
    with pytest.raises(ValueError):displacement_audit(ss["records"],z,c,r["limit_mm"])


def test_zero_downward_demand(model):
    p,c=model;store_source(p,source(p,"live","LIVE IM",[(1,0),(11,12),(21,0)]))
    c["direction"]="downward";r=deflect(p,c)
    assert r["governing_dc"]==0
    assert next(q for q in r["results"] if q["role"]=="live")["demand_mm"]==0


def test_saved_source_trace_validation(model):
    p,c=model;s=deepcopy(p["deflection_sources"][0])
    s["records"][0]["lo_rows"]=[999]
    s["records"][0]["lo_row"]=999
    s["fingerprint"]=digest({k:v for k,v in s.items() if k!="fingerprint"})
    with pytest.raises(ValueError,match="row trace"):validate_source(s)


def test_old_deflection_source_still_valid_review_reconfirm(model):
    p,c=model;assert all(s["policy"]=="CSI_VERTICAL_REVIEW_1" for s in p["deflection_sources"])
    save_deflection(p,c);p["deflection_review"]["policy"]="CSI_VERTICAL_REVIEW_1"
    assert current(p)[0] is None
    for s in p["deflection_sources"]:validate_source(s)
