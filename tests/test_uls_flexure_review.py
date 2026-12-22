from copy import deepcopy
from io import BytesIO
import pytest
from docx import Document
from core.uls_flexure_review import (CompressionBlock,stress_block,solve,bound_capacity,cut_basis,
    build_profiles,evaluate,save_review,current_review,K_UNBONDED)
from core.fea_results import read_csibridge_force_workbook
from core.tendon_adoption import tendon_model_fingerprint
from core.design_review_report import build_review_docx
from core.project_io import serialize_project_json_bytes,load_project_json_bytes
from test_sls_stress_review import fixture,workbook

def rect(w=4000,d=2000):
    return [(0,0),(w,0),(w,d),(0,d)]

def uls_fixture():
    p,_=fixture()
    p["project"].update(design_code="AASHTO LRFD 2020",tendon_system="External / Unbonded PT")
    p["materials"].update(fc_mpa=60.,fpu_mpa=1860.,fpy_mpa=1674.)
    ts=[]
    for name,h in (("T1-L",.5),("T1-R",-.5)):
        ts.append(dict(tendon=name,area_mm2=3080.,fpu_mpa=1860.,jacking_stress_mpa=1395.,
            vertical_profile=[dict(x_m=x,dp_top_m=z,seg_type=t) for x,z,t in [(0,1.5,"Start of Tendon"),(5,1.8,"Linear"),(10,1.5,"Linear to End of Tendon")]],
            horizontal_profile=[dict(x_m=x,horiz_off_m=h,seg_type=t) for x,t in [(0,"Start of Tendon"),(10,"Linear to End of Tendon")]]))
    model=dict(valid=True,active_bridge_object="B2_SPAN1",span_m=10.,tendons=ts,total_area_mm2=6160.)
    p["tendon_layout"].update(model=deepcopy(model),adopted_model=model,adopted_model_fingerprint=tendon_model_fingerprint(model))
    p["fea_results"]["stage_imports"]["uls"]=read_csibridge_force_workbook(workbook("uls"),filename="ULS.xlsx",stage="uls")
    cfg=dict(confirmed=True,run_reference="SYNTHETIC",pt_basis="TEST only",geometry_reference="Rectangle",fpe_reference="Hypothetical",
        start_m=0.,end_m=10.,normal_weight=True,simple_span=True,m3_sign=1,wall_slenderness=15.,fpe_mode="manual",fpe_mpa=1100.,cases=["CASE_uls"])
    return p,cfg

def test_block_rect_and_hollow_exact():
    b=CompressionBlock(rect(),[[(1000,500),(3000,500),(3000,1500),(1000,1500)]],True)
    assert b.area==pytest.approx(6e6)
    assert b.centroid==pytest.approx(1000)
    A,z=b.integrate(1000)
    assert A==pytest.approx(3e6)
    assert z==pytest.approx((2e6*250+1e6*750)/3e6)
    assert stress_block(60)==pytest.approx((.85,.65))
    assert stress_block(100)[0]<.85
    with pytest.raises(ValueError):stress_block(200)

@pytest.mark.parametrize("pu",[-500,0,5000])
def test_rect_equilibrium_and_cap(pu):
    b=CompressionBlock(rect(),[],True)
    area,dp,le,fc,fpe,fpy,phi=6160,1800,10018,60,1100,1674,.75
    r=solve(b,area,dp,le,fpe,fpy,fc,pu,phi)
    assert r is not None and abs(r["residual"])<1e-7
    assert r["fps"]==pytest.approx(min(fpy,fpe+K_UNBONDED*(dp-r["c"])/le))
    assert r["Ac"]==pytest.approx(4000*r["a"])
    assert r["C"]-r["T"]==pytest.approx(pu/phi,abs=1e-7)
    assert r["Mr"]==pytest.approx(phi*(r["T"]*(dp-1000)+r["C"]*(1000-r["a"]/2))/1000)
    assert solve(b,area,dp,le,fpe,fpy,fc,-1e7,phi) is None
    assert solve(b,area,dp,le,fpe,fpy,fc,1e7,phi) is None

def test_bound_contains_all_sampled_axial_capacity():
    b=CompressionBlock(rect(),[[(1000,500),(3000,500),(3000,1500),(1000,1500)]],True)
    for dp in (500,1800):
        args=(b,6160,dp,43725,1100,1674,60)
        a=solve(*args,-2000,.65);z=solve(*args,10000,.65)
        bound=bound_capacity(a,z,b.centroid,dp,.65)
        for P in range(-2000,10001,100):
            assert bound<=solve(*args,P,.65)["Mr"]+1e-7

