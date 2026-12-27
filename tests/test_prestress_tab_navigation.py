"""Behavioral regression tests for the Section 4 navigation/display hotfix."""
from copy import deepcopy
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from core.project_io import serialize_project_json_bytes
from core.prestress_handoff import current_loss_result
from core.loss_workflow import component_rows
from core.report_schema import get_workspace
from test_design_autofill import linked_project

ROOT=Path(__file__).resolve().parents[1]
WORKSPACE="4 Prestress Losses"
TABS=get_workspace(WORKSPACE)["subpages"]
HEADINGS=(
    "Shared loss calculation — setup and overview",
    "Friction loss — tendon path and coefficients",
    "Anchor-set loss — seating and lock-off",
    "Elastic shortening — ordered stressing and release",
    "Time-dependent loss — creep, shrinkage and relaxation",
    "Final effective prestress — CSiBridge handoff",
    "Prestress loss QA — source and calculation audit",
)

@pytest.fixture(scope="module")
def linked():
    return linked_project()

def launch(project,sub):
    at=AppTest.from_file(str(ROOT/"app.py"),default_timeout=120)
    at.session_state["_pending_project_json_load"]={"raw":serialize_project_json_bytes(project),
        "filename":"SYNTHETIC ONLY.json","workspace":WORKSPACE,"subpage":sub}
    at.run()
    assert not at.exception,at.exception
    return at

def assert_view(at,sub):
    assert not at.exception,at.exception
    assert at.session_state["current_subpage"]==sub
    assert at.radio(key="psloss_inline_subpage").value==sub
    assert at.radio(key="current_subpage").value==sub
    headings=[x.value for x in at.markdown]
    assert [h for h in HEADINGS if any(h in m for m in headings)]==[HEADINGS[TABS.index(sub)]]

def stop(*args,**kwargs):
    raise AssertionError("Tab navigation must not calculate losses")

def test_missing_schedule_distinct_tabs_and_shared_blocker(linked,monkeypatch):
    p=deepcopy(linked)
    p["tendon_layout"].pop("actual_strand_schedule",None)
    p["prestress"].pop("segmental_time_step_result",None)
    from core import loss_workflow
    monkeypatch.setattr(loss_workflow,"calculate",stop)
    at=launch(p,TABS[0])
    assert_view(at,TABS[0])
    assert any("Calculation readiness" in m.value for m in at.markdown)
    for sub in TABS[1:]:
        at.radio(key="psloss_inline_subpage").set_value(sub).run()
        assert_view(at,sub)
        assert any("NOT CALCULATED" in x.value for x in at.info)
        assert any("schedule requires confirmation" in x.value for x in at.warning)
        assert not any("Calculation readiness" in m.value for m in at.markdown)
    at.checkbox(key="loss_setup_1_"+TABS[-1]).set_value(True).run()
    assert_view(at,TABS[-1])
    assert any("Calculation readiness" in m.value for m in at.markdown)
    at.button(key="loss_open_general").click().run()
    assert_view(at,TABS[0])

def test_current_ledger_distinct_results_navigation_and_reload(linked,monkeypatch):
    from core import loss_workflow
    monkeypatch.setattr(loss_workflow,"calculate",stop)
    p=deepcopy(linked)
    r=current_loss_result(p)
    assert r is not None
    at=launch(p,TABS[2])
    for sub in TABS[1:]:
        # alternate sidebar navigation with the in-page selector
        key="current_subpage" if TABS.index(sub)%2 else "psloss_inline_subpage"
        at.radio(key=key).set_value(sub).run()
        assert_view(at,sub)
        if sub in TABS[1:5]:
            tables=[m.value for m in at.markdown if "engineering-table" in m.value]
            for rec in component_rows(r,sub):
                assert any(rec["Component"] in v for v in tables)
            assert not any("NET FINAL TOTAL LOSSES" in m.value for m in at.markdown)
        if sub==TABS[5]:
            assert any(m.label=="Final force retention · Pe / Pj" and m.value==f"{r['pe_kn']/r['pj_kn']:.5f}" for m in at.metric)
            assert any("CSI FINAL SLS TRIAL FACTOR" in m.value for m in at.markdown)
        assert at.session_state.project["prestress"]["segmental_time_step_result"]==r
    # Reload explicitly to a different valid subpage: old inline selection must not win.
    at.session_state["_pending_project_json_load"]={"raw":serialize_project_json_bytes(p),
        "filename":"SYNTHETIC RELOAD.json","workspace":WORKSPACE,"subpage":TABS[1]}
    at.run()
    assert_view(at,TABS[1])
    # Directly navigate away and return through dashboard button.
    at.radio(key="current_workspace").set_value("Project Dashboard").run()
    at.button(key="workflow_open_0").click().run()
    assert_view(at,TABS[0])

def test_stale_result_withheld_in_component_tab(linked,monkeypatch):
    p=deepcopy(linked)
    p["prestress"]["anchor_set_mm"]+=1.
    from core import loss_workflow
    monkeypatch.setattr(loss_workflow,"calculate",stop)
    at=launch(p,TABS[2])
    assert_view(at,TABS[2])
    assert any("STALE / UNVERIFIED" in m.value for m in at.info)
    assert not any("Current component results" in m.value for m in at.markdown)
    assert not any("NET FINAL TOTAL LOSSES" in m.value for m in at.markdown)
