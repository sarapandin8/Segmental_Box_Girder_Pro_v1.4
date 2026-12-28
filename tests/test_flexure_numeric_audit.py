"""Synthetic numerical verification of the scoped model; not design benchmarks."""
from copy import deepcopy
from io import BytesIO
import pytest
from docx import Document
from core.flexure_numeric_audit import ClippedSection, new_summary, audit_endpoint
from core.flexure_figures import case_span_series
from core.uls_flexure_review import CompressionBlock, evaluate, solve, stress_block, K_UNBONDED, save_review, current_review
from core.design_review_report import build_review_docx
from core.calculation_sheet import HEADERS
from test_uls_flexure_review import rect, uls_fixture


@pytest.mark.parametrize("top",[True,False])
def test_clip_matches_exact_hollow_and_concave_polygon(top):
    # Flanges with reentrant corners and a void in the web.
    shape=[(0,0),(4000,0),(4000,300),(3000,300),(3000,1700),
           (4000,1700),(4000,2000),(0,2000),(0,1700),(1000,1700),(1000,300),(0,300)]
    hole=[(1300,800),(2700,800),(2700,1200),(1300,1200)]
    b=CompressionBlock(shape,[hole],top);a=ClippedSection(shape,[hole],top)
    for d in [0,1,150,300,799.9,800,1000,1200,1700,1999.99,2000]:
        assert a.integrate(d)==pytest.approx(b.integrate(d),abs=1e-5)
    assert a.area==pytest.approx(4.64e6)
    assert a.centroid==pytest.approx(1000.)


@pytest.mark.parametrize("top",[True,False])
def test_clip_inclined_web_and_off_center_void(top):
    outer=[(0,0),(2000,0),(3500,2000),(-1500,2000)]
    holes=[[(500,400),(1500,400),(2100,1600),(-100,1600)]]
    a=ClippedSection(outer,holes,top);b=CompressionBlock(outer,holes,top)
    for d in [25,200,400,700,1300,1600,1875,2000]:
        assert a.integrate(d)==pytest.approx(b.integrate(d),abs=1e-5)


@pytest.mark.parametrize("pu",[-1000.,0.,9000.])
def test_independent_closed_form_rectangular_root(pu):
    w,depth=4000.,2000.;area,dp,le,fpe,fpy,fc,phi=6160.,1700.,43725.,1100.,1674.,60.,.75
    alpha,beta=stress_block(fc)
    # From equilibrium, linear in c while the steel cap is inactive.
    den=alpha*fc*w*beta+area*K_UNBONDED/le
    c=(pu/phi*1000+area*(fpe+K_UNBONDED*dp/le))/den
    assert fpe+K_UNBONDED*(dp-c)/le<fpy
    b=CompressionBlock(rect(w,depth),[],True)
    r=solve(b,area,dp,le,fpe,fpy,fc,pu,phi)
    assert r["c"]==pytest.approx(c,abs=1e-8)
    ref=ClippedSection(rect(w,depth),[],True)
    stats=new_summary()
    v=audit_endpoint(ref,r,stats,area=area,dp=dp,le=le,fpe=fpe,fpy=fpy,fc=fc,pu=pu,phi=phi,alpha=alpha,beta=beta,k=K_UNBONDED)
    assert stats["solved_endpoints"]==1
    assert v["Ac"]==pytest.approx(w*beta*c)


def test_independent_capped_root():
    area,dp,le,fpe,fpy,fc,phi,pu=6160.,1800.,10000.,1200.,1300.,60.,.75,0.
    alpha,beta=stress_block(fc)
    c=(area*fpy+pu/phi*1000)/(alpha*fc*4000*beta)
    assert fpe+K_UNBONDED*(dp-c)/le>fpy
    r=solve(CompressionBlock(rect(),[],True),area,dp,le,fpe,fpy,fc,pu,phi)
    assert r["c"]==pytest.approx(c,abs=1e-8)
    assert r["fps"]==fpy


