from io import BytesIO
import pytest
from openpyxl import Workbook
from core.csi_flexure_benchmark import parse,compare,REQUIRED,TEXT

def workbook(unit="KN-m",offset=30.,status=0):
    w=Workbook();s=w.active
    s.append(["TABLE:  Bridge Super Design AASHTOLRFD14 06 - CBoxFlexure"])
    s.append(list(REQUIRED))
    lengths={"Station","DepthGirder","CGFibTop","CGFibBot","CGPTTop","CGPTBot","cDistForPos","aDistForPos","cDistForNeg","aDistForNeg"}
    areas={"AreaSect","AreaPTTop","AreaPTBot","AreaRebTop","AreaRebBot"}
    def u(k):
        if k in ("ResistPos","ResistNeg","DemandMax","DemandMin"):return unit
        if k in ("EqFpuBot","FcConc","EqFpsForPos","EqFpsForNeg"):return "KN/m2"
        if k in lengths:return "m"
        if k in areas:return "m2"
        if k=="I33Sect":return "m4"
        return "Text" if k in TEXT else "Unitless"
    s.append([u(k) for k in REQUIRED])
    t=w.create_sheet();t.append(["TABLE:  Bridge Super Design - Design Result Status"])
    t.append(["DesReqName","BridgeObj","CutID","Station","Location","BridgeSect","Status"])
    t.append(["Text","Text","Unitless","m","Text","Text","Unitless"])
    for cut,x,side in [(1,0,"After"),(2,2,"Before"),(3,2,"After"),(4,4,"Before")]:
        p={**{k:0. for k in REQUIRED},"DesReqName":"Test","BridgeObj":"B","Station":offset+x,"Location":side,
           "ComboMax":"U1","ComboMin":"U1","DemandMax":80.,"DemandMin":-10.,"ResistPos":100.,"ResistNeg":0. if cut==1 else 20.,"PhiFactor":.9}
        s.append([p[k] for k in REQUIRED])
        t.append(["Test","B",cut,offset+x,side,"Entire Bridge Section",status])
    out=BytesIO();w.save(out);return out.getvalue()

def inputs():
    from core.fea_results import SOURCE_STATE_COMPONENT_ENVELOPE
    records=[];rows=[]
    for cut,x,side in [(1,0,"After"),(2,2,"Before"),(3,2,"After"),(4,4,"Before")]:
        for case in ("U1","U2"):
            for step,m in (("Min",-5),("Max",60 if case=="U1" else 75)):
                records.append(dict(BridgeObj="B",SectCutNum=cut,Distance=x,LocType=side,OutputCase=case,StepType=step,SourceState=SOURCE_STATE_COMPONENT_ENVELOPE,P=0,M2=0,M3=m))
        rows.append({"Cut":cut,"Side":side,"Case":"U2","Compression face":"Top","Mr bound (kN·m)":90.,"D/C":.83})
    return {"records":records},{"config":{"m3_sign":1},"rows":rows,"fc":60.,"phi":.75,"phi_w":.93,"fpe":1100.,"fpy":1680.}

def test_reference_and_app_envelopes_separate():
    b=compare(parse(workbook(),"B"),*inputs())
    assert len(b["rows"])==4 and b["offset"]==30.
    r=b["rows"][0]
    assert r["CSI_unresolved"] and b["csi_unresolved"]==1
    assert r["DemandMax"]==80 and r["AppDemandMax"]==75
    assert r["AppAtCSIComboMax"]==60 and r["AppComboMax"]=="U2"
    assert r["AppMrPos"]==90 and r["AppMrNeg"] is None
    assert r["CSI_DC_Neg"] is None and r["CSI_DC_Pos"]==.8
    assert b["rows"][1]["x"]==b["rows"][2]["x"]

@pytest.mark.parametrize("kw",[{"unit":"N-mm"},{"status":1}])
def test_reject_wrong_unit_or_unavailable_result(kw):
    with pytest.raises(ValueError):parse(workbook(**kw),"B")

def test_reject_wrong_cut_coordinates():
    s,r=inputs();s["records"][-1]["Distance"]+=.2
    with pytest.raises(ValueError):compare(parse(workbook(),"B"),s,r)

def test_chart_reversed_and_zero_distinct_from_gap():
    from visualization.csi_flexure_benchmark import comparison_chart
    b=compare(parse(workbook(),"B"),*inputs())
    f=comparison_chart(b)
    assert f.layout.yaxis.autorange=="reversed"
    assert list(next(t for t in f.data if t.name=="CSI − resistance").y)[0]==0
    assert not any(t.name=="App − review bound" for t in f.data)
