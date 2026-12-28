"""Display-only, sign-safe response figure standard for app and Word."""
from copy import deepcopy
from io import BytesIO
from PIL import Image
from matplotlib.figure import Figure
import pytest
from core.member_shear_torsion import evaluate, save
from core.report_forces import force_stage_data, case_force_data
from visualization.force_diagrams import uls_envelope_figure, word_png
from visualization.report_span_figures import member_force_chart, png, ORANGE
from visualization.flexure_figures import span_view, moment_chart, utilization_chart
from core.uls_flexure_review import evaluate as flexure
from test_flexure_span_ui import mixed_project
from test_report_results import forces
from test_member_shear_torsion import cfg
from test_joint_envelope import case

def tr(fig,n):
    return next(t for t in fig.data if t.name==n)

def check_style(fig,reversed_axis=False):
    assert fig.layout.xaxis.mirror is True and fig.layout.yaxis.mirror is True
    assert fig.layout.yaxis.zerolinecolor=="#202020"
    assert fig.layout.yaxis.griddash=="dot"
    assert (fig.layout.yaxis.autorange=="reversed")==reversed_axis

def test_force_native_signs_and_print_direction(monkeypatch):
    src=forces();d=force_stage_data(src,"uls","S1")
    saved=[]
    original=Figure.savefig
    def spy(self,*a,**k):
        saved.append(self.axes[0].yaxis_inverted())
        return original(self,*a,**k)
    monkeypatch.setattr(Figure,"savefig",spy)
    for c in ("P","V2","T","M3"):
        f=uls_envelope_figure(d,c,"U1");b=case_force_data(d,"U1")["components"][c]
        check_style(f,c=="M3")
        assert list(tr(f,"Envelope Min").y)==b["lo"]
        assert list(tr(f,"Envelope Max").y)==b["hi"]
        assert Image.open(word_png(f)).size==(1728,876)
        assert saved[-1]==(c=="M3")

def test_member_envelopes_and_real_scope_limits(cfg):
    p,c=cfg;r=evaluate(p,c);before=deepcopy(p)
    d=force_stage_data(p["joint_uls_source"],"uls",p["project"]["bridge_object"])
    for comp in ("V2","T"):
        f=member_force_chart(p,r,c,comp)
        check_style(f)
        assert list(tr(f,"Envelope Min").y)==d["components"][comp]["lo"]
        assert list(tr(f,"Envelope Max").y)==d["components"][comp]["hi"]
        caps=[t for t in f.data if "concrete shear cap" in t.name]
        if comp=="V2":
            assert len(caps)==2
            assert list(caps[0].y)==[r["phi"]*r["vn_cap_kn"]]*2
            assert list(caps[1].y)==[-r["phi"]*r["vn_cap_kn"]]*2
            assert all(list(t.x)==[c["start_m"],c["end_m"]] and t.line.color==ORANGE for t in caps)
        else:
            assert not caps and not any("resistance" in t.name.lower() for t in f.data)
        assert Image.open(png(f)).format=="PNG"
    assert p==before
    r["source"]["sha256"]="changed"
    with pytest.raises(ValueError,match="changed"):
        member_force_chart(p,r,c,"V2")

def test_flexure_word_and_screen_reversal(monkeypatch):
    p,c=mixed_project();r=flexure(p,c)
    view=span_view(r,"CASE_uls","Both",source=p["fea_results"]["stage_imports"]["uls"])
    moment=moment_chart(view);dc=utilization_chart(view)
    check_style(moment,True);check_style(dc)
    assert list(tr(moment,"Mu envelope min").y)==view["bounds"][0]
    assert list(tr(moment,"Mu envelope max").y)==view["bounds"][1]
    saved=[]
    original=Figure.savefig
    def spy(self,*a,**k):
        saved.append(self.axes[0].yaxis_inverted())
        return original(self,*a,**k)
    monkeypatch.setattr(Figure,"savefig",spy)
    png(moment);png(dc)
    assert saved==[True,False]

def test_word_member_charts_present(cfg):
    from docx import Document
    from core.design_review_report import build_review_docx
    p,c=cfg
    save(p,c)
    # Use the same member-report builder as production, not a standalone mock.
    from core.design_review_report import _add_member_review
    doc=Document()
    _add_member_review(doc,p)
    texts=[q.text for q in doc.paragraphs]
    assert any(q.startswith("Figure 7-V2.") for q in texts)
    assert any(q.startswith("Figure 7-T.") for q in texts)
    assert not any("diagram withheld" in q for q in texts)

def test_member_source_only_preview_does_not_claim_capacity():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from core.project_io import serialize_project_json_bytes
    p,c=mixed_project()
    at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=120)
    at.session_state["_pending_project_json_load"]={"raw":serialize_project_json_bytes(p),"filename":"SYNTHETIC.json",
                   "workspace":"7 ULS Shear / Torsion","subpage":"7.3 Shear Check"}
    at.run()
    assert not at.exception,at.exception
    assert any("Source-only preview" in q.value for q in at.caption)
    assert any(q.label=="ULS force diagram case" for q in at.selectbox)
    assert len(at.get("plotly_chart"))==1
