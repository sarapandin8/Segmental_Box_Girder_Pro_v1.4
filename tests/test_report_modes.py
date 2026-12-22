"""Presentation-only mode behavior and invariance of governing results."""
from copy import deepcopy
from io import BytesIO
import pytest
from docx import Document
from core.design_review_report import build_review_docx
from core.report_style import REPORT_MODES, CHAPTERS
from core.report_losses import loss_data
from core.report_forces import add_case_extrema_appendix
from core.design_review_report import _table
from core.calculation_sheet import HEADERS
from core.sls_stress_review import save_review
from test_sls_stress_review import fixture
from test_report_results import forces, text
from test_prestress_handoff import project


def doc(p, mode="standard"):
    return Document(BytesIO(build_review_docx(p,mode=mode)))


def calc_rows(d):
    return [tuple(c.text for c in row.cells) for t in d.tables
            if tuple(c.text for c in t.rows[0].cells)==HEADERS for row in t.rows[1:]]


@pytest.fixture(scope="module")
def modes():
    p,c=fixture()
    for lr in c["limits"]:
        lr.update({"Compression limit (MPa)":.76,"Tension limit (MPa)":0.,
                   "Limit reference":"Synthetic only"})
    save_review(p,c)
    before=deepcopy(p)
    results={m:doc(p,m) for m in REPORT_MODES}
    assert p==before
    return results


def test_modes_keep_same_governing_calculation_sheets_and_failure(modes):
    ref=calc_rows(modes["standard"])
    assert ref
    for m,d in modes.items():
        assert calc_rows(d)==ref
        assert "BOUND EXCEEDS" in text(d)
        assert "DRAFT" in d.sections[0].footer.paragraphs[0].text
        assert d.core_properties.category==m
        assert REPORT_MODES[m][0] in d.core_properties.title
        assert [p.text for p in d.paragraphs if p.style.name=="Heading 1"]==[
            f"Chapter {i} {label}" for i,label in enumerate(CHAPTERS,1)]


def test_compact_reflows_and_standard_has_no_appendix(modes):
    for m,d in modes.items():
        assert sum(p.paragraph_format.page_break_before is True for p in d.paragraphs
                   if p.style.name=="Heading 1")== (1 if m=="compact" else 9)
        assert ("Appendix A — Imported force extrema by output case" in text(d))==(m=="detailed")
        assert len(d.inline_shapes)==len(modes["standard"].inline_shapes)


def test_case_appendix_uses_per_case_raw_extrema_and_gate():
    p=forces()
    pr={"project":{"bridge_object":"S1"},"fea_results":{"stage_imports":{"uls":p}}}
    d=Document();add_case_extrema_appendix(d,pr,_table)
    assert "U1 — 8 imported rows" in text(d)
    assert "U2 — 4 imported rows" in text(d)
    assert len(d.tables)==2
    a,b=d.tables
    assert a.rows[1].cells[1].text=="-104.00"
    assert b.rows[1].cells[1].text=="-204.00"
    assert "row " in b.rows[1].cells[-1].text
    assert all(p.paragraph_format.keep_with_next for row in b.rows[:-1] for c in row.cells for p in c.paragraphs)
    p["records"][0]["BridgeObj"]="invalid"
    d=Document();add_case_extrema_appendix(d,pr,_table)
    assert not d.tables
    assert "WITHHELD" in text(d)


def test_loss_modes_include_identical_sheets_and_detailed_history():
    p,_=project()
    r,_,_=loss_data(p)
    docs={m:doc(p,m) for m in REPORT_MODES}
    assert calc_rows(docs["compact"])==calc_rows(docs["standard"])==calc_rows(docs["detailed"])
    for m,d in docs.items():
        t=next(t for t in d.tables if t.rows[0].cells[0].text=="Concrete age (day)")
        if m=="detailed":assert len(t.rows)==1+len(r["history"])
        else:assert len(t.rows)<=4
        t=next(t for t in d.tables if t.rows[0].cells[0].text=="Tendon" and t.rows[0].cells[1].text=="Friction")
        assert len(t.rows)==(2 if m=="compact" else 2+len(r["tendons"]))
        assert any("Final fpe (MPa)" in x.text for t in d.tables for x in t.rows[0].cells)


def test_bad_mode_rejected():
    with pytest.raises(ValueError,match="Unknown report mode"):
        build_review_docx({},mode="invalid")
