"""BG40 R10 visual semantics from synthetic, real audited solver outputs."""
from copy import deepcopy
import pytest
from PIL import Image
import plotly.graph_objects as go
from visualization.report_span_figures import (envelope,stress_chart,member_chart,deflection_chart,
    auto_chart,png,BLUE,ORANGE,FILL)
from visualization.flexure_figures import span_view,moment_chart
from test_flexure_span_ui import mixed_project
from core.uls_flexure_review import evaluate as flexure
from test_sls_stress_review import fixture as sls_fixture
from core.sls_stress_review import evaluate as sls
from test_deflection_review import model
from core.deflection_review import evaluate as deflect
from test_member_shear_torsion import cfg
from test_joint_envelope import case
from core.member_shear_torsion import evaluate as member

def trace(f,n):
    return next(t for t in f.data if t.name==n)

def check_png(f):
    b=png(f)
    im=Image.open(b)
    assert im.format=="PNG" and im.width>1300 and im.height>600

def test_gap_safe_envelope_and_no_fake_single_fill():
    f=go.Figure()
    envelope(f,[0,1,2,3,4],[-2,-3,None,-2,-3],[2,3,None,2,3])
    poly=[t for t in f.data if t.fill=="toself"]
    assert len(poly)==2
    assert list(poly[0].x)==[0,1,1,0] and list(poly[1].x)==[3,4,4,3]
    assert list(trace(f,"Envelope Min").y)==[-2,-3,None,-2,-3]
    assert trace(f,"Envelope Min").connectgaps is False
    g=go.Figure();envelope(g,[0,1],[2,3],[2,3])
    assert len(g.data)==1 and g.data[0].fill is None

@pytest.mark.parametrize("sign",[1,-1])
def test_signed_actual_source_envelope_not_directional_clipping(sign):
    p,c=mixed_project();c["m3_sign"]=sign
    r=flexure(p,c);source=p["fea_results"]["stage_imports"]["uls"];old=deepcopy(r)
    v=span_view(r,"CASE_uls","Both",source);f=moment_chart(v)
    lo,hi,_,_=v["bounds"]
    assert list(trace(f,"Mu envelope min").y)==lo
    assert list(trace(f,"Mu envelope max").y)==hi
    assert any(a>0 for a in lo) if sign==1 else any(b<0 for b in hi)
    for face,sg in (("Top",1),("Bottom",-1)):
        cap=trace(f,"Positive resistance" if face=="Top" else "Negative resistance")
        assert cap.line.color==ORANGE
        for k,y in zip(v["keys"],cap.y):
            q=v["capacity_by"].get((face,k))
            assert y==(q["Mr credit (kN·m)"]*sg if q and q["Mr credit (kN·m)"] is not None else None)
    assert any(t.fill=="toself" for t in f.data)
    assert r==old
    check_png(f)

def test_sls_current_limits_and_distinct_faces():
    p,c=sls_fixture()
    for l in c["limits"]:
        l.update({"Compression limit (MPa)":10.0,"Tension limit (MPa)":0.0,"Limit reference":"SYNTHETIC QA"})
    r=sls(p,c);old=deepcopy(r)
    for face in ("Top","Bottom","Stress"):
        f=stress_chart(r,"service",face)
        assert tuple(f.layout.xaxis.range)==(0,10)
        assert list(trace(f,"Compression limit").y)==[-10,-10]
        assert list(trace(f,"Tension limit").y)==[0,0]
        assert trace(f,"Envelope Min").line.color==BLUE
        assert list(trace(f,"Envelope Min").x)==[0,5,5,10]
        assert list(trace(f,"Envelope Min").y)==[a[f"{face} min (MPa)"] for a in r["rows"] if a["Stage"]=="service"]
    assert r==old
    check_png(f)
    # Different criteria: do not imply a common limit.
    rr=deepcopy(r);orig=[a for a in rr["rows"] if a["Stage"]=="service"]
    for row in orig:rr["rows"].append({**row,"Case":"DISTINCT","Compression limit (MPa)":4.0})
    allf=stress_chart(rr,"service","Top")
    assert not any(t.name=="Compression limit" for t in allf.data)
    assert "limits differ" in allf.layout.annotations[0].text
    checked=stress_chart(rr,"service","Top","DISTINCT")
    assert list(trace(checked,"Compression limit").y)==[-4,-4]

def test_member_al_actual_review_and_limits():
    p,c=cfg.__wrapped__(case.__wrapped__());r=member(p,c)
    f=member_chart(r,"al",config=c)
    assert max(trace(f,"Additional longitudinal Al").y)==r["requirements"]["al_mm2"]
    assert not any("available" in t.name for t in f.data)
    g=member_chart(r,"dc",config=c)
    assert list(trace(g,"D/C limit = 1.0").y)==[1,1]
    check_png(f)

def test_deflection_role_limits_and_raw_chord_values():
    p,c=model.__wrapped__();r=deflect(p,c);old=deepcopy(r)
    z=next(a for a in r["results"] if a["role"]=="service")
    f=deflection_chart(z,r)
    assert list(trace(f,"Lower displacement bound").y)==[a["review_lo_mm"] for a in z["rows"]]
    assert not any("LL limit" in t.name for t in f.data)
    assert trace(f,"Raw lo").visible=="legendonly"
    z=next(a for a in r["results"] if a["role"]=="live");g=deflection_chart(z,r)
    assert list(trace(g,"Downward LL limit").y)==[-25,-25]
    assert list(trace(g,"Upward LL limit").y)==[25,25]
    assert r==old
    check_png(g)

def test_automatic_intervals_no_between_region_line():
    f=auto_chart({"span_m":10,"limit_mpa":None,"rows":[{"start_m":1,"end_m":2,"principal_mpa":.4},{"start_m":8,"end_m":9,"principal_mpa":.7}]})
    t=trace(f,"Interval upper bound")
    assert list(t.x)==[1,2,None,8,9,None];assert list(t.y)==[.4,.4,None,.7,.7,None]
    assert len([t for t in f.data if "limit" in t.name.lower()])==0
    check_png(f)

def test_app_sls_final_default_top_and_bottom():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from core.sls_stress_review import save_review
    from core.project_io import serialize_project_json_bytes
    p,c=sls_fixture()
    for l in c["limits"]: l.update({"Compression limit (MPa)":1.0,"Tension limit (MPa)":0.0,"Limit reference":"SYNTHETIC QA"})
    save_review(p,c)
    at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=120)
    at.session_state["_pending_project_json_load"]={"raw":serialize_project_json_bytes(p),"filename":"SYNTHETIC.json","workspace":"8 SLS Stress","subpage":"8.3 Final"}
    at.run()
    assert not at.exception,at.exception
    scope=next(w for w in at.radio if w.label=="Plot scope")
    assert scope.value=="Both"
    charts=at.get("plotly_chart")
    assert len(charts)>=2
    import json
    specs=[json.loads(x.proto.spec) for x in charts]
    titles=[a["layout"]["title"]["text"] for a in specs]
    assert any("Top fiber normal stress" in a for a in titles) and any("Bottom fiber normal stress" in a for a in titles)
    scope.set_value("Bottom").run()
    assert not at.exception
    assert len(at.get("plotly_chart"))==1
