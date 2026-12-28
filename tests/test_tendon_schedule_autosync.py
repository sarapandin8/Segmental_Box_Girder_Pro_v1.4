"""Regression for the BG45 saved schedule problem and conservative repair gates."""
from copy import deepcopy
import pytest
from core.tendon_adoption import tendon_model_fingerprint
from core.workflow_inputs import synchronize_adopted_schedule, linked_schedule_candidate, save_adopted_schedule
from core.segmental_loss import validate_schedule
from core.prestress_handoff import current_loss_result, save_linear_sls_factor
from core.project_io import load_project_json_bytes, serialize_project_json_bytes
from test_design_autofill import linked_project
from test_prestress_tab_navigation import launch, TABS
from test_loss_simple_workflow import assert_no_tendon_editor, calc_button, factor_card


def lock(p, model):
    fp = tendon_model_fingerprint(model)
    model["model_fingerprint"] = fp
    p["tendon_layout"].update(model=deepcopy(model), adopted_model=model,
                              adopted_model_fingerprint=fp,
                              active_bridge_object=p["project"]["bridge_object"])
    return fp


@pytest.fixture(scope="module")
def base():
    return linked_project()


@pytest.fixture
def screenshot_project(base):
    """Synthetic configuration matching screenshot quantities, not actual BG45 FEA."""
    p = deepcopy(base)
    p["materials"].update(strand_area_mm2=139.,strand_diameter_mm=15.2)
    tl=p["tendon_layout"]
    model=deepcopy(tl["adopted_model"])
    templates=deepcopy(model["tendons"][:2])
    model["tendons"]=[]
    for family in range(1,9):
        for side,t in zip(("L","R"),templates):
            model["tendons"].append({**deepcopy(t),"tendon":f"T{family}-{side}",
                                     "strand_count":22,"strand_label":"22-T15.2",
                                     "area_mm2":3080., "force_imported_kN":4297.})
    model["total_area_mm2"]=49280.
    model["total_force_kN"]=68752.
    fp=lock(p,model)
    # Actual schedule already confirmed on the current adopted source, but its
    # old derived count/cache still says 24. Saved supplier area is 140 mm²,
    # while general 1.2 default is 139 mm² (the screenshot used inferred labels).
    tl["actual_strand_schedule"]={"confirmed":True,"source_fingerprint":fp,"rows":[
        {"Tendon":t["tendon"],"Count":24,"Diameter (mm)":15.2,"Strand area (mm²)":140.,
         "Sequence":8-i//2,"CSI Aps (mm²)":3360.,"CSI Pj (kN)":4687.2}
        for i,t in enumerate(model["tendons"])]}
    return p


def test_reopen_screenshot_24_to_22_autosync(screenshot_project):
    p=screenshot_project
    tl=p["tendon_layout"]
    old=deepcopy(p)
    assert "entered Aps 3360 differs from CSI 3080" in validate_schedule(tl["adopted_model"],tl["actual_strand_schedule"],p)[1][0]
    assert current_loss_result(p) is None
    assert synchronize_adopted_schedule(p)["stage_count"]==8
    now=tl["actual_strand_schedule"]
    assert now["confirmed"] is True
    assert [r["Count"] for r in now["rows"]]==[22]*16
    assert [r["CSI Aps (mm²)"] for r in now["rows"]]==[3080.]*16
    assert sum(r["CSI Pj (kN)"] for r in now["rows"])==68752.
    assert [r["Sequence"] for r in now["rows"]]==[r["Sequence"] for r in old["tendon_layout"]["actual_strand_schedule"]["rows"]]
    assert p["materials"]==old["materials"]
    assert p["prestress"]==old["prestress"]
    assert p["fea_results"]==old["fea_results"]
    assert tl["adopted_model"]==old["tendon_layout"]["adopted_model"]
    assert tl["model"]==old["tendon_layout"]["model"]
    assert not validate_schedule(tl["adopted_model"],now,p)[1]
    assert current_loss_result(p) is None
    saved=deepcopy(p)
    assert synchronize_adopted_schedule(p) is None and p==saved
    # Loading the original outdated JSON produces the same deterministic repair;
    # the repaired schedule and trace survive saving and reopening.
    loaded=load_project_json_bytes(serialize_project_json_bytes(old))
    assert loaded["tendon_layout"]["actual_strand_schedule"]==now
    assert loaded["tendon_layout"]["actual_schedule_sync_trace"]==tl["actual_schedule_sync_trace"]
    loaded_again=load_project_json_bytes(serialize_project_json_bytes(loaded))
    assert loaded_again["tendon_layout"]["actual_strand_schedule"]==now
    assert loaded_again["materials"]==old["materials"]


def test_direct_section_4_enabled_without_reconfirm(screenshot_project):
    at=launch(screenshot_project,TABS[0])
    assert not at.exception,at.exception
    assert not calc_button(at).disabled, [w.value for w in at.warning]
    assert_no_tendon_editor(at)
    assert any("16 × 22-T15.2" in m.value for m in at.markdown)
    assert any("49,280 mm²" in m.value for m in at.markdown)
    assert any("68,752.0 kN" in m.value for m in at.markdown)
    assert any("24 → 22 strands/tendon" in x.value for x in at.success)
    assert "STALE" in factor_card(at)
    assert at.session_state.project["materials"]["strand_area_mm2"]==139.


@pytest.mark.parametrize("fault",["unconfirmed","missing_row","duplicate","bad_stage","gap","missing_size","noninteger_area","new_source","bad_working","invalid_pj","linked_conflict"])
def test_repair_never_bypasses_actual_source_gates(screenshot_project,fault):
    p=screenshot_project;tl=p["tendon_layout"];s=tl["actual_strand_schedule"];m=tl["adopted_model"]
    if fault=="unconfirmed":s["confirmed"]=False
    elif fault=="missing_row":s["rows"].pop()
    elif fault=="duplicate":s["rows"][-1]=deepcopy(s["rows"][0])
    elif fault=="bad_stage":s["rows"][0]["Sequence"]=0
    elif fault=="gap":s["rows"][0]["Sequence"]=20
    elif fault=="missing_size":s["rows"][0].pop("Strand area (mm²)")
    elif fault=="noninteger_area":
        m["tendons"][0]["area_mm2"]+=5; m["total_area_mm2"]+=5
        s["source_fingerprint"]=lock(p,m)
    elif fault=="new_source":s["source_fingerprint"]="unknown-old-source"
    elif fault=="bad_working":tl["model"]["span_m"]+=1
    elif fault=="invalid_pj":
        m["tendons"][0]["force_imported_kN"]=0
        s["source_fingerprint"]=lock(p,m)
    elif fault=="linked_conflict":s["material_basis"]={"diameter_mm":15.2,"area_mm2":140.}
    old=deepcopy(p)
    assert synchronize_adopted_schedule(p) is None
    assert p==old


def test_re_adopt_same_physical_stressing_source_only(base):
    p=deepcopy(base); tl=p["tendon_layout"]
    previous=deepcopy(tl["adopted_model"]); schedule=deepcopy(tl["actual_strand_schedule"])
    model=deepcopy(previous)
    for t,row in zip(model["tendons"],schedule["rows"]):
        t.update(area_mm2=22*row["Strand area (mm²)"],strand_count=22,strand_label="22-T15.2",
                 force_imported_kN=4297.)
    model["total_area_mm2"]=sum(t["area_mm2"] for t in model["tendons"])
    model["total_force_kN"]=sum(t["force_imported_kN"] for t in model["tendons"])
    lock(p,model)
    assert current_loss_result(p) is None
    assert synchronize_adopted_schedule(p) is None # no old source proof
    bad=deepcopy(p)
    altered=bad["tendon_layout"]["adopted_model"]
    altered["tendons"][0]["jack_from"]="End" if altered["tendons"][0].get("jack_from")!="End" else "Start"
    lock(bad,altered)
    assert synchronize_adopted_schedule(bad,previous_model=previous) is None
    assert synchronize_adopted_schedule(p,previous_model=previous)
    assert not validate_schedule(model,tl["actual_strand_schedule"],p)[1]
    assert [r["Sequence"] for r in schedule["rows"]]==[r["Sequence"] for r in tl["actual_strand_schedule"]["rows"]]
    assert tl["actual_strand_schedule"]["source_fingerprint"]==model["model_fingerprint"]


def test_linked_material_basis_and_manual_save_clears_notice(screenshot_project):
    p=screenshot_project;tl=p["tendon_layout"]
    p["materials"]["strand_area_mm2"]=140.
    s=tl["actual_strand_schedule"]
    s["material_basis"]={"diameter_mm":15.2,"area_mm2":140.}
    assert synchronize_adopted_schedule(p)
    assert tl["actual_strand_schedule"]["material_basis"]==s["material_basis"]
    save_adopted_schedule(p,tl["actual_strand_schedule"])
    assert "actual_schedule_sync_trace" not in tl
