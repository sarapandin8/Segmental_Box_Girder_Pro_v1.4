from io import BytesIO
import pytest
from openpyxl import Workbook
from core.tendon_response_audit import HEADERS, ROLES, audit_response, read_response

def workbook(force, *, mid=True, reverse=False):
    wb=Workbook(); ws=wb.active; ws.title="Tendon Losses"; ws.append(HEADERS)
    rows=[(0,100,98,98,force[0]),(1,99,97,97,force[0]),(1,99,97,97,force[1]),(2,98,96,96,force[1])]
    if mid: rows.insert(3,(1.5,None,None,None,force[1]))
    if reverse: rows.reverse()
    for row in rows:ws.append(row)
    buf=BytesIO();wb.save(buf);return buf.getvalue()

def tendon():
    return {"force_imported_kN":100,"area_mm2":100,"jack_from":"Start",
            "vertical_profile":[{"x_m":0,"dp_top_m":0},{"x_m":2,"dp_top_m":0,"seg_type":"Linear"}],
            "horizontal_profile":[{"x_m":0,"horiz_off_m":0},{"x_m":2,"horiz_off_m":0,"seg_type":"Linear"}]}

def files():
    return {r:(r+".xlsx",workbook(f)) for r,f in zip(ROLES,[(80,90),(2,4),(-1,1),(72,81)])}

def test_response_integration_duplicate_distances_and_midpoint():
    a=audit_response(files(),tendon(),.9,confirmed=True)
    assert a["row_count"]==5 and a["stations"]==4 and a["response_only_rows"]==1
    assert a["pt_kn"]==85 and a["dc_kn"]==3 and a["sdl_kn"]==0
    assert a["final_kn"]==79.5 and a["loss_pct"]==pytest.approx(20.5)
    assert a["factor_ok"] and a["review_only"]

def test_reject_mapping_and_extent():
    with pytest.raises(ValueError,match="Confirm"):audit_response(files(),tendon(),.9)
    t=tendon();t["horizontal_profile"][1]["horiz_off_m"]=2
    with pytest.raises(ValueError,match="differs"):audit_response(files(),t,.9,confirmed=True)
    t=tendon();t["force_imported_kN"]=101
    with pytest.raises(ValueError,match="Pj"):audit_response(files(),t,.9,confirmed=True)

def test_reject_different_stations_and_order():
    f=files();f["SDL"]=("bad.xlsx",workbook((-1,1),mid=False))
    with pytest.raises(ValueError,match="distances"):audit_response(f,tendon(),.9,confirmed=True)
    with pytest.raises(ValueError,match="distances"):read_response(workbook((1,2),reverse=True))

def test_scale_mismatch_not_passed():
    a=audit_response(files(),tendon(),.8,confirmed=True)
    assert not a["factor_ok"] and a["max_error_kn"]>1

def test_signed_permanent_factors():
    a=audit_response(files(),tendon(),.9,confirmed=True,dc_factor=.5,sdl_factor=0)
    assert a["final_kn"]==78
