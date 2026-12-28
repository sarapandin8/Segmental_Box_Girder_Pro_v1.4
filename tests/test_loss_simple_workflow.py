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
    p=linked_project()
    p["tendon_layout"]["active_bridge_object"]=p["project"]["bridge_object"]
    return p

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
    assert_no_tendon_editor(at)
    save_linear_sls_factor(p,"csi_totals","SYNTHETIC ONLY",True,pt_case_kn=r["pe_kn"]/.91,permanent_case_kn=0)
    at=launch(p,TABS[0])
    assert "0.91000" in factor_card(at) and "recorded trial" in factor_card(at)
    p["prestress"]["anchor_set_mm"]+=1.
    at=launch(p,TABS[0])
    assert "STALE" in factor_card(at) and "0.91000" not in factor_card(at)

def assert_no_tendon_editor(at):
    labels = [w.label for widgets in (at.radio, at.selectbox, at.number_input, at.checkbox, at.button) for w in widgets]
    for label in ("Strand size basis", "Actual nominal strand area (supplier basis)",
                  "Actual stressing arrangement", "Strands", "Diameter (mm)",
                  "Area/strand", "Jack stage", "Edit tendon / stressing schedule",
                  "Save adopted tendon schedule"):
        assert label not in labels


def open_2_4(at):
    at.button(key="loss_open_tendon_data").click().run()
    assert not at.exception, at.exception
    assert at.session_state.current_subpage=="2.4 Tendon Layout Reference"
    assert at.session_state.tendon_layout_reference_inline_tab=="Adopted Tendon Data"


def test_one_adopted_schedule_then_calculate(project):
    p=deepcopy(project)
    p["materials"]["strand_area_mm2"]=140.
    p["tendon_layout"].pop("actual_strand_schedule")
    p["prestress"].pop("segmental_time_step_result")
    p["prestress"].pop("segmental_time_step_inputs")
    at=launch(p,TABS[0])
    assert "NOT CALCULATED" in factor_card(at)
    assert calc_button(at).disabled
    assert_no_tendon_editor(at)
    open_2_4(at)
    stage=next(x for x in at.selectbox if x.label=="Actual stressing arrangement")
    stage.select("Simultaneous L/R pairs — paired jacking and lock-off").run()
    assert not at.exception
    assert not any("I confirm" in c.label for c in at.checkbox)
    next(b for b in at.button if b.label=="Save adopted tendon schedule").click().run()
    assert not at.exception, at.exception
    saved=at.session_state.project
    assert saved["tendon_layout"]["actual_strand_schedule"]["confirmed"] is True, [x.value for x in at.error]
    assert current_loss_result(saved) is None
    next(b for b in at.button if b.label=="Open 4.1 Prestress Losses").click().run()
    assert_no_tendon_editor(at)
    assert not calc_button(at).disabled
    schedule=deepcopy(at.session_state.project["tendon_layout"]["actual_strand_schedule"])
    calc_button(at).click().run(timeout=120)
    assert not at.exception, at.exception
    saved=at.session_state.project
    r=current_loss_result(saved)
    assert r is not None, [x.value for x in at.error]
    assert f"{estimated_linear_sls_factor(r)['factor']:.5f}" in factor_card(at)
    assert saved["tendon_layout"]["actual_strand_schedule"]==schedule
    assert saved["tendon_layout"]["adopted_model"]==p["tendon_layout"]["adopted_model"]
    assert_no_tendon_editor(at)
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

def test_nominal_reconciliation_only_in_adopted_data(project):
    p=deepcopy(project);p["materials"]["strand_area_mm2"]=139.
    p["tendon_layout"].pop("actual_strand_schedule");p["prestress"].pop("segmental_time_step_result")
    at=launch(p,TABS[0])
    assert_no_tendon_editor(at)
    assert calc_button(at).disabled
    open_2_4(at)
    stage=next(x for x in at.selectbox if x.label=="Actual stressing arrangement")
    stage.select("Simultaneous L/R pairs — paired jacking and lock-off").run()
    assert next(b for b in at.button if b.label=="Save adopted tendon schedule").disabled
    select=next(x for x in at.radio if x.label=="Actual nominal strand area (supplier basis)")
    select.set_value(140.).run()
    assert not at.exception
    assert not next(b for b in at.button if b.label=="Save adopted tendon schedule").disabled
    assert at.session_state.project["materials"]["strand_area_mm2"]==139.
    assert "actual_strand_schedule" not in at.session_state.project["tendon_layout"]
    next(b for b in at.button if b.label=="Save adopted tendon schedule").click().run()
    assert not at.exception, at.exception
    assert at.session_state.project["materials"]["strand_area_mm2"]==140., [x.value for x in at.error]
    assert current_loss_result(at.session_state.project) is None
    next(b for b in at.button if b.label=="Open 4.1 Prestress Losses").click().run()
    assert_no_tendon_editor(at)
    assert not calc_button(at).disabled


def test_schedule_edit_withholds_old_loss_and_factor(project):
    from core.workflow_inputs import save_adopted_schedule
    p=deepcopy(project)
    old=current_loss_result(p)
    save_linear_sls_factor(p,"csi_totals","SYNTHETIC ONLY",True,pt_case_kn=old["pe_kn"]/.91,permanent_case_kn=0)
    s=deepcopy(p["tendon_layout"]["actual_strand_schedule"])
    for i,row in enumerate(s["rows"],1): row["Sequence"]=i
    save_adopted_schedule(p,s)
    assert p["prestress"]["segmental_time_step_result"]==old
    assert current_loss_result(p) is None
    at=launch(p,TABS[0])
    assert "STALE" in factor_card(at) and "0.91000" not in factor_card(at)
    assert_no_tendon_editor(at)
    assert not calc_button(at).disabled


def test_invalid_schedule_save_does_not_change_sources(project):
    from core.workflow_inputs import save_adopted_schedule
    p=deepcopy(project)
    before=deepcopy(p)
    s=deepcopy(p["tendon_layout"]["actual_strand_schedule"])
    s["rows"][0]["Count"]+=1
    with pytest.raises(ValueError,match="differs from CSI"):
        save_adopted_schedule(p,s)
    assert p==before
    p["tendon_layout"]["model"]["span_m"]+=1.
    before=deepcopy(p)
    with pytest.raises(ValueError,match="matching current"):
        save_adopted_schedule(p,before["tendon_layout"]["actual_strand_schedule"])
    assert p==before
