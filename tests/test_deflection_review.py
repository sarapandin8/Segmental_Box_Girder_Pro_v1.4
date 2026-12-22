from copy import deepcopy
from io import BytesIO
import itertools
import pytest
from openpyxl import Workbook
from docx import Document
from core.deflection_review import parse_source,store_source,evaluate,save,current,read_excel
from core.design_review_report import build_review_docx
from core.project_io import serialize_project_json_bytes,load_project_json_bytes
from core.bg40_defaults import BG40_DEFAULT
from core.validation import ensure_project_schema

def workbook(rows,title="Displacements"):
    w=Workbook();s=w.active;s.title=title
    for r in rows:s.append(r)
    b=BytesIO();w.save(b);return b.getvalue()

def source(p,role,case,rows,mode="single",**changes):
    headers={"single":["Distance","Vertical displacement"],"wide":["Distance","Min","Max"],"long":["Distance","Vertical displacement","StepType"]}
    m=dict(header_row=1,first_row=2,last_row=len(rows)+1,mode=mode,station=0,value=1,low=1,high=2,step=2,station_unit="m",value_unit="mm",up_sign=1,confirmed=True)
    m.update(changes)
    return parse_source(workbook([headers[mode]]+rows),case+".xlsx","Displacements",m,role,case,p["project"]["bridge_object"],"QA RUN","QA line","SYNTHETIC ONLY")

@pytest.fixture
def model():
    p=ensure_project_schema(deepcopy(BG40_DEFAULT))
    p["project"]["name"]="SYNTHETIC QA ONLY"
    p["project"]["bridge_object"]="QA_SPAN"
    for role,case,rows,mode in [
        ("transfer","TRANSFER",[(1,2),(11,17),(21,4)],"single"),
        ("service","SERVICE",[(1,-3,4),(11,-40,-3),(21,-5,2)],"wide"),
        ("live","LIVE IM",[(1,-2,1),(11,-28,5),(21,-4,3)],"wide"),
        ("permanent","FINAL SUSTAINED",[(1,2),(11,-8),(21,4)],"single")
    ]:store_source(p,source(p,role,case,rows,mode))
    c=dict(confirmed=True,run="QA RUN",line="QA line",geometry_reference="QA drawing only",limit_reference="QA limit only",coverage_reference="QA exact samples",load_reference="QA cases not actual",start_m=1.,end_m=21.,design_span_m=20.,max_gap_m=10.,basis="chord",limit_mode="ratio",limit_value=800.,direction="absolute")
    return p,c

def test_exact_single_and_interval_calculation(model):
    p,c=model;r=evaluate(p,c)
    assert r["limit_mm"]==25.
    z={a["role"]:a for a in r["results"]}
    assert z["transfer"]["up_mm"]==14.
    assert z["permanent"]["down_mm"]==11.
    assert z["service"]["down_mm"]==43.
    assert z["live"]["down_mm"]==30.
    assert z["live"]["up_mm"]==8.
    assert r["governing_dc"]==pytest.approx(1.2)
    assert r["status"].startswith("EXCEEDS")
    for a in z.values():
        assert a["rows"][0]["review_lo_mm"]==a["rows"][-1]["review_hi_mm"]==0.

def test_envelope_bound_every_combination(model):
    p,c=model;z=next(z for z in evaluate(p,c)["results"] if z["role"]=="live")
    actual=[u-.5*(l+r) for u,l,r in itertools.product((-28,5),(-2,1),(-4,3))]
    assert min(actual)==z["rows"][1]["review_lo_mm"]
    assert max(actual)==z["rows"][1]["review_hi_mm"]

