"""Smart project workflow, no new structural design formula or silent approval."""
from copy import deepcopy
import pytest
from core.workflow_inputs import linked_schedule, linked_schedule_candidate, inferred_nominal_area, saved_config, retained_interval, member_geometry_proposal
from core.segmental_loss import validate_schedule
from core.loss_workflow import calculate, component_rows
from core.prestress_handoff import current_loss_result
from core.project_io import serialize_project_json_bytes, load_project_json_bytes
from test_design_autofill import linked_project
from test_segmental_loss import paired_fixture

def test_actual_linked_nominal_sizes_and_stage_confirmation():
    p,m,s,_=paired_fixture()
    p["materials"].update(strand_area_mm2=140.,strand_diameter_mm=15.2)
    proposed,errors=linked_schedule_candidate(p,m,paired=True)
    assert not errors
    assert proposed["confirmed"] is False
    assert [r["Sequence"] for r in proposed["rows"]]==[1,1,2,2]
    assert all(r["Count"]*140.==r["CSI Aps (mm²)"] for r in proposed["rows"])
    assert validate_schedule(m,proposed,p)[1]
    proposed["confirmed"]=True
    assert not validate_schedule(m,proposed,p)[1]
    p["materials"]["strand_area_mm2"]=139.
    assert validate_schedule(m,proposed,p)[1]
    assert not validate_schedule(m,s)[1] # preserve confirmed legacy/mixed schedules
    _,_,issues=linked_schedule(p,m)
    assert issues and inferred_nominal_area(m)==140.
    # Arbitrary imported areas cannot be rounded to an assumed count.
    m["tendons"][0]["area_mm2"]+=10.
    assert inferred_nominal_area(m) is None

def test_new_nominal_area_not_fixed_140():
    p,m,_,_=paired_fixture()
    p["materials"].update(strand_area_mm2=154.,strand_diameter_mm=15.7)
    for t in m["tendons"]: t["area_mm2"]=18*154.
    rows,basis,issues=linked_schedule(p,m)
    assert not issues and all(r["Count"]==18 and r["Diameter (mm)"]==15.7 for r in rows)
    assert basis=={"area_mm2":154.,"diameter_mm":15.7}

@pytest.fixture(scope="module")
def project():return linked_project()

def test_all_loss_tabs_one_reconciled_calculation_and_json(project):
    p=deepcopy(project)
    r=calculate(p,p["prestress"]["segmental_time_step_inputs"])
    assert current_loss_result(p)==r
    all_rows=component_rows(r,"4.1 General")
    assert sum(v["% of Pj"] for v in all_rows)==pytest.approx(r["loss_pct"])
    parts=[]
    for sub in ("4.2 Friction","4.3 Anchor Set","4.4 Elastic Shortening","4.5 Time-Dependent Losses"):
        parts.extend(component_rows(r,sub))
    assert parts==all_rows
    q=load_project_json_bytes(serialize_project_json_bytes(p))
    assert current_loss_result(q)==r
    old=deepcopy(q["prestress"]["segmental_time_step_result"])
    bad=dict(q["prestress"]["segmental_time_step_inputs"],final_age_days=1.)
    with pytest.raises(ValueError):calculate(q,bad)
    assert q["prestress"]["segmental_time_step_result"]==old
    q["prestress"]["anchor_set_mm"]+=1.
    assert current_loss_result(q) is None

def test_restore_nonconfirmed_inputs_and_geometry_proposals(project):
    p=deepcopy(project);p["review"]={"config":{"start_m":1.,"end_m":9.,"confirmed":True}}
    c=saved_config(p,"review");c["confirmed"]=False
    assert p["review"]["config"]["confirmed"]
    assert retained_interval(c,10.)==(1.,9.)
    assert retained_interval(c,8.)==(0.,8.)
    g=member_geometry_proposal(p)
    assert g["bv_total_mm"]==pytest.approx(600.)
    assert g["be_min_mm"]==pytest.approx(300.)
    assert g["ao_min_m2"]==pytest.approx(4.76)


def test_suffixed_pairs_are_suggestions_only():
    from core.segmental_loss import suggest_lr_stages
    assert suggest_lr_stages([{"Tendon":x} for x in ("T1-L1","T1-R1","T2-L1","T2-R1")])=={"T1-L1":1,"T1-R1":1,"T2-L1":2,"T2-R1":2}
    assert not suggest_lr_stages([{"Tendon":x} for x in ("T1-L1","T1-R2")])
