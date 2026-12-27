"""Synthetic sources only; no global design acceptance or solver on dashboard."""
from copy import deepcopy
import pytest
from core import uls_flexure_review as flex, sls_stress_review as sls
from core import transfer_auto as auto, deflection_review as defl
from core.dashboard_review import register, remember, is_exceeded
from core.project_io import serialize_project_json_bytes, load_project_json_bytes
from core.design_summary import snapshot
from test_design_summary import integrated
from test_member_shear_torsion import cfg
from test_joint_envelope import case
from test_transfer_auto import straight


def stop(*args, **kwargs):
    raise AssertionError("Dashboard called an analysis solver")


def test_empty_and_current_basis_no_solver_on_dashboard(integrated, monkeypatch):
    p=integrated
    baseline=snapshot(p)
    cache={}
    for key in ("flexure","sls","deflection"):
        remember(cache,p,key,*baseline["reviews"][key])
    before=deepcopy(p)
    for module in (flex,sls,defl,auto):
        monkeypatch.setattr(module,"evaluate",stop)
    initial=register(p,{})
    assert sum(r["Status"]=="CONFIRMED BASIS — OPEN REVIEW" for r in initial["rows"])==3
    assert all(r["Value"] is None for r in initial["rows"] if r["Status"].startswith("CONFIRMED BASIS"))
    assert any(r["Check"]=="Combined web steel" for r in initial["rows"])
    assert any(r["Check"]=="Shear keys (entered resistance)" for r in initial["rows"])
    reg=register(p,cache)
    expected=baseline["checks"]
    assert {r["Check"] for r in expected} <= {r["Check"] for r in reg["rows"]}
    for row in expected:
        assert row in [{k:v for k,v in r.items() if k!="Workspace"} for r in reg["rows"]]
    assert reg["governing"]["Value"] == max(r["Value"] for r in expected if r["Unit"]=="D/C")
    assert reg["actions"][0]["Priority"]=="1 — Exceeds"
    assert any(r["Unit"]=="MPa" for r in reg["rows"])
    assert p==before
    assert "_dashboard_display_rows" not in serialize_project_json_bytes(p).decode()
    q=load_project_json_bytes(serialize_project_json_bytes(p))
    assert register(q,{})["rows"]==initial["rows"]
    p["materials"]["fc_mpa"]+=1
    stale=register(p,cache)
    assert all(r["Value"] is None for r in stale["rows"])
    assert stale["governing"] is None


def test_automatic_release_display_is_separate_and_stale(straight,monkeypatch):
    p,c,_=deepcopy(straight)
    r=auto.save(p,c); cache={}
    remember(cache,p,"auto",r,"AUTOMATIC TRANSFER SCREEN CURRENT")
    monkeypatch.setattr(auto,"evaluate",stop)
    initial=register(p,cache)
    row=next(r for r in initial["rows"] if r["Check"]=="Automatic transfer web principal tension")
    assert row["Value"]==r["governing"]["dc"]
    assert row["Workspace"]=="8.2 Transfer"
    assert next(x for x in initial["rows"] if x["Check"]=="SLS normal / principal stress")["Value"] is None
    p["materials"]["fc_mpa"]+=1
    assert not any(r["Value"] is not None for r in register(p,cache)["rows"])


def test_priority_distinguishes_strict_screen_from_actual_exceedance():
    assert is_exceeded({"Status":"BOUND EXCEEDS — REVIEW"})
    assert is_exceeded({"Status":"STRESS EXCEEDS LIMIT"})
    assert not is_exceeded({"Status":"Mcr / APPLICABILITY REVIEW"})
    assert not is_exceeded({"Status":"LIMIT NOT SET"})


def test_dashboard_app_navigation_and_epoch(integrated, monkeypatch):
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from core.dashboard_review_ui import _SESSION_KEY
    p=integrated
    summary=snapshot(p)
    cached={}
    for key in ("flexure","sls","deflection"):
        remember(cached,p,key,*summary["reviews"][key])
    # Prevent unexpected analysis execution in the new read-only pages.
    for module in (flex,sls,defl,auto):
        monkeypatch.setattr(module,"evaluate",stop)
    at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=120)
    at.session_state["project"]=p
    at.session_state[_SESSION_KEY]=(0,cached)
    at.run()
    assert not at.exception, at.exception
    assert any("Read-only dashboard" in c.value for c in at.caption)
    assert at.button(key="workflow_open_0")
    for sub in ("Governing Results","Workflow Status","Report Readiness"):
        at.radio(key="current_subpage").set_value(sub).run()
        assert not at.exception, at.exception
    at.session_state["project_widget_epoch"]=1
    at.radio(key="current_subpage").set_value("Governing Results").run()
    assert not at.exception, at.exception
    assert at.session_state[_SESSION_KEY][1]=={}
    assert any("CONFIRMED BASIS" in m.value for m in at.markdown)
    at.button(key="dashboard_action_member").click().run()
    assert not at.exception, at.exception
    assert at.session_state["current_workspace"]=="7 ULS Shear / Torsion"
    assert at.session_state["current_subpage"]=="7.1 Basis"