def test_unit_sign_long_and_exact_duplicate_trace(model):
    p,_=model
    s=source(p,"live","LONG",[(1000,.002,"min"),(1000,.002,"min"),(1000,.004,"max"),(11000,.010,"min"),(11000,.028,"max"),(21000,.004,"min"),(21000,.006,"max")],"long",station_unit="mm",value_unit="m",up_sign=-1)
    assert s["records"][0]["x_m"]==1.
    assert s["records"][0]["lo_mm"]==-4.
    assert s["records"][0]["hi_mm"]==-2.
    assert s["records"][0]["hi_rows"]==[2,3]

@pytest.mark.parametrize("changes",[
    {"confirmed":False},{"run":"different"},{"line":"wrong"},{"start_m":0.},{"end_m":20.},
    {"max_gap_m":9.9},{"limit_value":0.},{"limit_reference":""},{"basis":"already_relative"},
    {"direction":"invalid"},{"design_span_m":0.},{"limit_mode":None},{"start_m":21.}
])
def test_criteria_gates(model,changes):
    p,c=model;c.update(changes)
    with pytest.raises(ValueError):evaluate(p,c)

@pytest.mark.parametrize("mode,rows",[
    ("single",[(0,0),(1,1),(1,2),(2,0)]),
    ("single",[(0,0),(1,"bad"),(2,0)]),
    ("single",[(0,0),(1,float("nan")),(2,0)]),
    ("wide",[(0,1,0),(1,2,3),(2,0,1)]),
    ("long",[(0,0,"min"),(0,1,"max"),(1,0,"min"),(2,0,"min"),(2,1,"max")]),
    ("long",[(0,0,"min"),(0,1,"max"),(1,0,"Step 1"),(1,1,"max"),(2,0,"min"),(2,1,"max")]),
])
def test_data_gates(model,mode,rows):
    p,_=model
    with pytest.raises(ValueError):source(p,"live","BAD",rows,mode)

def test_source_roles_and_missing_stages(model):
    p,c=model
    with pytest.raises(ValueError,match="Identical"):store_source(p,source(p,"live","FAKE",[(1,2),(11,17),(21,4)]))
    p["deflection_sources"]=[s for s in p["deflection_sources"] if s["role"]!="live"]
    with pytest.raises(ValueError,match="required"):evaluate(p,c)

def test_source_overwrite_staleness_json_and_report(model):
    p,c=model
    save(p,c)
    r,_=current(p);assert r
    q=load_project_json_bytes(serialize_project_json_bytes(p));assert current(q)[0]
    out=build_review_docx(q);d=Document(BytesIO(out))
    alltext=" ".join(a.text for a in d.paragraphs)
    assert "9.4 Summary of Deflection Check" in alltext
    assert any([c.text for c in row.cells]==["Utilization D/C","Demand / limit","30.000 / 25.000","1.2000","—"] for t in d.tables for row in t.rows)
    assert len(d.inline_shapes)>=4
    q["materials"]["fc_mpa"]+=1;assert "STALE" in current(q)[1]
    store_source(p,source(p,"live","LIVE IM",[(1,0),(11,-12),(21,0)]))
    assert "STALE" in current(p)[1]
    assert current(p)[0] is None
    save(p,c);assert current(p)[0]["governing_dc"]==pytest.approx(.48)

def test_absolute_and_downward_criterion(model):
    p,c=model;c.update(basis="absolute",direction="downward",limit_mode="mm",limit_value=30.)
    r=evaluate(p,c);assert r["governing_dc"]==pytest.approx(28/30)
    assert r["status"].startswith("WITHIN")

def test_force_file_rejected(model):
    p,_=model
    raw=workbook([["Distance","Vertical displacement"],[0,0],[1,-10],[2,0]],title="Bridge Object Forces")
    with pytest.raises(ValueError,match="Force, stress"):
        parse_source(raw,"force.xlsx","Bridge Object Forces",dict(header_row=1,first_row=2,last_row=4,mode="single",station=0,value=1,station_unit="m",value_unit="mm",up_sign=1,confirmed=True),"live","x",p["project"]["bridge_object"],"QA RUN","QA line","QA")

