from copy import deepcopy
from io import BytesIO
import numpy as np
import pytest
from openpyxl import Workbook
from core.csi_spatial_audit import _limits,_geometry,_profile,_at,_mean,audit_spatial
from core.section_force_handoff import COLUMNS,DEFAULT_CASES
from core.tendon_batch_audit import audit_batch_zip
from test_tendon_batch_audit import setup,archive

def fixture():
    model,result=setup()
    model["active_bridge_object"]="B"
    batch=audit_batch_zip(archive(),model,result,.9,confirmed=True,mirror_confirmed=True)
    return model,batch

def section(bad_span=False, sign=-1):
    w=Workbook();s=w.active;s.title="Bridge Object Forces"
    s.append(["TABLE:  Bridge Object Forces"]);s.append(COLUMNS)
    s.append(["Text","Unitless","m","Text","Text","Text","KN","KN","KN","KN-m","KN-m","KN-m","m","m","m"])
    cuts=[(0.,"After",160),(.5,"Before",160),(1.,"Before",160),(1.,"After",180),(1.5,"After",180),(2.1 if bad_span else 2.,"Before",180)]
    for role in ("PT","DEAD","SDL"):
        for i,(x,side,p) in enumerate(cuts,1):
            s.append(["B",i,x,side,DEFAULT_CASES[role],"LinStatic",sign*p,0,0,0,0,0,x,0,0])
    b=BytesIO();w.save(b);return b.getvalue()

def test_duplicate_limits_and_interpolation():
    x=np.array([0.,1.,1.,2.]);y=np.array([100.,110.,80.,90.])
    assert _limits(x,y,1.,"Before")== (110.,True)
    assert _limits(x,y,1.,"After")== (80.,True)
    assert _limits(x,y,.5,"After")== (105.,False)
    assert _limits(x,y,1.5,"Before")== (85.,False)
    with pytest.raises(ValueError,match="outside"):_limits(x,y,2.01,"After")

def test_same_station_balance_and_preserve_mirror_identity():
    m,b=fixture();before=deepcopy(b)
    a=audit_spatial(section(),m,b,confirmed=True)
    assert a["review_only"] and a["direct"]==1 and a["mirrored"]==1
    assert a["arc_average_kn"]==pytest.approx(170)
    assert a["zones"][0]["Projected tendon tension (kN)"]==pytest.approx(170)
    assert a["zones"][2]["Signed sum P + Tcos (kN)"]==pytest.approx(0)
    assert all(r["Signed sum P + Tcos (kN)"]==pytest.approx(0) for r in a["cuts"])
    assert a["cuts"][2]["Projected tendon tension (kN)"]==160
    assert a["cuts"][3]["Projected tendon tension (kN)"]==180
    assert a["jumps"][1]["Source"]=="T1-L" and a["jumps"][1]["Nearest feature"]=="NO NEAR GEOMETRY FEATURE"
    assert all(j["Nominal jump (kN)"]==0 for j in a["jumps"])
    assert b==before and "factor" not in a

def test_inclined_geometry_arc_projection_and_bend_side():
    m,b=fixture();t=m["tendons"][0]
    t["vertical_profile"]=[{"x_m":0.,"dp_top_m":0.},{"x_m":1.,"dp_top_m":1.,"seg_type":"Linear"},{"x_m":2.,"dp_top_m":1.,"seg_type":"Linear"}]
    x,arc,cos,features=_geometry(t)
    assert arc[-1]==pytest.approx(1+2**.5)
    profile={"source":"T1-L","rows":[{"Distance (m)":d,"PT-only (kN)":100.} for d in [0.,arc[1],arc[1],arc[2]]]}
    p=_profile(t,profile)
    assert _at(p,1.,"Before")[1]==pytest.approx(100/2**.5)
    assert _at(p,1.,"After")[1]==pytest.approx(100)
    assert _mean(p,0.,2.)[1]==pytest.approx((100+100/2**.5)/2)
    assert features[1][1]=="INFERRED BEND"
    profile["rows"][-1]["Distance (m)"]+=.01
    with pytest.raises(ValueError,match="arc mismatch"):_profile(t,profile)

@pytest.mark.parametrize("confirmed,bad_span,sign,pattern",[(False,False,-1,"Confirm"),(True,True,-1,"extent"),(True,False,1,"compressive")])
def test_confirmation_span_and_sign_gates(confirmed,bad_span,sign,pattern):
    m,b=fixture()
    with pytest.raises(ValueError,match=pattern):audit_spatial(section(bad_span,sign),m,b,confirmed=confirmed)

def test_incomplete_tendon_coverage_rejected():
    m,b=fixture();del b["profiles"]["T1-R"]
    with pytest.raises(ValueError,match="All adopted"):audit_spatial(section(),m,b,confirmed=True)
