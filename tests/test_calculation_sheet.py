"""Presentation-only tests: verify native rows against independently checked solver outputs."""
from io import BytesIO
from docx import Document
from docx.oxml.ns import qn
from core.calculation_sheet import calculation_sheet, HEADERS, RESULT_SHADE
from core.design_review_report import build_review_docx, _prestress_sheet, _factor_sheet
from core.prestress_handoff import save_linear_sls_factor
from core.uls_flexure_review import save_review as flex_save
from core.member_shear_torsion import save as member_save
from core.joint_envelope import save as joint_save
from core.sls_stress_review import save_review as stress_save
from test_uls_flexure_review import uls_fixture
from test_sls_stress_review import fixture
from test_member_shear_torsion import cfg
from test_joint_envelope import case, auto_config
from test_prestress_handoff import project

def sheets(doc):
    return [t for t in doc.tables if tuple(c.text for c in t.rows[0].cells)==HEADERS]

def entries(doc,label):
    return [[c.text for c in r.cells] for t in sheets(doc) for r in t.rows[1:] if r.cells[0].text==label]

def test_native_editable_calculation_cells():
    d=Document()
    t=calculation_sheet(d,[("A","a × b","2 × 3","6.000","mm²")])
    q=Document(BytesIO(_bytes(d)))
    a=q.tables[0]
    assert not a.autofit and a.rows[0]._tr.xpath("w:trPr/w:tblHeader")
    assert all(r._tr.xpath("w:trPr/w:cantSplit") for r in a.rows)
    assert a.cell(1,3)._tc.xpath("w:tcPr/w:shd")[0].get(qn("w:fill"))==RESULT_SHADE
    assert a.cell(1,3).paragraphs[0].runs[0].bold
    assert tuple(c.text for c in a.rows[0].cells)==HEADERS
    assert len(q.inline_shapes)==0

def _bytes(doc):
    b=BytesIO();doc.save(b);return b.getvalue()

def test_prestress_and_handoff():
    p,r=project()
    factor=save_linear_sls_factor(p,"app_proxy","SYNTHETIC only",True)
    d=Document(BytesIO(build_review_docx(p)))
    assert entries(d,"Final net loss")[0][3]==f"{r['loss_pct']:,.3f}"
    assert entries(d,"Mean final fpe")[0][3]==f"{r['fpe_mpa']:,.2f}"
    assert entries(d,"Prestress-case factor")[0][3]==f"{factor['factor']:,.5f}"
    p["prestress"]["mu_external"]+=.01
    d=Document(BytesIO(build_review_docx(p)))
    assert not entries(d,"Final net loss") and not entries(d,"Prestress-case factor")

def test_section_proxy_has_distinct_basis():
    d=Document()
    _factor_sheet(d,dict(basis="section_proxy",factor=.9,section_evidence=dict(td_N_integral=10.,pt_N_integral=100.,td_M3_integral=20.,pt_M3_integral=100.,moment_factor=.8)))
    assert entries(d,"Axial trial factor")[0][3]=="0.90000"
    assert entries(d,"Moment diagnostic")[0][3]=="0.80000"
    assert not entries(d,"Prestress-case factor")

def test_flexure_governing_display():
    p,c=uls_fixture();r=flex_save(p,c)
    d=Document(BytesIO(build_review_docx(p)))
    g=max(r["rows"],key=lambda row:float("inf") if row["D/C"] is None else row["D/C"])
    if g["D/C"] is not None:
        assert entries(d,"Utilization D/C")[0][3]==f"{g['D/C']:,.4f}"
        assert entries(d,"Concrete force C")[0][3]==f"{g['low']['C']:,.3f}"
    assert not entries(d,"Final net loss")

def test_member_joint_rows_preserve_governing(cfg):
    p,c=cfg
    r=member_save(p,c)["result"]
    # same source for separate joint and member reviews (no duplicate flexure source)
    d=Document(BytesIO(build_review_docx(p)))
    assert entries(d,"Combined each web")[0][3]==f"{r['requirements']['web_combined_mm2_mm']:,.4f}"
    assert entries(d,"Dimension D/C")[0][3]==f"{r['requirements']['dimension_dc']:,.4f}"
    assert entries(d,"Additional Al (own governing case)")[0][3]==f"{r['requirements']['al_mm2']:,.2f}"

def test_joint_contact_legacy_and_withheld(case):
    p,c=case; auto_config(c)
    r=joint_save(p,c)["result"]
    d=Document(BytesIO(build_review_docx(p)))
    assert entries(d,"Demand per web")[0][3]==f"{r['demand_kn']:,.2f}"
    assert entries(d,"Min compression")[0][3]==f"{r['contact']['min_mpa']:,.4f}"
    assert entries(d,"Max compression")[0][3]==f"{r['contact']['max_mpa']:,.4f}"
    assert entries(d,"Right D/C")[0][3]==f"{r['resistance']['right_dc']:,.4f}"
    c["uls_min_mpa"]=.3
    joint_save(p,c)
    d=Document(BytesIO(build_review_docx(p)))
    assert not entries(d,"Right D/C") and entries(d,"Demand per web")

def test_sls_governing_signed_values():
    p,c=fixture();r=stress_save(p,c)
    d=Document(BytesIO(build_review_docx(p)))
    values=[]
    for stage in ("transfer","service"):
        rr=[x for x in r["rows"] if x["Stage"]==stage]
        values.extend([min(x["Stress min (MPa)"] for x in rr),max(x["Stress max (MPa)"] for x in rr)])
    assert [row[3] for row in entries(d,"Signed stress σ")]==[f"{v:,.4f}" for v in values]
    assert len(entries(d,"Axial stress"))==4
