from copy import deepcopy
from io import BytesIO
import pytest
from openpyxl import load_workbook
from core.fea_results import read_csibridge_force_workbook
from core.uls_source_roles import audit_uls_pair
from core.design_summary import snapshot
from test_sls_stress_review import fixture,workbook
from test_joint_envelope import case

def altered(*, case_name=None, side=None, single=False, force_change=True):
    w=load_workbook(BytesIO(workbook("uls")));s=w.active
    for n in range(4,s.max_row+1):
        if case_name:s.cell(n,5,case_name)
        if side and s.cell(n,2).value==2:s.cell(n,4,side)
        if force_change:s.cell(n,9,300 if s.cell(n,7).value=="Max" else -100)
    if single:
        for n in range(s.max_row,3,-1):
            if s.cell(n,7).value=="Min":s.delete_rows(n)
            else:s.cell(n,7,"")
    out=BytesIO();w.save(out)
    return read_csibridge_force_workbook(out.getvalue(),filename="pair.xlsx",stage="uls")

def test_pair_exact_identity_is_not_role_proof(case):
    p,c=case
    p["fea_results"]["stage_imports"]["uls"]=read_csibridge_force_workbook(workbook("uls"),filename="incl.xlsx",stage="uls")
    before=deepcopy(p)
    a=audit_uls_pair(p)
    assert a["status"]=="PAIR COVERAGE MATCH — VERIFY FORCE ROLES"
    assert (a["matched"],a["inclusive_only"],a["concrete_only"])==(8,0,0)
    assert a["cases"][0]["Case"]=="CASE_uls"
    assert p==before
    assert any(r["Check"]=="Paired ULS source coverage" and r["Status"]==a["status"] for r in snapshot(p)["sources"])

@pytest.mark.parametrize("change",["case","side","single"])
def test_pair_coverage_reports_case_side_step_differences(change):
    p,_=fixture()
    p["fea_results"]["stage_imports"]["uls"]=read_csibridge_force_workbook(workbook("uls"),filename="incl.xlsx",stage="uls")
    p["joint_uls_source"]=altered(case_name="DIFFERENT" if change=="case" else None,side="After" if change=="side" else None,single=change=="single")
    a=audit_uls_pair(p)
    assert a["status"]=="PAIR COVERAGE DIFFERS — REVIEW",a
    assert a["inclusive_only"]>0 and a["concrete_only"]>0
    assert any(x["Example inclusive only"] for x in a["cases"])

def test_pair_missing_invalid_and_identical_roles():
    p,_=fixture()
    assert audit_uls_pair(p)["status"]=="PAIR SOURCE MISSING"
    p["fea_results"]["stage_imports"]["uls"]=read_csibridge_force_workbook(workbook("uls"),filename="incl.xlsx",stage="uls")
    p["joint_uls_source"]=deepcopy(p["fea_results"]["stage_imports"]["uls"])
    assert audit_uls_pair(p)["status"]=="PAIR ROLE CONFLICT"
    p["joint_uls_source"]["stage"]="transfer"
    assert audit_uls_pair(p)["status"]=="PAIR SOURCE INVALID"
