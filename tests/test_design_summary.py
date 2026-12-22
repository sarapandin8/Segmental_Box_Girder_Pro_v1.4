"""Integrated presentation, provenance and stale-result gates; synthetic fixtures only."""
from copy import deepcopy
from io import BytesIO
import pytest
from docx import Document
from core.design_summary import snapshot, _connection, summarize_checks, display_rows, DRAFT
from core.report_style import REPORT_MODES
from core.design_review_report import build_review_docx
from core.project_io import serialize_project_json_bytes,load_project_json_bytes
from core.prestress_handoff import prepare_handoff,record_reanalysis,handoff_status
from core.sls_stress_review import save_review as sls_save
from core.uls_flexure_review import save_review as flex_save
from core.member_shear_torsion import save as member_save
from core.joint_envelope import save as joint_save
from core.deflection_review import save as defl_save, store_source
from test_prestress_handoff import project, source
from test_sls_stress_review import fixture
from test_uls_flexure_review import uls_fixture
from test_member_shear_torsion import cfg, case
from test_deflection_review import source as defl_source


def get(s,k):
    return next(r for r in s["checks"]+s["sources"] if r["Check"]==k)


def test_blank_project_never_promotes_baseline():
    p,_=fixture()
    before=deepcopy(p);s=snapshot(p)
    assert s["status"]==DRAFT and p==before
    assert all(r["Value"] is None for r in s["checks"])
    assert all("PASS" not in r["Status"] for r in s["checks"]+s["sources"])
    assert not s["recorded_run"]


@pytest.fixture
def integrated(case,cfg):
    p,c=uls_fixture()
    j,jc=case;_,mc=cfg
    p["project"]["name"]="SYNTHETIC INTEGRATION ONLY"
    p["materials"].update(fc_mpa=50.,fy_mpa=390.)
    p["joint_uls_source"]=j["joint_uls_source"]
    from core.dxf_geometry_review import save_review as save_dxf
    drawing=deepcopy(j["dxf_geometry_reviews"]["shear_keys"]["review"])
    drawing["drawing_type"]=p["project"]["name"]
    save_dxf(p,drawing,"actual",True,"SYNTHETIC QA ONLY")
    # Ensure shared inputs are complete before saving dependent reviews.
    for role,name,a in [
        ("transfer","QA TRANSFER",[(0,0),(5,10),(10,0)]),
        ("service","QA SERVICE",[(0,0),(5,-40),(10,0)]),
        ("live","QA LL IM",[(0,0),(5,-30),(10,0)])
    ]:store_source(p,defl_source(p,role,name,a))
    flex_save(p,c)
    mc.update(compare_reinforcement=True,reinforcement_confirmed=True,reinforcement_reference="QA ONLY",web_available_mm2_mm=5.,flange_available_mm2_mm=2.,al_available_mm2=10000.,provided_spacing_mm=150.)
    member_save(p,mc)
    jc.update(resistance_mode="external",contact_confirmed=True,capacity_reference="SYNTHETIC",min_compression_mpa=2,left_r_kn=100,right_r_kn=500,contact_mode="external_verified",external_contact_reference="QA")
    joint_save(p,jc)
    _,sc=fixture()
    for r in sc["limits"]:
        if r["Stage"]=="service":r.update({"Compression limit (MPa)":.5,"Tension limit (MPa)":0.,"Limit reference":"QA"})
    sls_save(p,sc)
    dc=dict(confirmed=True,run="QA RUN",line="QA line",geometry_reference="QA drawing only",limit_reference="QA only",coverage_reference="QA samples",load_reference="QA only",start_m=0.,end_m=10.,design_span_m=10.,max_gap_m=5.,basis="chord",limit_mode="mm",limit_value=25.,direction="absolute")
    defl_save(p,dc)
    return p


def test_integrated_review_exact_summary_and_roundtrip(integrated):
    p=integrated;s=snapshot(p)
    assert all(r for r,_ in s["reviews"].values()),[(k,status) for k,(r,status) in s["reviews"].items() if not r]
    assert get(s,"Live-load deflection")["Value"]==pytest.approx(1.2)
    assert get(s,"Live-load deflection")["Status"]=="EXCEEDS — REVIEW"
    assert get(s,"Shear keys (entered resistance)")["Value"]==pytest.approx(p["joint_envelope_review"]["result"]["resistance"]["left_dc"])
    assert get(s,"Unassigned stress criteria")["Status"]=="LIMIT NOT SET"
    zero=get(s,"Service Zero tension")
    assert zero["Unit"]=="MPa" and zero["Value"]==0
    assert get(s,"Combined web steel")["Value"]==pytest.approx(p["member_shear_torsion_review"]["result"]["provided"]["web_dc"])
    before=deepcopy(p)
    q=load_project_json_bytes(serialize_project_json_bytes(p))
    ss=snapshot(q)
    assert s["checks"]==ss["checks"]
    assert s["connections"]==ss["connections"]
    assert p==before
    assert all(a["Connection"]=="HANDOFF NOT RECONCILED" for a in s["connections"])


