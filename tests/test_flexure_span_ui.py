"""Rendering tests: directional coverage, gaps, exact cut identity and UI controls."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import json
import math
import pytest
from openpyxl import Workbook
from streamlit.testing.v1 import AppTest
from core.fea_results import read_csibridge_force_workbook
from core.uls_flexure_review import evaluate,save_review
from core.project_io import serialize_project_json_bytes
from test_uls_flexure_review import uls_fixture
from visualization.flexure_figures import span_view,moment_chart,utilization_chart,cut_table,RESISTANCE
from visualization.figure_system import plotly_config_for_view_mode

def mixed_project():
    """Synthetic FEA source, actual audited restricted calculation. Not a project benchmark."""
    p,c=uls_fixture()
    w=Workbook();s=w.active;s.title="Bridge Object Forces"
    s.append(["TABLE:  Bridge Object Forces"])
    s.append(["BridgeObj","SectCutNum","Distance","LocType","OutputCase","CaseType","StepType","P","V2","V3","T","M2","M3"])
    s.append(["Text","Unitless","m","Text","Text","Text","Text","KN","KN","KN","KN-m","KN-m","KN-m"])
    for cut,(x,side) in enumerate([(0.,"After"),(1.,"Before"),(1.,"After"),(3.,"Before"),(5.,"Before"),(5.,"After"),(7.,"Before"),(9.,"Before"),(9.,"After"),(10.,"Before")],1):
        mu=400+4000*(1-((x-5)/5)**2)
        lo=-200 if x<=1 or x>=9 else mu*.45
        for step,P,M3 in (("Min",-6000,lo),("Max",-3000,mu)):
            s.append(["B2_SPAN1",cut,x,side,"CASE_uls","Combination",step,P,0,0,0,0,M3])
    b=BytesIO();w.save(b)
    p["fea_results"]["stage_imports"]["uls"]=read_csibridge_force_workbook(b.getvalue(),filename="SYNTHETIC.xlsx",stage="uls")
    return p,c

@pytest.fixture(scope="module")
def reviewed():
    p,c=mixed_project();r=save_review(p,c)
    return p,r

def trace(fig,name):
    return next(t for t in fig.data if t.name==name)

def test_both_faces_signed_full_span_and_exact_values(reviewed):
    p,r=reviewed;old=deepcopy(r)
    v=span_view(r,"CASE_uls","Both")
    assert v["applicable"]==r["included_cuts"]==10 and not v["missing"]
    assert v["keys"][1:3]==[(1.,2,"Before"),(1.,3,"After")]
    f=moment_chart(v);ratio=utilization_chart(v)
    assert tuple(f.layout.xaxis.range)==tuple(ratio.layout.xaxis.range)==(0,10)
    for face,sg in (("Top",1),("Bottom",-1)):
        t=trace(f,"Mu · "+face)
        for k,y in zip(v["keys"],t.y):
            rr=v["by"].get((face,k))
            assert y==(sg*rr["Mu (kN·m)"] if rr else None)
        assert t.connectgaps is False
        dc=trace(ratio,"D/C · "+face)
        for k,y in zip(v["keys"],dc.y):
            rr=v["by"].get((face,k))
            assert y==(rr["D/C"] if rr else None)
    assert trace(f,"Positive resistance").line.dash=="solid"
    assert f.layout.yaxis.autorange=="reversed"
    assert ratio.layout.yaxis.autorange!="reversed"
    assert trace(f,"Positive resistance").line.color==RESISTANCE
    assert list(trace(ratio,"Limit = 1.0").y)==[1.,1.]
    assert r==old

def test_bottom_inactive_distinguished_from_unresolved(reviewed):
    _,r=reviewed;v=span_view(r,"CASE_uls","Bottom")
    assert len(v["missing"])==4
    assert v["applicable"]==6
    f=moment_chart(v);d=utilization_chart(v)
    assert len(trace(f,"No demand · N/A").x)==4
    assert all(t.name!="No demand · N/A" for t in d.data)
    assert list(trace(d,"D/C").y).count(None)==4
    assert len([x for x in cut_table(v) if "N/A" in x["Status"]])==4
    # A genuinely unresolved applicable face remains a demand point, but
    # capacity and ratio must be missing; it must not enter N/A count.
    q=deepcopy(r);row=next(a for a in q["rows"] if a["Compression face"]=="Bottom")
    row["Mr bound (kN·m)"]=row["D/C"]=None
    v=span_view(q,"CASE_uls","Bottom");f=moment_chart(v);d=utilization_chart(v)
    assert len(v["missing"])==4 and len(v["unresolved"])==1
    assert trace(f,"Unresolved resistance").x[0]==row["Station (m)"]
    assert list(trace(d,"D/C").y).count(None)==5

def test_no_direction_and_excluded_review_extent():
    p,c=uls_fixture();r=evaluate(p,c)
    q=deepcopy(r);q["rows"]=[row for row in q["rows"] if row["Compression face"]=="Top"]
    v=span_view(q,"CASE_uls","Bottom")
    assert not v["rows"] and v["max_dc"] is None
    f=moment_chart(v);d=utilization_chart(v)
    assert "No demand · N/A" in [t.name for t in f.data] and not d.data
    assert len(cut_table(v))==len(v["keys"])
    assert len(v["capacity_by"])>=2
    assert "No evaluated D/C" in d.layout.annotations[0].text
    q["config"].update(start_m=1.,end_m=9.)
    z=moment_chart(span_view(q,"CASE_uls","Top"))
    assert [s.x0 for s in z.layout.shapes if s.type=="rect"]==[0.,9.]

def test_chart_and_shared_mode_config(reviewed):
    _,r=reviewed;v=span_view(r,"CASE_uls","Both");fig=moment_chart(v)
    assert fig.layout.height==560 and fig.layout.paper_bgcolor=="#ffffff"
    assert fig.layout.legend.orientation=="h"
    assert plotly_config_for_view_mode("interactive")["displayModeBar"] is True
    assert plotly_config_for_view_mode("report")["displayModeBar"] is False

def test_streamlit_span_and_capacity_views(reviewed):
    p,r=reviewed
    root=Path(__file__).resolve().parents[1]
    at=AppTest.from_file(str(root/"app.py"),default_timeout=120)
    at.session_state["_pending_project_json_load"]={"raw":serialize_project_json_bytes(p),"filename":"SYNTHETIC.json",
                "workspace":"6 ULS Flexure","subpage":"6.3 Span Results"}
    at.run()
    assert not at.exception,at.exception
    assert not any("DESIGN NOT EVALUATED" in w.value for w in at.warning)
    face=next(w for w in at.radio if w.label=="Compression face")
    assert face.value=="Both"
    assert len(at.get("plotly_chart"))==2
    assert any("Flexural demand and resistance" in m.value for m in at.markdown)
    face.set_value("Bottom").run()
    assert not at.exception,at.exception
    assert any("4 actual cut(s)" in x.value for x in at.info)
    assert len(at.get("plotly_chart"))==2
    # Plotly wire specification keeps null gaps and modebar configuration.
    charts=at.get("plotly_chart")
    spec=json.loads(charts[0].proto.spec)
    cfg=json.loads(charts[0].proto.config)
    assert cfg["displayModeBar"] and cfg["toImageButtonOptions"]["width"]==1440
    assert any(t["name"]=="No demand · N/A" for t in spec["data"])
    at.radio(key="current_subpage").set_value("6.2 Capacity").run()
    assert not at.exception,at.exception
    assert any("Section resistance — compression block" in m.value for m in at.markdown)
    at.radio(key="current_subpage").set_value("6.1 Basis").run()
    assert not at.exception,at.exception
    at.radio(key="current_subpage").set_value("QA / Report Preview").run()
    assert not at.exception,at.exception
    assert any("Independent numerical audit" in m.value for m in at.caption)