def test_audit_withholds_corrupt_solver(monkeypatch):
    import core.uls_flexure_review as module
    old=module.solve
    def corrupt(*args,**kwargs):
        r=old(*args,**kwargs)
        if r:r["Ac"]+=1000.
        return r
    monkeypatch.setattr(module,"solve",corrupt)
    p,c=uls_fixture()
    with pytest.raises(ValueError,match="audit.*Ac mismatch"):evaluate(p,c)
    assert not p.get("uls_flexure_review")


def test_audit_withholds_missed_bracket(monkeypatch):
    import core.uls_flexure_review as module
    monkeypatch.setattr(module,"solve",lambda *a,**kw:None)
    p,c=uls_fixture()
    with pytest.raises(ValueError,match="missed a bracketed root"):evaluate(p,c)


def test_case_plot_keeps_before_after_and_absent_unresolved():
    p,c=uls_fixture();r=evaluate(p,c)
    rr=deepcopy(r)
    rr["rows"]=[x for x in rr["rows"] if not (x["Cut"]==2 and x["Compression face"]=="Top")]
    x=next(x for x in rr["rows"] if x["Cut"]==3 and x["Compression face"]=="Top")
    x["Mr bound (kN·m)"]=x["D/C"]=None
    series=case_span_series(rr,"CASE_uls","Top")
    assert series["keys"][1:3]==[(5.,2,"Before"),(5.,3,"After")]
    assert series["mu"][1] is None and series["mu"][2] is not None
    assert series["mr"][1:3]==[None,None] and series["unresolved"]==1


def test_report_three_modes_keep_audit_and_governing_numbers():
    p,c=uls_fixture();r=save_review(p,c)
    a=r["numerical_audit"]
    assert a["endpoint_checks"]==a["solved_endpoints"]+a["unresolved_endpoints"]>0
    assert a["bound_checks"]>0
    assert a["max_residual_kn"]<1e-5
    sheets=[]
    for mode in ("compact","standard","detailed"):
        d=Document(BytesIO(build_review_docx(p,mode=mode)))
        txt=" ".join(x.text for x in d.paragraphs)
        assert "6.6 Independent numerical verification" in txt
        assert "Figure 6.2. All reviewed strength cases" in txt and "Figure 6.3. Current net section" in txt
        assert "not code/design acceptance" in txt
        sheets.append([tuple(c.text for c in r.cells) for t in d.tables if tuple(c.text for c in t.rows[0].cells)==HEADERS for r in t.rows[1:]])
    assert sheets[0]==sheets[1]==sheets[2]
    p["uls_flexure_review"]["policy"]="ULS-PT-PM3-REVIEW-1"
    assert current_review(p)[0] is None


def test_linked_minimum_requires_consistent_local_mean_and_force():
    from test_prestress_handoff import project
    from core.uls_flexure_review import linked_fpe
    p,r=project()
    assert linked_fpe(p)==pytest.approx(min(t["fpe min (MPa)"] for t in r["tendons"]))
    t=p["prestress"]["segmental_time_step_result"]["tendons"][0]
    t["fpe min (MPa)"]=t["fpe avg (MPa)"]+10.
    assert linked_fpe(p) is None
    t["fpe min (MPa)"]=t["fpe avg (MPa)"]-10.
    t["Pe (kN)"]+=100.
    assert linked_fpe(p) is None


def test_unbracketed_state_is_explicitly_unresolved():
    area,dp,le,fpe,fpy,fc,phi,pu=6160.,1800.,10000.,1100.,1674.,60.,.75,1e7
    alpha,beta=stress_block(fc)
    b=CompressionBlock(rect(),[],True)
    assert solve(b,area,dp,le,fpe,fpy,fc,pu,phi) is None
    stats=new_summary()
    assert audit_endpoint(ClippedSection(rect(),[],True),None,stats,area=area,dp=dp,le=le,
        fpe=fpe,fpy=fpy,fc=fc,pu=pu,phi=phi,alpha=alpha,beta=beta,k=K_UNBONDED) is None
    assert stats["unresolved_endpoints"]==1 and stats["solved_endpoints"]==0
