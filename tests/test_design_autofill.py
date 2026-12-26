"""Design proposals contain source values, not invented engineering confirmations."""
from copy import deepcopy
from io import BytesIO
from math import hypot,ceil
import pytest
from docx import Document
from openpyxl import load_workbook
from core.design_autofill import section_proposal,uls_proposal,usable_wall,wall_trace
from core.uls_flexure_review import review_sources,save_review,current_review,linked_fpe
from core.fea_results import read_csibridge_force_workbook
from core.tendon_adoption import tendon_model_fingerprint
from core.project_io import load_project_json_bytes,serialize_project_json_bytes
from core.design_review_report import build_review_docx
from test_principal_tension import adopt,OUTER,HOLE,box_fixture
from test_uls_flexure_review import uls_fixture
from test_sls_stress_review import workbook
from test_transfer_auto import example

def linked_project():
    p,_,loss=example(sloped=True,paired=True,slip=2.,wobble=.001)
    tl=p["tendon_layout"]
    for t in tl["adopted_model"]["tendons"]:
        t["fpu_mpa"]=p["materials"]["fpu_mpa"]
        t["jacking_stress_mpa"]=t["force_imported_kN"]*1000/t["area_mm2"]
    tl["adopted_model_fingerprint"]=tendon_model_fingerprint(tl["adopted_model"])
    tl["adopted_model"]["model_fingerprint"]=tl["adopted_model_fingerprint"]
    tl["model"]=deepcopy(tl["adopted_model"])
    tl["actual_strand_schedule"]["source_fingerprint"]=tl["adopted_model_fingerprint"]
    from core.segmental_loss import solve,input_fingerprint
    from core.loss_engineering_audit import compare_loss
    m,s,c=tl["adopted_model"],tl["actual_strand_schedule"],p["prestress"]["segmental_time_step_inputs"]
    r=solve(p,m,s,c,cells=160,steps=100)
    r["input_fingerprint"]=input_fingerprint(p,m,s,c);r["convergence_loss_pct_points"]=.001
    r["engineering_audit"]=compare_loss(p,m,s,c,r);r["engineering_audit"]["input_fingerprint"]=r["input_fingerprint"]
    assert r["engineering_audit"]["passed"]
    p["prestress"]["segmental_time_step_result"]=r
    for stage in ("uls","transfer","service"):
        w=load_workbook(BytesIO(workbook(stage)));sh=w.active
        for row in list(sh.iter_rows())[3:]:row[0].value="S1"
        buf=BytesIO();w.save(buf)
        p["fea_results"]["stage_imports"][stage]=read_csibridge_force_workbook(buf.getvalue(),filename=stage+".xlsx",stage=stage)
    assert linked_fpe(p) is not None
    return p

def inputs(p):
    src,L,_,model=review_sources(p)
    return uls_proposal(p,src,L,model)

def config(p,*,manual=False):
    b=inputs(p)
    a=dict(run_reference=b["run"]["reference"],pt_basis=b["pt_basis"],geometry_reference=b["geometry_reference"],
        fpe_reference=b["fpe_reference"] if not manual else "SYNTHETIC ONLY",start_m=b["start_m"],end_m=b["end_m"],
        m3_sign=1,confirmed=True,normal_weight=True,simple_span=True,wall_slenderness=usable_wall(b) or 15.,
        fpe_mode="manual" if manual else "linked_minimum",fpe_mpa=1100. if manual else None,cases=b["cases"],
        auto_basis=dict(model_hash=b["model_hash"],geometry_hash=b["section"]["geometry_hash"],run_mode=b["run"]["mode"],
        wall_mode="polygon_bound" if usable_wall(b) else "manual",wall_trace=wall_trace(b)))
    return a

def test_geometry_bound_rectangle_exact_and_rounded_up():
    p,_=box_fixture();s=section_proposal(p);w=s["wall"]
    assert w["min_ligament_mm"]==pytest.approx(300.)
    assert w["void_diameter_mm"]==pytest.approx(hypot(3400,1400))
    assert w["ratio"]==ceil(hypot(3400,1400)/300*1000)/1000
    assert w["ratio"]>=hypot(3400,1400)/300
    assert s["width_m"]==4.

def test_geometry_bound_not_nominal_or_unsupported():
    p,_=box_fixture();p["section"]["t_web_m"]=12.
    assert section_proposal(p)["wall"]["min_ligament_mm"]==300.
    adopt(p,OUTER,[(1,1),(3999,1),(3999,1999),(1,1999)])
    assert usable_wall({"section":section_proposal(p)}) is None
    adopt(p,OUTER)
    assert section_proposal(p)["wall"] is None

def test_geometry_mismatch_rejected():
    p,_=box_fixture();p["section"]["Ac_m2"]+=1
    with pytest.raises(ValueError,match="reconcile"):section_proposal(p)

def test_existing_uls_without_loss_does_not_invent_fpe_or_run():
    p,_=uls_fixture();b=inputs(p)
    assert b["fpe"] is None and b["fpe_reference"]==""
    assert b["run"]["mode"]=="workbook_only"
    assert "run ID not recorded" in b["run"]["reference"]
    assert b["cases"]==["CASE_uls"] and b["end_m"]==10.
    assert "confirmed" not in b

@pytest.fixture(scope="module")
def linked():return linked_project()

def test_linked_candidate_actual_calculation_and_json(linked):
    p=deepcopy(linked);b=inputs(p)
    assert b["fpe"]==linked_fpe(p)
    assert usable_wall(b) is not None and b["area_mm2"]==sum(t["area_mm2"] for t in p["tendon_layout"]["adopted_model"]["tendons"])
    c=config(p);r=save_review(p,c)
    assert r["fpe"]==b["fpe"] and r["total_cuts"]==4 and r["summaries"]
    q=load_project_json_bytes(serialize_project_json_bytes(p))
    assert current_review(q)[0]
    txt=" ".join(x.text for x in Document(BytesIO(build_review_docx(q))).paragraphs)
    assert "Gross polygon wall candidate" in txt and "analysis run ID not recorded" in txt
    q["bridge_model"]["bridge_type"]="Changed"
    assert current_review(q)[0] is None

def test_linked_inputs_fail_if_tampered_or_unconfirmed(linked):
    p=deepcopy(linked);c=config(p)
    c["confirmed"]=False
    with pytest.raises(ValueError,match="Confirm"):save_review(p,c)
    c["confirmed"]=True;c["wall_slenderness"]-=.001
    with pytest.raises(ValueError,match="polygon wall candidate"):save_review(p,c)
    c=config(p);c["run_reference"]="Unrecorded fabricated run"
    with pytest.raises(ValueError,match="Linked analysis"):save_review(p,c)
    c=config(p);p["prestress"]["mu_external"]+=.02
    with pytest.raises(ValueError,match="effective stress"):save_review(p,c)

def test_saved_legacy_manual_review_still_valid():
    p,c=uls_fixture();save_review(p,c)
    assert current_review(p)[0]
    q=load_project_json_bytes(serialize_project_json_bytes(p))
    assert current_review(q)[0]
