"""Handoff tests use synthetic workbooks, not fabricated real CSiBridge analysis."""
from copy import deepcopy
import pytest
from test_segmental_loss import fixture
from test_fea_results import _workbook_bytes
from core.fea_results import read_csibridge_force_workbook
from core.segmental_loss import solve, input_fingerprint
from core.loss_engineering_audit import compare_loss
from core.prestress_handoff import current_loss_result, handoff_status, prepare_handoff, record_reanalysis, review_target_rows


def source(stage, p=-100.):
    rows = [["S1", i, x, loc, stage, "Combination", "", p, 5, 1, -10]
            for i, x, loc in [(1, 0., "After"), (2, 10., "Before")]]
    return read_csibridge_force_workbook(_workbook_bytes(rows, include_step=True),
                                        filename=stage+".xlsx", stage=stage)


def project():
    p, m, s, c = fixture()
    p["fea_results"]["stage_imports"] = {stage: source(stage) for stage in ("uls","transfer","service")}
    m["total_area_mm2"] = 3080.
    p["tendon_layout"] = {"model":deepcopy(m), "adopted_model":m, "actual_strand_schedule":s}
    r = solve(p,m,s,c,cells=40,steps=50)
    r["input_fingerprint"] = input_fingerprint(p,m,s,c)
    r["convergence_loss_pct_points"] = .001
    r["engineering_audit"]=compare_loss(p,m,s,c,r)
    r["engineering_audit"]["input_fingerprint"]=r["input_fingerprint"]
    assert r["engineering_audit"]["passed"]
    p["prestress"].update(segmental_time_step_inputs=c,segmental_time_step_result=r)
    return p, r


def test_release_reference_reconciles_and_precedes_same_age_sdl():
    p,m,s,c = fixture()
    c["sdl_age_days"]=c["jack_age_days"]
    r1=solve(p,m,s,c,cells=40,steps=50)
    c["sdl_kn_m"]=12.
    r2=solve(p,m,s,c,cells=40,steps=50)
    assert r1["release_pe_kn"] == pytest.approx(r2["release_pe_kn"])
    assert r2["release_pe_kn"] == pytest.approx(sum(t["Pe release (kN)"] for t in r2["tendons"]))
    assert r2["release_loss_pct"] == pytest.approx(100*(1-r2["release_pe_kn"]/r2["pj_kn"]))


def test_explicit_handoff_refresh_and_attestation():
    p, r = project()
    assert current_loss_result(p) == r
    assert handoff_status(p)["status"]=="HANDOFF REQUIRED"
    for route, note, confirm in [("", "ref", True), ("loads", "", True), ("loads", "ref", False)]:
        with pytest.raises(ValueError): prepare_handoff(p,route,note,confirm)
    rec = prepare_handoff(p,"loads","test model reference",True)
    baseline=deepcopy(p["fea_results"]["stage_imports"])
    assert handoff_status(p)["status"]=="AWAITING RE-EXPORT"
    p["fea_results"]["stage_imports"]["uls"]["filename"]="renamed_only.xlsx"
    assert handoff_status(p)["status"]=="AWAITING RE-EXPORT"
    with pytest.raises(ValueError): record_reanalysis(p,"run",True)
    for stage in ("uls","transfer","service"):
        p["fea_results"]["stage_imports"][stage]=source(stage,-101.)
    assert current_loss_result(p)==r
    assert handoff_status(p)["status"]=="REANALYSIS REVIEW"
    with pytest.raises(ValueError): record_reanalysis(p,"",True)
    with pytest.raises(ValueError): record_reanalysis(p,"run",False)
    record_reanalysis(p,"synthetic run fixture",True)
    assert handoff_status(p)["status"]=="REANALYSIS RECORDED"
    assert handoff_status(deepcopy(p))["status"]=="REANALYSIS RECORDED"
    p["fea_results"]["stage_imports"]["service"]=source("service",-102.)
    assert handoff_status(p)["status"]=="REANALYSIS REVIEW"
    p["fea_results"]["stage_imports"]["transfer"]=baseline["transfer"]
    assert handoff_status(p)["status"]=="AWAITING RE-EXPORT"
    assert p["prestress"]["csibridge_handoff"]["id"]==rec["id"]


def test_new_files_still_require_integrity_and_correct_extent():
    p,r=project();prepare_handoff(p,"elements","test ref",True)
    for stage in ("uls","transfer","service"):
        p["fea_results"]["stage_imports"][stage]=source(stage,-102.)
    p["fea_results"]["stage_imports"]["uls"]["units"]["P"]="N"
    assert handoff_status(p)["status"]=="REANALYSIS SOURCE REVIEW"
    p["fea_results"]["stage_imports"]["uls"]["summary"]["distance_max_m"]=11.
    assert current_loss_result(p) is None
    assert handoff_status(p)["status"]=="NO CURRENT LOSS"


def test_metadata_changes_stale_handoff_and_physical_changes_stale_losses():
    p,r=project();prepare_handoff(p,"equivalent","test model",True)
    p["criteria"]={"combination_basis":"changed"}
    assert current_loss_result(p)==r
    assert handoff_status(p)["status"]=="HANDOFF STALE"
    prepare_handoff(p,"loads","revised test model",True)
    p["prestress"]["mu_external"]=.1
    assert handoff_status(p)["status"]=="NO CURRENT LOSS"
    assert "csibridge_handoff" in p["prestress"]
    assert "stage_imports" in p["fea_results"]


def test_loss_revision_and_unaudited_convergence_block():
    p,r=project()
    r["convergence_loss_pct_points"]=.251
    assert current_loss_result(p) is None
    r["convergence_loss_pct_points"]=.01; r["revision"]="segmental-incremental-1-linked-2-grouped"
    assert current_loss_result(p) is None


def test_review_rows_include_per_tendon_release_and_final_references():
    p,r=project()
    row=review_target_rows(p,r)[0]
    assert row["Pj (kN)"]==4297 and row["Pe (kN)"]==r["pe_kn"]
    assert row["Pe release (kN)"]==r["release_pe_kn"]
    assert row["Release loss (%)"]==pytest.approx(r["release_loss_pct"])
    assert "not direct CSI" in row["Review purpose"]
