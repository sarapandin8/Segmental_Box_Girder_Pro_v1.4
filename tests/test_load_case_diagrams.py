"""Source-only R10 load-case graph and ULS report QA."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import json
import pytest
from docx import Document
from PIL import Image
from core.fea_results import LOAD_CASE_STAGE,source_package_fingerprint,read_csibridge_force_workbook
from core.load_case_diagrams import (import_load_case_source,validated_load_case_data,selected_basic_cases)
from core.report_forces import force_stage_data,case_force_data,force_view_payload,add_forces
from visualization.force_diagrams import load_case_figure,uls_envelope_figure,word_png,case_batches
from core.report_style import apply_profile
from core.design_review_report import _table
from core.project_io import serialize_project_json_bytes,load_project_json_bytes
from test_report_results import forces,text
from test_fea_results import _workbook_bytes
from test_sls_stress_review import fixture

def case_rows(bridge="S1"):
    out=[]
    for cut,x,side in [(1,0.,"After"),(2,5.,"Before"),(3,5.,"After"),(4,10.,"Before")]:
        for name,k in [("DEAD",10),("SDL",5),("PS_Primary",-25),("LF",2),("HF",3),("TU",4),("WS",1)]:
            out.append([bridge,cut,x,side,name,"LinStatic","",k+cut,k*(2-cut),k,-k*x*(10-x)])
        for step,k in [("Min",-2),("Max",3)]:
            out.append([bridge,cut,x,side,"LL+IM","Combination",step,k+cut,k*(x+1),k,k*(x+1)])
    return out

def project(bridge="S1"):
    return {"project":{"bridge_object":bridge,"span_m":10.,"name":"SYNTHETIC QA"},
         "fea_results":{"stage_imports":{"uls":forces()} if bridge=="S1" else {}}}

def test_import_source_isolated_and_native_cases():
    p=project();old=deepcopy(p["fea_results"]["stage_imports"])
    fp=source_package_fingerprint(old)
    payload=import_load_case_source(p,_workbook_bytes(case_rows()),"CASES.xlsx")
    assert payload["stage"]==LOAD_CASE_STAGE and p["fea_results"]["stage_imports"]==old
    assert source_package_fingerprint(p["fea_results"]["stage_imports"])==fp
    d=validated_load_case_data(p)
    assert d["keys"]==[(0.,1,"After"),(5.,2,"Before"),(5.,3,"After"),(10.,4,"Before")]
    f=load_case_figure(d,"P",d["case_names"])
    dead=next(t for t in f.data if t.name=="DEAD")
    llhi=next(t for t in f.data if t.name=="LL+IM (Max/Min)")
    lllo=next(t for t in f.data if t.name=="LL+IM Min")
    assert list(dead.x)==[0,5,5,10] and list(dead.y)==[11,12,13,14] and dead.line.color=="#d64541"
    assert list(llhi.y)==[4,5,6,7] and list(lllo.y)==[-1,0,1,2]
    assert llhi.legendgroup==lllo.legendgroup and lllo.line.dash=="dash"
    assert not any("Net Static" in t.name for t in f.data)
    assert "Before" in dead.customdata[1] and "After" in dead.customdata[2]
    assert Image.open(word_png(f)).size==(1728,876)

@pytest.mark.parametrize("kind",["wrong_object","inverted","missing_cut","partial_pair","wrong_span"])
def test_bad_import_retains_previous_valid_source(kind):
    p=project();import_load_case_source(p,_workbook_bytes(case_rows()),"GOOD.xlsx")
    prior=deepcopy(p)
    rows=case_rows()
    if kind=="wrong_object":rows=case_rows("OTHER")
    if kind=="inverted":next(x for x in rows if x[6]=="Min")[7]=999
    if kind=="missing_cut":rows.pop()
    if kind=="partial_pair":rows=[r for r in rows if r[6]!="Min"]
    if kind=="wrong_span":
        for r in rows:
            if r[1]==4:r[2]=12.
    with pytest.raises(ValueError):import_load_case_source(p,_workbook_bytes(rows),"BAD.xlsx")
    assert prior==p

def test_single_state_without_step_and_actual_net_static():
    p=project();rows=[r[:6]+r[7:] for r in case_rows() if r[6]==""]
    rows += [[r[0],r[1],r[2],r[3],"Net Static (D+SDL+PS)",r[5],123,34,56,-789] for r in rows if r[4]=="DEAD"]
    import_load_case_source(p,_workbook_bytes(rows,include_step=False),"SINGLE.xlsx")
    d=validated_load_case_data(p);f=load_case_figure(d,"M3",d["case_names"])
    net=next(t for t in f.data if t.name.startswith("Net Static"))
    assert list(net.y)==[-789]*4
    assert len(f.data)==len(d["case_names"])
    assert all(len(b)<=9 for b in case_batches([f"CASE_{i}" for i in range(25)]))
    assert len([n for b in case_batches([f"CASE_{i}" for i in range(25)]) for n in b])==25

def test_selected_uls_actual_bounds_and_native_signs():
    src=forces();src["envelopes"][0]["P_min"]=-9999
    d=force_stage_data(src,"uls","S1")
    f=uls_envelope_figure(d,"P","U1");sc=case_force_data(d,"U1")
    assert list(next(t for t in f.data if t.name=="Envelope Min").y)==[-101,-102,-103,-104]
    assert "-104.00" in f.layout.meta["summary"] and "-66.00" in f.layout.meta["summary"]
    view=force_view_payload(src,sc)
    assert view["summary"]["output_cases"]==1
    assert view["envelopes"][0]["P_min"]==-101
    assert src["envelopes"][0]["P_min"]==-9999
    assert "U1" in f.layout.meta["subtitle"]
    assert Image.open(word_png(f)).size==(1728,876)
    g=uls_envelope_figure(d,"P","U2")
    assert not any(t.fill=="toself" for t in g.data)

def test_word_exports_selected_basic_and_all_uls_plus_selected():
    p=project();import_load_case_source(p,_workbook_bytes(case_rows()),"CASES.xlsx")
    p["fea_results"]["force_diagram_preferences"]={"load_cases":["DEAD","LL+IM"],"uls_case":"U1"}
    loaded=load_project_json_bytes(serialize_project_json_bytes(p),"test.json")
    assert selected_basic_cases(loaded,validated_load_case_data(loaded))==["DEAD","LL+IM"]
    old=deepcopy(loaded)
    doc=Document();apply_profile(doc,loaded["project"]);add_forces(doc,loaded,_table,[],"NOT VERIFIED")
    assert len(doc.inline_shapes)==12
    t=text(doc)
    assert "2 of 8" in t and "Selected ULS OutputCase — U1" in t and "all imported cases" in t
    assert len([p for p in doc.paragraphs if p.text.startswith("Figure 5-LC")])==4
    assert loaded==old

def test_streamlit_load_case_plot_selection_and_uls():
    from streamlit.testing.v1 import AppTest
    p,c=fixture()
    import_load_case_source(p,_workbook_bytes(case_rows("B2_SPAN1")),"CASES.xlsx")
    p["fea_results"]["stage_imports"]["uls"]=read_csibridge_force_workbook(_workbook_bytes(case_rows("B2_SPAN1")),filename="SYNTHETIC_uls.xlsx",stage="uls")
    app=str(Path(__file__).resolve().parents[1]/"app.py")
    at=AppTest.from_file(app,default_timeout=120)
    at.session_state["_pending_project_json_load"]={"raw":serialize_project_json_bytes(p),"filename":"synthetic.json","workspace":"5 FEA Results","subpage":"5.6 Load Case Diagrams"}
    at.run()
    assert not at.exception,at.exception
    assert len(at.get("plotly_chart"))==4
    select=next(w for w in at.multiselect if w.label=="Load cases to plot and include in Word")
    select.set_value(["DEAD","LL+IM"]).run()
    assert not at.exception,at.exception
    charts=at.get("plotly_chart")
    assert len(charts)==4
    assert len(json.loads(charts[0].proto.spec)["data"])==3
    assert at.session_state.project["fea_results"]["force_diagram_preferences"]["load_cases"]==["DEAD","LL+IM"]
    at.session_state["_pending_project_json_load"]={"raw":serialize_project_json_bytes(p),"filename":"synthetic.json","workspace":"5 FEA Results","subpage":"5.2 ULS Force Review"}
    at.run()
    assert not at.exception,at.exception
    assert len(at.get("plotly_chart"))==4
    selector=next(w for w in at.selectbox if w.label=="ULS envelope source")
    selector.set_value("LL+IM").run()
    assert not at.exception,at.exception
    assert len(at.get("plotly_chart"))==4
    assert "LL+IM" in json.loads(at.get("plotly_chart")[0].proto.spec)["layout"]["meta"]["subtitle"]
