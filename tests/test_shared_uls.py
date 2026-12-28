import numpy as np
import pytest
from math import sqrt
from core.shared_uls import actions_at,derive
from core.segmental_loss import solve
from test_segmental_loss import fixture

def sp():
    # Mirrored 3D 3-4-5 chord and a kink at 4 m; force constant.
    u=np.array([[4/5,0,3/5],[1,0,0]])
    paths={}
    for sign in (-1,1):
        paths[str(sign)]={"u":u.copy(),"theor":np.zeros(2),"count":np.zeros(2),
                         "reverse":False,"trial":1000.,"fj":1000.,"shift":0.,
                         "aps":1000.,"z":np.array([0,3,3]),"y":np.ones(3)*sign,
                         "ds":np.array([5.,4.])}
    return {"edges":np.array([0.,4.,8.]),"paths":paths,"k":0.,"allowance":0.}
def test_signed_one_sided_actions():
    a=sp()
    before,_=actions_at(a,4,"Before",1)
    after,_=actions_at(a,4,"After",1)
    assert before["V2"]==pytest.approx(1200)
    assert before["P"]==pytest.approx(-1600)
    assert before["M3"]==pytest.approx(-3200)
    assert after["V2"]==0 and after["P"]==-2000 and after["M3"]==-4000
    assert before["T"]==before["M2"]==before["V3"]==0
def test_unbalanced_lateral_actions_block():
    a=sp();a["paths"]["1"]["fj"]=900.
    with pytest.raises(ValueError,match="net lateral"):actions_at(a,3,"After",1)
def test_missing_source_and_bad_station():
    with pytest.raises(ValueError,match="Import ULS once"):derive({})
    with pytest.raises(ValueError,match="outside"):actions_at(sp(),9,"After",1)
def test_spatial_extension_does_not_change_loss_result():
    p,m,s,c=fixture()
    base=solve(p,m,s,c,cells=20,steps=20)
    spatial=solve(p,m,s,c,cells=20,steps=20,spatial=True)
    local=spatial.pop("spatial")
    assert spatial==base
    force,_=actions_at(local,5,"After",1.2)
    assert force["P"]==pytest.approx(-base["pe_kn"])
    assert force["V2"]==force["M3"]==0.
def test_signed_friction_in_both_jack_directions():
    a=sp();a["k"]=.03
    for p in a["paths"].values():p["theor"][:]=.1
    left,_=actions_at(a,1,"After",1)
    right,_=actions_at(a,3,"Before",1)
    assert abs(left["P"])>abs(right["P"])
    for p in a["paths"].values():p["reverse"]=True
    left,_=actions_at(a,1,"After",1)
    right,_=actions_at(a,3,"Before",1)
    assert abs(left["P"])<abs(right["P"])