def test_cut_side_cos_and_actual_length():
    p,_=uls_fixture();model=p["tendon_layout"]["adopted_model"]
    profiles=build_profiles(model,10,2000,1860)
    assert profiles[0]["length"]>10
    a,dp=cut_basis(profiles,5,"Before",2000,True)
    assert a==pytest.approx(6160*5/(25+.09)**.5)
    assert dp==pytest.approx(1800)
    model["tendons"][0]["vertical_profile"][-1]["dp_top_m"]=1.8
    with pytest.raises(ValueError,match="symmetric"):build_profiles(model,10,2000,1860)

def test_review_envelopes_save_stale_word():
    p,c=uls_fixture();r=save_review(p,c)
    assert r["included_cuts"]==4 and len(r["rows"])==8
    assert r["area_mm2"]==6160 and r["le_mm"]>10000
    assert all(x["Source mode"]=="INDEPENDENT COMPONENT BOUND" for x in r["rows"])
    assert {x["Compression face"] for x in r["rows"]}=={"Top","Bottom"}
    assert all(x["Pu min (kN)"]==3000 and x["Pu max (kN)"]==6000 for x in r["rows"])
    assert all(x["Mu (kN·m)"]==(300 if x["Compression face"]=="Top" else 200) for x in r["rows"])
    p=load_project_json_bytes(serialize_project_json_bytes(p),"test.json")
    assert current_review(p)[0] is not None
    doc=Document(BytesIO(build_review_docx(p)))
    txt=" ".join(x.text for x in doc.paragraphs)+" ".join(c.text for t in doc.tables for r in t.rows for c in r.cells)
    assert "RESTRICTED PT-ONLY" in txt and "DRAFT" in txt and "Excel rows Pu" in txt
    p["materials"]["fc_mpa"]+=1
    assert current_review(p)[0] is None

@pytest.mark.parametrize("change,pattern",[("confirm","Confirm"),("wall","slenderness"),("fpe","effective stress"),("linked","effective stress"),("unlocked","Adopt"),("span","extent"),("code","Restricted"),("case","Select")])
def test_guards(change,pattern):
    p,c=uls_fixture()
    if change=="confirm":c["confirmed"]=False
    if change=="wall":c["wall_slenderness"]=36
    if change=="fpe":c["fpe_mpa"]=0
    if change=="linked":c["fpe_mode"]="linked_minimum"
    if change=="unlocked":p["tendon_layout"]["model"]["span_m"]=9.
    if change=="span":
        tl=p["tendon_layout"];tl["adopted_model"]["span_m"]=9.;tl["model"]=deepcopy(tl["adopted_model"]);tl["adopted_model_fingerprint"]=tendon_model_fingerprint(tl["model"])
    if change=="code":p["project"]["design_code"]="OTHER"
    if change=="case":c["cases"]=[]
    with pytest.raises(ValueError,match=pattern):evaluate(p,c)

def test_before_after_different_slope_and_straight_length():
    profiles=[dict(x=[0.,5.,10.],v=[1.,1.,1.5],h=[0.,0.,0.],cos=[1.,5/(25+.25)**.5],area=1000.)]
    ap_before,dp_before=cut_basis(profiles,5.,"Before",2000,True)
    ap_after,dp_after=cut_basis(profiles,5.,"After",2000,True)
    assert ap_before==1000 and ap_after<1000
    assert dp_before==dp_after==1000

def test_single_state_and_equal_axial_bound():
    p,c=uls_fixture()
    # Fresh validated single-state workbook with its own actual stage label.
    from openpyxl import load_workbook
    w=load_workbook(BytesIO(workbook("transfer")));sh=w.active
    for row in list(sh.iter_rows())[3:]:row[4].value="CASE_uls"
    b=BytesIO();w.save(b)
    p["fea_results"]["stage_imports"]["uls"]=read_csibridge_force_workbook(b.getvalue(),filename="ULS.xlsx",stage="uls")
    r=evaluate(p,c)
    assert len(r["rows"])==4
    assert all(x["Source mode"]=="SINGLE STATE" and x["P min Excel row"]==x["M3 Excel row"] for x in r["rows"])
    for x in r["rows"]:
        assert x["Mr bound (kN·m)"]==pytest.approx(x["low"]["Mr"])
