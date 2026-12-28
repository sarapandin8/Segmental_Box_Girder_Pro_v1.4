from copy import deepcopy
from collections import defaultdict
from core.uls_flexure_review import evaluate
from visualization.flexure_figures import span_view, moment_chart, cut_table
from test_flexure_span_ui import mixed_project

def test_independent_capacity_all_cases_and_no_demand():
    p,c=mixed_project()
    src=p["fea_results"]["stage_imports"]["uls"]
    # The workbook source integrity must remain intact, so test all-case
    # projection by evaluating a single workbook and constructing a distinct
    # second case of the evaluated result + corresponding source rows.
    r=evaluate(p,c)
    assert r["phi"]==.9 and r["phi_w"]==1.
    assert len(r["capacity_rows"])==20
    inactive=[q for q in r["capacity_rows"] if q["Mu (kN·m)"] is None]
    assert len(inactive)==4 and all(q["D/C"] is None for q in inactive)
    assert all(q["Resistance status"] for q in inactive)
    v=span_view(r,None,"Both",src)
    assert len(v["capacity_by"])==20 and len(cut_table(v))==20
    f=moment_chart(v)
    for face,label,sign in [("Top","Positive resistance",1),("Bottom","Negative resistance",-1)]:
        t=next(t for t in f.data if t.name==label)
        assert list(t.y)==[sign*v["capacity_by"][(face,k)]["Mr credit (kN·m)"] if v["capacity_by"][(face,k)]["Mr credit (kN·m)"] is not None else None for k in v["keys"]]
    assert r["phi_basis"].startswith("CONDITIONAL")
    q=deepcopy(r);source=deepcopy(src)
    for row in r["rows"]:q["rows"].append({**row,"Case":"SECOND"})
    for row in r["capacity_rows"]:q["capacity_rows"].append({**row,"Case":"SECOND"})
    for row in src["records"]:source["records"].append({**row,"OutputCase":"SECOND"})
    q["summaries"].append({**q["summaries"][0],"Case":"SECOND"})
    allv=span_view(q,None,"Both",source)
    assert len(allv["cases"])==2 and allv["bounds"][:2]==v["bounds"][:2]
    assert allv["max_dc"]["D/C"]==v["max_dc"]["D/C"]