def test_material_change_withholds_all_stale_metrics(integrated):
    p=integrated;p["materials"]["fc_mpa"]+=1
    s=snapshot(p)
    assert all(v[0] is None for v in s["reviews"].values())
    assert all(a["Value"] is None for a in s["checks"])
    assert all("STALE" in a["Status"] or "INVALID" in a["Status"] for a in s["checks"])


def test_design_summary_same_in_all_report_modes(integrated):
    before=deepcopy(integrated);data=[]
    for mode in REPORT_MODES:
        d=Document(BytesIO(build_review_docx(integrated,mode=mode)))
        assert any(p.text=="Design Review Summary" for p in d.paragraphs)
        data.append([[[c.text for c in row.cells] for row in t.rows] for t in d.tables[:3]])
    assert data[0]==data[1]==data[2]
    assert integrated==before


def canonical_loss_project():
    # The legacy loss fixture is intentionally a partial dict. Populate schema
    # before computing the saved inputs, as the real application does.
    from core.segmental_loss import solve,input_fingerprint
    from core.loss_engineering_audit import compare_loss
    p,_=project()
    p=load_project_json_bytes(serialize_project_json_bytes(p))
    tl=p["tendon_layout"];m=tl["adopted_model"];s=tl["actual_strand_schedule"];c=p["prestress"]["segmental_time_step_inputs"]
    r=solve(p,m,s,c,cells=40,steps=50)
    r["input_fingerprint"]=input_fingerprint(p,m,s,c)
    r["convergence_loss_pct_points"]=.001
    r["engineering_audit"]=compare_loss(p,m,s,c,r)
    r["engineering_audit"]["input_fingerprint"]=r["input_fingerprint"]
    p["prestress"]["segmental_time_step_result"]=r
    return p

def test_normalized_record_hash_prevents_stale_attestation():
    p=canonical_loss_project();prepare_handoff(p,"loads","QA model",True)
    for stage in ("uls","transfer","service"):p["fea_results"]["stage_imports"][stage]=source(stage,-101.)
    record_reanalysis(p,"QA run",True)
    q=load_project_json_bytes(serialize_project_json_bytes(p))
    assert handoff_status(q)["status"]=="REANALYSIS RECORDED"
    # Keep the same file digest but change a normalized force ordinate.
    p["fea_results"]["stage_imports"]["service"]["records"][0]["P"]-=1
    assert handoff_status(p)["status"]=="REANALYSIS SOURCE CONTENT CHANGED"
    assert not handoff_status(p)["can_record"]
    assert not snapshot(p)["recorded_run"]


def test_legacy_attestation_reconfirm_without_losing_sources():
    p,_=project();prepare_handoff(p,"loads","QA model",True)
    for stage in ("uls","transfer","service"):p["fea_results"]["stage_imports"][stage]=source(stage,-101.)
    record_reanalysis(p,"QA run",True)
    del p["prestress"]["csibridge_handoff"]["reanalysis"]["normalized_hashes"]
    assert handoff_status(p)["status"]=="REANALYSIS REVIEW"
    assert handoff_status(p)["can_record"]
    assert not snapshot(p)["recorded_run"]
    record_reanalysis(p,"QA run",True)
    assert handoff_status(p)["status"]=="REANALYSIS RECORDED"


def test_prepared_handoff_identity_cannot_be_edited():
    p,_=project();prepare_handoff(p,"loads","QA model",True)
    p["prestress"]["csibridge_handoff"]["final_pe_kn"]*=.9
    assert handoff_status(p)["status"]=="HANDOFF STALE"


def test_run_reference_matching_is_not_source_acceptance(integrated):
    r=snapshot(integrated)["reviews"]
    h={"status":"REANALYSIS RECORDED","record":{"reanalysis":{"run_reference":"QA ONLY"}}}
    out=_connection(r,h,True,None)
    assert out[0]["Connection"]=="RUN REFERENCE DIFFERS — REVIEW"
    assert out[1]["Connection"]=="REFERENCE MATCH; SEPARATE EXPORT REVIEW"
    assert "outside" in out[1]["Evidence"]
    assert all("PASS" not in a["Connection"] for a in out)
    assert all(a["Connection"]=="HANDOFF NOT RECONCILED" for a in _connection(r,h,False,None))


def test_unresolved_flexure_does_not_hide_available_exceedance():
    r={"flexure":({"rows":[{"D/C":None},{"D/C":1.0000001,"Case":"ULS","Station (m)":1,"Cut":2,"Side":"Before","Compression face":"Top"}],
          "included_cuts":1,"total_cuts":2,"summaries":[{}],"excluded_cases":["U2"]},"CURRENT")}
    for k in ("member","joint","sls","deflection"):r[k]=(None,"NOT EVALUATED")
    rows=summarize_checks(r)
    assert rows[0]["Status"]=="EXCEEDS — REVIEW"
    assert "NO POSITIVE CAPACITY" in rows[1]["Status"]
    assert rows[1]["Value"] is None
    assert display_rows(rows)[0]["Status"]=="EXCEEDS — REVIEW"
