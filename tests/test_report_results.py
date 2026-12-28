"""Chapter 4–5 presentation and source integrity checks; synthetic only."""
from copy import deepcopy
from io import BytesIO
import pytest
from docx import Document
from core.design_review_report import build_review_docx
from core.report_losses import loss_data
from core.report_forces import force_stage_data,add_forces
from core.fea_results import read_csibridge_force_workbook
from core.prestress_handoff import save_linear_sls_factor
from test_fea_results import _workbook_bytes
from test_prestress_handoff import project
from test_calculation_sheet import entries
from core.design_review_report import _table
from core.report_style import apply_profile

@pytest.fixture(scope="module")
def loss_project():return project()[0]

def doc(p):return Document(BytesIO(build_review_docx(p)))

def text(d):return "\n".join(x.text for x in d.paragraphs)+"\n"+"\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)

def test_trace_includes_stage_history_component_and_force_basis(loss_project):
    p=deepcopy(loss_project);r,c,A=loss_data(p)
    factor=save_linear_sls_factor(p,"app_proxy","SYNTHETIC ONLY",True)
    d=doc(p);t=text(d)
    assert all(f"4.{i} " in t for i in range(1,8))
    assert "Figure 4-1." in t and "Number of tendons" in t
    assert entries(d,"Total mean stress loss")[0][3]==f"{r['fpj_mpa']-r['fpe_mpa']:,.3f}"
    assert entries(d,"Time-dependent subtotal")[0][3]==f"{sum(r['components'][k] for k in ('creep','shrinkage','relaxation')):,.3f}"
    assert entries(d,"Release loss / Pj")[0][3]==f"{r['release_loss_pct']:,.3f}"
    assert entries(d,"Predicted final Pe")[0][3]==f"{r['pe_kn']:,.2f}"
    assert "App-only proxy — NOT CSI verified" in t

@pytest.mark.parametrize("change",["force","history","stage","area","release","minimum","missing_event"])
def test_noncurrent_detail_withheld_even_if_existing_audit_passes(loss_project,change):
    p=deepcopy(loss_project);r=p["prestress"]["segmental_time_step_result"]
    if change=="force":r["tendons"][0]["Pe (kN)"]+=20
    if change=="history":r["history"][-1]["fpe_avg_mpa"]+=10
    if change=="stage":r["jacking_stages"][0]["Previously locked"]=9
    if change=="area":r["tendons"][0]["Aps (mm²)"]+=10
    if change=="release":r["tendons"][0]["Pe release (kN)"]+=10
    if change=="minimum":r["tendons"][0]["fpe min (MPa)"]=-5
    if change=="missing_event":
        age=p["prestress"]["segmental_time_step_inputs"]["sdl_age_days"]
        r["history"]=[x for x in r["history"] if x["age_days"]!=age];r["steps"]=len(r["history"])-1
    with pytest.raises(ValueError):loss_data(p)

def test_stale_and_bad_detail_never_render_values(loss_project):
    p=deepcopy(loss_project);p["prestress"]["segmental_time_step_result"]["tendons"][0]["Pe (kN)"]+=20
    d=doc(p)
    assert not entries(d,"Final net loss") and not entries(d,"Prestress-case factor")
    assert not any(x.text.startswith("Figure 4-1.") for x in d.paragraphs)

def forces():
    rows=[]
    for i,x,side in [(1,0,"After"),(2,5,"Before"),(3,5,"After"),(4,10,"Before")]:
        for case,step,p,v,t,m in [
            ("U1","Min",-100-i,-20-i,-10-i,10+i),
            ("U1","Max",-70+i,30+i,15+i,100+i),
            ("U2","",-200-i,10,3,70)]:
            rows.append(["S1",i,x,side,case,"Combination",step,p,v,t,m])
    return read_csibridge_force_workbook(_workbook_bytes(rows),filename="SYNTHETIC.xlsx",stage="uls")

def test_signed_extrema_use_raw_rows_and_retain_before_after():
    p=forces();d=force_stage_data(p,"uls","S1")
    assert d["keys"]==[(0.,1,"After"),(5.,2,"Before"),(5.,3,"After"),(10.,4,"Before")]
    assert d["components"]["P"]["lo"]==[-201,-202,-203,-204]
    assert d["components"]["P"]["minimum"]["OutputCase"]=="U2"
    assert d["components"]["M3"]["maximum"]["OutputCase"]=="U1"
    # Cached envelope value is deliberately ignored.
    p["envelopes"][0]["P_min"]=-999999
    assert force_stage_data(p,"uls","S1")["components"]["P"]["lo"][0]==-201

@pytest.mark.parametrize("change",["wrong_object","reversed","missing","wrong_extent","invalid_role","duplicate_row","bad_semantics"])
def test_bad_force_stage_withheld(change):
    p=forces()
    if change=="wrong_object":p["records"][0]["BridgeObj"]="wrong"
    if change=="reversed":next(r for r in p["records"] if r["StepType"]=="Max")["P"]=-9999
    if change=="missing":p["records"].pop()
    if change=="wrong_extent":p["summary"]["distance_max_m"]=12
    if change=="invalid_role":p["stage"]="service"
    if change=="duplicate_row":p["records"][1]["SourceRow"]=p["records"][0]["SourceRow"]
    if change=="bad_semantics":p["records"][0]["SourceState"]="SINGLE STATE"
    with pytest.raises((ValueError,TypeError,KeyError)):force_stage_data(p,"uls","S1")

def test_report_force_table_trace_and_only_ready_stage():
    p=forces();pr={"project":{"name":"SYNTHETIC","bridge_object":"S1"},"fea_results":{"stage_imports":{"uls":p}}}
    d=Document();apply_profile(d,pr["project"]);add_forces(d,pr,_table,[],"NO CURRENT LOSS")
    assert len(d.inline_shapes)==4  # four standalone ULS component figures
    t=text(d);assert "U2 / Single / row" in t and "-204.00" in t and "5.0000" not in t # extrema at end
    assert "not one simultaneous load vector" in t
    assert "No source-integrity-ready" in t
