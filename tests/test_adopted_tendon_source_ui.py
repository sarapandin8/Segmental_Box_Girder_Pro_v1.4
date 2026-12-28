"""Configuration matching the supplied BG45 screenshot; synthetic model only."""
from copy import deepcopy
from core.tendon_adoption import tendon_model_fingerprint
from core.workflow_inputs import linked_schedule_candidate, save_adopted_schedule
from core.prestress_handoff import current_loss_result
from core.project_io import load_project_json_bytes, serialize_project_json_bytes
from test_prestress_tab_navigation import launch,TABS
from test_design_autofill import linked_project
from test_loss_simple_workflow import assert_no_tendon_editor,calc_button

def test_sixteen_22t15_2_configuration_read_only_and_roundtrip():
    p=linked_project()
    p["materials"].update(strand_area_mm2=140.,strand_diameter_mm=15.2)
    tl=p["tendon_layout"]
    model=deepcopy(tl["adopted_model"])
    templates=deepcopy(model["tendons"][:2])
    model["tendons"]=[]
    for family in range(1,9):
        for side,t in zip(("L","R"),templates):
            model["tendons"].append({**deepcopy(t),"tendon":f"T{family}-{side}",
                                     "strand_count":22,"strand_label":"22-T15.2",
                                     "area_mm2":3080.,"force_imported_kN":4296.6})
    model["total_area_mm2"]=49280.
    model["total_force_kN"]=16*4296.6
    model["model_fingerprint"]=tendon_model_fingerprint(model)
    tl.update(model=deepcopy(model),adopted_model=model,adopted_model_fingerprint=model["model_fingerprint"],
              active_bridge_object=p["project"]["bridge_object"])
    tl.pop("actual_strand_schedule")
    p["prestress"].pop("segmental_time_step_result")
    at=launch(p,TABS[0])
    assert_no_tendon_editor(at)
    assert calc_button(at).disabled
    assert any("16 × 22-T15.2" in m.value for m in at.markdown)
    assert any("49,280 mm²" in m.value for m in at.markdown)
    s,issues=linked_schedule_candidate(p,model,paired=True)
    assert not issues
    s["confirmed"]=True
    save_adopted_schedule(p,s)
    p=load_project_json_bytes(serialize_project_json_bytes(p))
    assert p["tendon_layout"]["actual_strand_schedule"]==s
    assert current_loss_result(p) is None
    at=launch(p,TABS[0])
    assert not calc_button(at).disabled
    assert_no_tendon_editor(at)
    assert any("16 × 22-T15.2" in m.value for m in at.markdown)
    for sub in TABS[1:]:
        at.radio(key="psloss_inline_subpage").set_value(sub).run()
        assert not at.exception,at.exception
        assert_no_tendon_editor(at)
        at.checkbox(key="loss_setup_1_"+sub).set_value(True).run()
        assert not at.exception,at.exception
        assert_no_tendon_editor(at)
        assert any("49,280 mm²" in m.value for m in at.markdown)
        assert at.session_state.project["tendon_layout"]["actual_strand_schedule"]==s