def test_nonzero_absolute_not_already_relative(model):
    p,c=model;c["basis"]="already_relative"
    with pytest.raises(ValueError,match="not approximately zero"):evaluate(p,c)

def test_wrong_bridge_role(model):
    p,c=model
    s=source(p,"live","OTHER",[(1,0),(11,-5),(21,0)])
    p["project"]["bridge_object"]="OTHER"
    with pytest.raises(ValueError,match="active project"):store_source(p,s)


def test_same_case_name_across_roles_blocked(model):
    p,c=model
    with pytest.raises(ValueError,match="Same named case"):
        store_source(p,source(p,"live","TRANSFER",[(1,0),(11,-50),(21,0)]))

def test_optional_final_sustained_not_inferred(model):
    p,c=model
    p["deflection_sources"]=[s for s in p["deflection_sources"] if s["role"]!="permanent"]
    r=evaluate(p,c)
    assert r["permanent_available"] is False
    assert all(z["role"]!="permanent" for z in r["results"])

def test_source_tampering_blocks_saved_review(model):
    p,c=model
    save(p,c)
    p["deflection_sources"][0]["records"][1]["lo_mm"]+=1
    assert current(p)[0] is None

def test_approved_workflow_is_restricted_and_default_not_evaluated(model):
    from core.validation import workflow_status
    p,c=model
    assert next(z for z in workflow_status(p,[]) if z["Workflow item"]=="Deflection")["Status"]=="NOT EVALUATED"
    save(p,c)
    assert next(z for z in workflow_status(p,[]) if z["Workflow item"]=="Deflection")["Status"].startswith("EXCEEDS ENTERED")


def test_independent_stage_limits_roundtrip_and_report(model):
    p,c=model
    c["stage_limits"]=[
        dict(role="transfer",case="TRANSFER",up_mm=10.,down_mm=None,reference="Synthetic up limit"),
        dict(role="permanent",case="FINAL SUSTAINED",up_mm=None,down_mm=15.,reference="Synthetic sustained limit"),
        dict(role="service",case="SERVICE",up_mm=20.,down_mm=40.,reference="Synthetic total service limit"),
    ]
    r=save(p,c);checks={(a["role"],a["direction"]):a for a in r["stage_comparisons"]}
    assert checks["transfer","up"]["dc"]==pytest.approx(1.4)
    assert checks["transfer","down"]["dc"] is None
    assert checks["permanent","down"]["dc"]==pytest.approx(11/15)
    assert checks["service","down"]["dc"]==pytest.approx(43/40)
    assert r["governing_dc"]==pytest.approx(1.2)
    q=load_project_json_bytes(serialize_project_json_bytes(p))
    assert current(q)[0]["stage_comparisons"]==r["stage_comparisons"]
    doc=Document(BytesIO(build_review_docx(q)))
    assert any([v.text for v in row.cells]==["Stage displacement D/C","Demand / entered limit","14.000 / 10.000","1.4000","—"] for t in doc.tables for row in t.rows)
    from core.design_summary import snapshot
    checks=snapshot(q)["checks"]
    assert any(a["Check"]=="Transfer vertical displacement — upward" and a["Status"]=="EXCEEDS — REVIEW" for a in checks)
    assert any(a["Check"]=="Transfer vertical displacement — downward limits" and a["Value"] is None for a in checks)

@pytest.mark.parametrize("entry",[
    dict(role="service",case="SERVICE",up_mm=0.,reference="QA"),
    dict(role="transfer",case="TRANSFER",up_mm=10.,reference=""),
    dict(role="permanent",case="NOT IMPORTED",down_mm=10.,reference="QA"),
    dict(role="live",case="LIVE IM",down_mm=10.,reference="QA"),
    dict(role="transfer",case="TRANSFER",reference="QA"),
])
def test_stage_criterion_errors(model,entry):
    p,c=model;c["stage_limits"]=[entry]
    with pytest.raises(ValueError):evaluate(p,c)
