"""One explicit first-run action, current factor and source integrity."""
from copy import deepcopy
import pytest
from core.prestress_handoff import current_loss_result,estimated_linear_sls_factor,save_linear_sls_factor
from core.workflow_inputs import linked_schedule_candidate
from core import loss_workflow
from test_prestress_tab_navigation import launch,TABS
from test_design_autofill import linked_project

@pytest.fixture(scope="module")
def project():
    return linked_project()

def calc_button(at):
    return next(b for b in at.button if b.label=="Calculate all prestress losses")

def factor_card(at):
    return next(m.value for m in at.markdown if "CSI FINAL SLS TRIAL FACTOR" in m.value)

def test_general_factor_current_recorded_and_stale(project):
    p=deepcopy(project)
    r=current_loss_result(p)
    factor=estimated_linear_sls_factor(r)["factor"]
    at=launch(p,TABS[0])
    assert f"{factor:.5f}" in factor_card(at) and "APP PROXY" in factor_card(at)
    assert any("PS_Box_Total_Prim+Sec" in x.value and f"{factor:.5f}" in x.value for x in at.markdown)
    assert not any("I confirm" in c.label or "I reviewed" in c.label for c in at.checkbox)
    assert not calc_button(at).disabled
    save_linear_sls_factor(p,"csi_totals","SYNTHETIC ONLY",True,pt_case_kn=r["pe_kn"]/.91,permanent_case_kn=0)
    at=launch(p,TABS[0])
    assert "0.91000" in factor_card(at) and "recorded trial" in factor_card(at)
    p["prestress"]["anchor_set_mm"]+=1.
    at=launch(p,TABS[0])
    assert "STALE" in factor_card(at) and "0.91000" not in factor_card(at)

def test_one_calculation_from_unconfirmed_schedule(project):
    p=deepcopy(project)
    p["materials"]["strand_area_mm2"]=140.
    p["tendon_layout"].pop("actual_strand_schedule")
    p["prestress"].pop("segmental_time_step_result")
    p["prestress"].pop("segmental_time_step_inputs")
    at=launch(p,TABS[0])
    assert "NOT CALCULATED" in factor_card(at)
    assert calc_button(at).disabled
    stage=next(x for x in at.selectbox if x.label=="Actual stressing arrangement")
    stage.select("Simultaneous L/R pairs — paired jacking and lock-off").run()
    assert not at.exception and not calc_button(at).disabled
    assert not any("I confirm" in c.label or "I reviewed" in c.label for c in at.checkbox)
    assert not any("Save / validate tendon schedule"==b.label for b in at.button)
    calc_button(at).click().run(timeout=120)
    assert not at.exception,at.exception
    saved=at.session_state.project
    assert saved["tendon_layout"]["actual_strand_schedule"]["confirmed"] is True, [x.value for x in at.error]
    r=current_loss_result(saved)
    assert r is not None
    assert f"{estimated_linear_sls_factor(r)['factor']:.5f}" in factor_card(at)
    assert saved["tendon_layout"]["adopted_model"]==p["tendon_layout"]["adopted_model"]
    assert not calc_button(at).disabled

def test_failed_or_unresolved_schedule_never_commits(project,monkeypatch):
    p=deepcopy(project);p["materials"]["strand_area_mm2"]=139.
    model=p["tendon_layout"]["adopted_model"]
    preview={**p,"materials":{**p["materials"],"strand_area_mm2":140.}}
    s,errors=linked_schedule_candidate(preview,model,paired=True)
    assert not errors
    s["confirmed"]=True
    original=deepcopy(p)
    with pytest.raises(ValueError):
        loss_workflow.calculate_with_schedule(p,p["prestress"]["segmental_time_step_inputs"],s)
    assert p==original
    def fail(*args,**kw):raise ValueError("Simulated numerical rejection")
    monkeypatch.setattr(loss_workflow,"calculate",fail)
    with pytest.raises(ValueError,match="Simulated"):
        loss_workflow.calculate_with_schedule(p,p["prestress"]["segmental_time_step_inputs"],s,nominal_area_mm2=140.)
    assert p==original

def test_explicit_correction_not_applied_until_calculation(project):
    p=deepcopy(project);p["materials"]["strand_area_mm2"]=139.
    p["tendon_layout"].pop("actual_strand_schedule");p["prestress"].pop("segmental_time_step_result")
    at=launch(p,TABS[0])
    stage=next(x for x in at.selectbox if x.label=="Actual stressing arrangement")
    stage.select("Simultaneous L/R pairs — paired jacking and lock-off").run()
    assert calc_button(at).disabled
    select=next(x for x in at.radio if x.label=="Actual nominal strand area (supplier basis)")
    select.set_value(140.).run()
    assert not at.exception and not calc_button(at).disabled
    assert at.session_state.project["materials"]["strand_area_mm2"]==139.
    assert "actual_strand_schedule" not in at.session_state.project["tendon_layout"]
    calc_button(at).click().run(timeout=120)
    assert not at.exception,at.exception
    assert at.session_state.project["materials"]["strand_area_mm2"]==140.,[x.value for x in at.error]
    assert current_loss_result(at.session_state.project)
