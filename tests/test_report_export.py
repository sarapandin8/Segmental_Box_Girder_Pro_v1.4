"""End-to-end export identity, cross-format gates, and explicit generation."""
from copy import deepcopy
from io import BytesIO, StringIO
import csv
import pytest
from docx import Document
from core.report_export import (prepare_report, prepared_is_current, project_revision,
                                register_csv, markdown_summary)
from core.design_summary import snapshot
from core.project_io import serialize_project_json_bytes, load_project_json_bytes
from test_design_summary import integrated
from test_member_shear_torsion import cfg, case
from test_prestress_handoff import project

@pytest.fixture(scope="module")
def base():
    sample=case.__wrapped__()
    return load_project_json_bytes(serialize_project_json_bytes(integrated.__wrapped__(sample,cfg.__wrapped__(sample))))


def test_prepared_bundle_same_revision_and_checks(base):
    p=deepcopy(base); initial=deepcopy(p)
    r=prepare_report(p,"compact",2)
    assert p==initial
    assert prepared_is_current(r,p,"compact",2)
    d=Document(BytesIO(r.word))
    assert d.core_properties.identifier==r.revision
    assert any(r.revision in para.text for para in d.paragraphs)
    assert r.revision in r.markdown
    rows=list(csv.DictReader(StringIO(r.csv.decode("utf-8-sig"))))
    assert all(x["Project snapshot SHA-256"]==r.revision for x in rows)
    s=snapshot(p)
    assert len(rows)==sum(len(s[k]) for k in ("sources","checks","connections"))
    assert any(x["Check"]=="Live-load deflection" and float(x["Value"])==pytest.approx(1.2) and x["Unit"]=="D/C" for x in rows)
    assert "1.2 D/C" in r.markdown
    assert "DRAFT" in d.sections[0].footer.paragraphs[0].text
    note=next(p for p in d.paragraphs if p.text.startswith("Final sustained (net camber) case not imported"))
    assert note.paragraph_format.keep_with_next is True


def test_material_change_mode_or_project_reload_invalidates(base):
    q=deepcopy(base)
    r=prepare_report(q,"compact",2)
    assert not prepared_is_current(r,q,"standard",2)
    assert not prepared_is_current(r,q,"compact",3)
    q["materials"]["fc_mpa"]+=1
    assert not prepared_is_current(r,q,"compact",2)
    assert q["materials"]["fc_mpa"]!=base["materials"]["fc_mpa"]
    assert all(x["Value"] is None for x in snapshot(q)["checks"])
    stale=prepare_report(q,"compact",2)
    assert stale.revision!=r.revision and "1.2 D/C" not in stale.markdown


def test_register_never_turns_blank_into_zero_and_preserves_precision():
    s={"sources":[],"checks":[
        dict(Chapter="6",Check="=cmd",Status="NOT EVALUATED",Value=None,Unit="",Governing="—",Coverage="@ref"),
        dict(Chapter="8",Check="Zero tension",Status="WITHIN ENTERED CRITERION",Value=0.,Unit="MPa",Governing="—",Coverage="ok"),
        dict(Chapter="7",Check="DC",Status="EXCEEDS — REVIEW",Value=1.0000001,Unit="D/C",Governing="—",Coverage="ok")],
        "connections":[]}
    rows=list(csv.DictReader(StringIO(register_csv(s).decode("utf-8-sig"))))
    assert rows[0]["Check"]=="'=cmd" and rows[0]["Coverage"]=="'@ref"
    assert rows[0]["Value"]==""
    assert float(rows[1]["Value"])==0 and rows[1]["Unit"]=="MPa"
    assert float(rows[2]["Value"])>1


def test_markdown_uses_strict_current_loss_gate():
    p,_=project()
    p=load_project_json_bytes(serialize_project_json_bytes(p))
    # Cached or unverifiable result must not bypass the report ledger.
    p["prestress"]["segmental_time_step_result"]={"fpe_mpa":98765.123}
    s=snapshot(p)
    md=markdown_summary(p,s,project_revision(p),"standard")
    assert "98765" not in md
    assert "NOT CURRENT / UNVERIFIED" in md


def test_markdown_escapes_project_markup(base):
    p=deepcopy(base);p["project"]["name"]="A | B\n<script>"
    md=markdown_summary(p,snapshot(p),project_revision(p),"compact")
    assert "A \\| B &lt;script&gt;" in md
    assert "<script>" not in md


def test_fingerprint_detects_changed_normalized_rows(base):
    q=deepcopy(base);rev=project_revision(q)
    q["fea_results"]["stage_imports"]["service"]["records"][0]["P"]-=0.01
    assert project_revision(q)!=rev


def test_export_ui_explicit_prepare_and_invalidates_on_reload_and_mode(base):
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=120).run()
    assert not at.exception
    def pending(p):
        at.session_state["_pending_project_json_load"]={"raw":serialize_project_json_bytes(p),
            "filename":"SYNTHETIC ONLY.json","workspace":"Report / QA","subpage":"Export"}
        at.run()
        assert not at.exception
    def downloadable():
        return any(x.key=="word_review_export" for x in at.get("download_button"))
    pending(base)
    assert all(v[0] for v in snapshot(at.session_state.project)["reviews"].values())
    assert not downloadable()
    at.radio(key="word_review_mode").set_value("compact").run()
    assert not downloadable()
    at.button(key="prepare_word_review").click().run()
    assert not at.exception and downloadable()
    r=at.session_state.prepared_review_export
    assert r.mode=="compact" and r.word
    at.run()
    assert not at.exception and downloadable()
    assert at.session_state.prepared_review_export==r
    at.radio(key="word_review_mode").set_value("detailed").run()
    assert not at.exception and not downloadable()
    assert "prepared_review_export" not in at.session_state
    pending(base)
    assert "prepared_review_export" not in at.session_state and not downloadable()


def test_current_loss_handoff_and_trial_factor_in_prepared_bundle():
    from test_design_summary import canonical_loss_project
    from test_prestress_handoff import source
    from core.prestress_handoff import save_linear_sls_factor,prepare_handoff,record_reanalysis
    p=canonical_loss_project()
    f=save_linear_sls_factor(p,"app_proxy","SYNTHETIC ONLY",True)
    prepare_handoff(p,"elements","SYNTHETIC ONLY",True)
    for stage in ("uls","transfer","service"):p["fea_results"]["stage_imports"][stage]=source(stage,-101.)
    record_reanalysis(p,"SYNTHETIC RUN",True)
    r=prepare_report(p,"standard")
    d=Document(BytesIO(r.word))
    rows=list(csv.DictReader(StringIO(r.csv.decode("utf-8-sig"))))
    factor=next(x for x in rows if x["Check"]=="CSI linear PT trial factor")
    assert factor["Status"]=="TRIAL ONLY" and float(factor["Value"])==f["factor"]
    assert any(x["Check"]=="Final-age PT loss" and x["Status"]=="CURRENT ESTIMATE — REVIEW ONLY" for x in rows)
    assert any(x["Check"]=="Prestress reanalysis" and x["Status"]=="REANALYSIS RECORDED" for x in rows)
    assert "SYNTHETIC RUN" in r.markdown
    assert any("SYNTHETIC RUN" in para.text for para in d.paragraphs)
