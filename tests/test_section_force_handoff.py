from copy import deepcopy
from io import BytesIO
import pytest
from openpyxl import Workbook
from test_prestress_handoff import project
from core.segmental_loss import solve,input_fingerprint
from core.loss_engineering_audit import compare_loss
from core.section_force_handoff import audit_section_forces, loss_ledger, DEFAULT_CASES, COLUMNS
from core.prestress_handoff import save_section_sls_factor,saved_linear_sls_factor,prepare_handoff,handoff_status

def fixture():
    p,_=project()
    p["section"]["yt_from_top_m"]=.8
    m=p["tendon_layout"]["adopted_model"]; s=p["tendon_layout"]["actual_strand_schedule"]
    c=p["prestress"]["segmental_time_step_inputs"]
    r=solve(p,m,s,c,cells=160,steps=200)
    r["input_fingerprint"]=input_fingerprint(p,m,s,c);r["convergence_loss_pct_points"]=.001
    r["engineering_audit"]=compare_loss(p,m,s,c,r)
    r["engineering_audit"]["input_fingerprint"]=r["input_fingerprint"]
    assert r["engineering_audit"]["passed"]
    p["prestress"]["segmental_time_step_result"]=r
    return p,m,r

def workbook(final=True, factor=.9, missing=None, bad_units=False, bad_coord=False, duplicate=False,badspan=False,bad_sign=False):
    b=Workbook(); s=b.active; s.title="Bridge Object Forces"
    s.append(["TABLE:  Bridge Object Forces"]);s.append(COLUMNS)
    s.append(["Text","Unitless","m","Text","Text","Text","N" if bad_units else "KN","KN","KN","KN-m","KN-m","KN-m","m","m","m"])
    cuts=[(0.,"After"),(2.,"Before"),(2.,"After"),(4.,"Before"),(4.,"After"),(6.,"Before"),(6.,"After"),(8.,"Before"),(8.,"After"),(11. if badspan else 10.,"Before")]
    for role in DEFAULT_CASES:
        if role==missing or (not final and role=="FINAL_PT"):continue
        for i,(x,side) in enumerate(cuts,1):
            n=4000. if bad_sign else -4000.; moment=-1600.
            if role=="FINAL_PT":n*=factor;moment*=factor
            elif role=="DEAD":n=-30.;moment=400.
            elif role=="SDL":n=-20.;moment=250.
            row=["S1",i,x,side,DEFAULT_CASES[role],"Combination" if role=="FINAL_PT" else "LinStatic",n,0.,0.,0.,0.,moment,x,0.,.1 if bad_coord and role=="SDL" else 0.]
            s.append(row)
            if duplicate and role=="DEAD" and i==2:s.append(row)
    f=BytesIO();b.save(f);return f.getvalue()

def run(data,**opts):
    p,m,r=fixture()
    return audit_section_forces(data,p,m,r,confirmed=True,**opts)

def test_initial_only_factor_exact_and_moment_check():
    p,m,r=fixture(); a=audit_section_forces(workbook(False),p,m,r,confirmed=True)
    td=loss_ledger(r)["td_kn"]
    assert a["factor"]==pytest.approx(1-td/4000)
    assert a["moment_factor"]==pytest.approx(a["factor"])
    assert a["review_only"] and not a["has_final"]
    assert len(a["rows"])==10 and a["selected_count"]==8
    assert a["rows"][4]["CSI trial permanent P (kN)"]==pytest.approx(-4000*a["factor"]-50)
    assert a["rows"][4]["TD reduction N (kN)"]==pytest.approx(td)

def test_final_case_and_gravity_multipliers_never_drive_factor():
    a=run(workbook(False))
    b=run(workbook(True,.85),applied_factor=.85,dc_factor=.5,sdl_factor=.2)
    c=run(workbook(True,.9),applied_factor=.85)
    assert a["factor"]==b["factor"]==c["factor"]
    assert b["scale_ok"] is True and c["scale_ok"] is False
    assert b["rows"][4]["CSI trial permanent P (kN)"]==pytest.approx(-4000*b["factor"]-19)

@pytest.mark.parametrize("options,pattern",[
    ({"bad_units":True},"units"),({"missing":"DEAD"},"Missing"),({"bad_coord":True},"coordinates"),
    ({"duplicate":True},"duplicate"),({"badspan":True},"extent"),({"bad_sign":True},"negative")])
def test_parse_and_sign_gates(options,pattern):
    with pytest.raises(ValueError,match=pattern):run(workbook(**options))

def test_explicit_record_bound_to_loss_and_source_without_mutation():
    p,m,r=fixture();before=deepcopy(p["tendon_layout"])
    with pytest.raises(ValueError):save_section_sls_factor(p,workbook(False),"test",False)
    with pytest.raises(ValueError,match="mismatch"):save_section_sls_factor(p,workbook(True,.9),"test",True,applied_factor=.85)
    rec=save_section_sls_factor(p,workbook(False),"synthetic initial model",True)
    assert saved_linear_sls_factor(deepcopy(p))==rec and rec["basis"]=="section_proxy"
    assert p["tendon_layout"]==before and p["prestress"]["segmental_time_step_result"]==r
    h=prepare_handoff(p,"elements_linear","trial only",True)
    assert h["sls_factor"]==rec["factor"]
    p["criteria"]={"changed":True}
    assert saved_linear_sls_factor(p) is None
    assert handoff_status(p)["status"]=="HANDOFF STALE"

def test_ledger_reconciles_no_double_count():
    p,m,r=fixture(); l=loss_ledger(r)
    assert l["equivalent_pt_kn"]+l["gravity_kn"]==pytest.approx(l["net_pe_kn"])
    assert l["gross_pct"]-100*l["gravity_kn"]/l["pj_kn"]==pytest.approx(l["net_pct"])
    assert l["app_factor"]==pytest.approx(1-l["td_kn"]/l["initial_pt_kn"])
