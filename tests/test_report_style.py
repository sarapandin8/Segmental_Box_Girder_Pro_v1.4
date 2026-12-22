from io import BytesIO
from docx import Document
from core.design_review_report import build_review_docx
from core.report_style import CHAPTERS, CONTENT_WIDTH
from core.sls_stress_review import save_review
from test_sls_stress_review import fixture

def test_report_profile_and_six_sls_figures():
    p,c=fixture()
    for l in c["limits"]:
        l.update({"Compression limit (MPa)":.76,"Tension limit (MPa)":0.,"Limit reference":"Synthetic test only"})
    save_review(p,c)
    doc=Document(BytesIO(build_review_docx(p)))
    sec=doc.sections[0]
    assert [x.twips for x in [sec.page_width,sec.page_height,sec.left_margin,sec.right_margin]]==[11909,16834,1440,1008]
    assert doc.styles["Normal"].font.name=="Tahoma"
    assert doc.styles["Normal"].font.size.pt==9.5
    titles=[x.text for x in doc.paragraphs if x.style.name=="Heading 1"]
    assert titles==[f"Chapter {i} {label}" for i,label in enumerate(CHAPTERS,1)]
    assert len(doc.inline_shapes)==9  # six SLS, reconciled section and two source-stage force figures
    assert sum(p.text.startswith("Figure 5-") for p in doc.paragraphs)==2
    assert sum(p.text.startswith('Figure 8-') for p in doc.paragraphs)==6
    assert any(p.text.startswith('Figure 3.1.') for p in doc.paragraphs)
    assert all(abs(x.width.inches-CONTENT_WIDTH)<.002 for x in doc.inline_shapes)
    assert "TEST" in sec.header.paragraphs[0].text
    assert "DRAFT" in sec.footer.paragraphs[0].text
    assert any("No displacement values" in x.text for x in doc.paragraphs)
