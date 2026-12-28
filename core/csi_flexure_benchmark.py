"""Read-only CSiBridge AASHTO14 CBoxFlexure benchmark.

Never alters project inputs, capacity, acceptance status or source fingerprints.
Raw CSI design demand is NOT identified with Bridge Object Forces demand.
"""
from collections import defaultdict
from io import BytesIO
from hashlib import sha256
import math
from openpyxl import load_workbook

REQUIRED = ("DesReqName", "BridgeObj", "Station", "Location", "ResistPos", "DemandMax",
            "ComboMax", "ResistNeg", "DemandMin", "ComboMin", "PhiFactor",
            "AreaSect", "I33Sect", "AreaPTTop", "AreaPTBot", "CGPTTop", "CGPTBot",
            "DepthGirder", "CGFibTop", "CGFibBot", "EqFpuBot", "kFactorBot",
            "FcConc", "BlockFactor", "cDistForPos", "aDistForPos", "EqFpsForPos",
            "cDistForNeg", "aDistForNeg", "EqFpsForNeg", "AreaRebTop", "AreaRebBot")
TEXT = {"DesReqName", "BridgeObj", "Location", "ComboMax", "ComboMin"}

def _num(v):
    if isinstance(v, bool) or v is None:
        raise ValueError("Required numeric CSI field is missing.")
    x = float(v)
    if not math.isfinite(x):
        raise ValueError("Nonfinite CSI result.")
    return x

def _table(wb, prefix, cols, units):
    hits = [s for s in wb if str(s.cell(1, 1).value or "").startswith(prefix)]
    if len(hits) != 1:
        raise ValueError(f"Exactly one '{prefix}' worksheet required.")
    s = hits[0]
    headers = [c.value for c in s[2]]
    if any(headers.count(k) != 1 for k in cols):
        raise ValueError("Missing or duplicate required CSI table fields.")
    idx = {k: headers.index(k) for k in cols}
    for k, unit in units.items():
        if str(s.cell(3, idx[k]+1).value or "").strip().lower() != unit.lower():
            raise ValueError(f"Unexpected units for {k}; export in kN, m.")
    out = []
    for n, values in enumerate(s.iter_rows(min_row=4, values_only=True), 4):
        if not any(v is not None for v in values):
            continue
        out.append({"ExcelRow": n, **{k: values[i] if i < len(values) else None for k, i in idx.items()}})
    return out

def parse(data, bridge):
    wb = load_workbook(BytesIO(data), read_only=True, data_only=True)
    try:
        rows = _table(wb, "TABLE:  Bridge Super Design AASHTOLRFD14 06 - CBoxFlexure", REQUIRED,
                      {**{k: "KN-m" for k in ("ResistPos","ResistNeg","DemandMax","DemandMin")},
                       **{k: "KN/m2" for k in ("EqFpuBot","FcConc","EqFpsForPos","EqFpsForNeg")},
                       **{k: "m2" for k in ("AreaSect","AreaPTTop","AreaPTBot","AreaRebTop","AreaRebBot")},
                       **{k: "m" for k in ("Station","DepthGirder","CGFibTop","CGFibBot","CGPTTop","CGPTBot","cDistForPos","aDistForPos","cDistForNeg","aDistForNeg")},
                       "I33Sect":"m4", "PhiFactor":"Unitless", "kFactorBot":"Unitless", "BlockFactor":"Unitless"})
        status = _table(wb, "TABLE:  Bridge Super Design - Design Result Status",
                        ("DesReqName","BridgeObj","CutID","Station","Location","BridgeSect","Status"),
                        {"CutID":"Unitless","Station":"m","Status":"Unitless"})
    finally:
        wb.close()
    rows = [r for r in rows if r["BridgeObj"] == bridge]
    if not rows or len({r["DesReqName"] for r in rows}) != 1:
        raise ValueError("Export exactly one CBoxFlexure design request for the active bridge.")
    request=rows[0]["DesReqName"]
    index = {}
    for s in status:
        if s["BridgeObj"] != bridge or s["DesReqName"] != request or s["BridgeSect"] != "Entire Bridge Section":
            continue
        k=(_num(s["Station"]),s["Location"])
        cut=_num(s["CutID"])
        if k in index or cut != int(cut) or cut < 1 or _num(s["Status"]) != 0:
            raise ValueError("CSI design status is ambiguous or unavailable at a cut.")
        index[k]=int(cut)
    seen=set()
    for r in rows:
        for k in REQUIRED:
            if k not in TEXT:r[k]=_num(r[k])
        k=(r["Station"],r["Location"])
        if k not in index or k in seen or r["Location"] not in ("Before","After"):
            raise ValueError("CSI results cannot be uniquely matched to Entire Bridge Section status.")
        seen.add(k); r["Cut"]=index[k]
        if (r["DemandMax"] < r["DemandMin"] or min(r["ResistPos"],r["ResistNeg"]) < 0
                or not 0 < r["PhiFactor"] <= 1 or min(r["AreaPTTop"],r["AreaPTBot"]) < 0):
            raise ValueError("Inverted demand or invalid CSI resistance/factor.")
    if seen != set(index) or len({r["Cut"] for r in rows}) != len(rows):
        raise ValueError("Incomplete or duplicate CSI cut coverage.")
    return dict(request=request,bridge=bridge,rows=sorted(rows,key=lambda r:r["Cut"]),sha256=sha256(data).hexdigest())

def _dc(demand, capacity):
    return demand/capacity if demand > 0 and capacity > 0 else None

def compare(parsed, source, review):
    """Match cut identity and verify common station shift; retain source signs."""
    from core.uls_flexure_review import _components
    bridge=parsed["bridge"]
    groups=defaultdict(list)
    for r in source["records"]:
        if r["BridgeObj"] != bridge:
            raise ValueError("App source bridge differs from benchmark.")
        groups[(int(r["SectCutNum"]),r["LocType"],r["OutputCase"])].append(r)
    if not groups:raise ValueError("No app ULS forces.")
    by=defaultdict(list);cases={k[2] for k in groups}
    for (cut,side,case),rr in groups.items():
        lo,hi,_=_components(rr)
        if float(lo["Distance"]) != float(hi["Distance"]):
            raise ValueError("App cut station mismatch.")
        by[(cut,side)].append((case,float(lo["Distance"]),float(lo["M3"]),float(hi["M3"])))
    expected={(r["Cut"],r["Location"]) for r in parsed["rows"]}
    if expected != set(by):
        raise ValueError("CSI and app cut identities differ. Check active object and export coverage.")
    pos_face="Top" if review["config"]["m3_sign"]==1 else "Bottom"
    neg_face="Bottom" if pos_face=="Top" else "Top"
    review_idx={(r["Cut"],r["Side"],r["Case"],r["Compression face"]):r for r in review["rows"]}
    rows=[]; offset=None
    for c in parsed["rows"]:
        cut,side=c["Cut"],c["Location"];v=by[(cut,side)]
        if {a[0] for a in v} != cases or len({a[1] for a in v}) != 1:
            raise ValueError("Incomplete app force case or station coverage.")
        x=v[0][1]; delta=c["Station"]-x
        if offset is None:offset=delta
        if abs(offset-delta)>0.00011:
            raise ValueError("CSI station coordinates do not match app cuts with one constant origin shift.")
        mn=min(v,key=lambda a:a[2]); mx=max(v,key=lambda a:a[3])
        lookup={a[0]:a for a in v}
        if c["ComboMax"] not in lookup or c["ComboMin"] not in lookup:
            raise ValueError("One or more CSI controlling combinations are absent in app source.")
        rp=review_idx.get((cut,side,mx[0],pos_face));rn=review_idx.get((cut,side,mn[0],neg_face))
        # Source envelope capacities only at demand-governing case/face, never
        # falsely called global capacity or used to fabricate missing resistance.
        rows.append({**c,"x":x,"AppDemandMax":mx[3],"AppDemandMin":mn[2],
                     "AppComboMax":mx[0],"AppComboMin":mn[0],
                     "AppAtCSIComboMax":lookup[c["ComboMax"]][3],"AppAtCSIComboMin":lookup[c["ComboMin"]][2],
                     "AppMrPos":rp["Mr bound (kN·m)"] if rp else None,
                     "AppMrNeg":rn["Mr bound (kN·m)"] if rn else None,
                     "CSI_DC_Pos":_dc(c["DemandMax"],c["ResistPos"]),
                     "CSI_DC_Neg":_dc(-c["DemandMin"],c["ResistNeg"]),
                     "CSI_unresolved":(c["DemandMax"]>0 and c["ResistPos"]==0) or (c["DemandMin"]<0 and c["ResistNeg"]==0),
                     "DeltaMax":c["DemandMax"]-mx[3],"DeltaMin":c["DemandMin"]-mn[2]})
    gov=max(rows,key=lambda r:max(r["CSI_DC_Pos"] or 0,r["CSI_DC_Neg"] or 0))
    appgov=max((r for r in review["rows"] if r["D/C"] is not None),key=lambda r:r["D/C"],default=None)
    return {**parsed,"rows":rows,"offset":offset,"cases":sorted(cases),"csi_governing":gov,
            "app_governing":appgov,"csi_unresolved":sum(r["CSI_unresolved"] for r in rows),
            "app_fc":review["fc"],"app_phi":review["phi"]*review["phi_w"],
            "app_fpe":review["fpe"],"app_fpy":review["fpy"]}

def bonded_formula_probe(c):
    """Reverse-check of exported positive resistance, only for unmixed, no-rebar
    positive rectangular-block cases. Numerical evidence, not CSI model setting."""
    if (c["AreaPTTop"] != 0 or c["AreaPTBot"] <= 0 or c["AreaRebTop"] != 0
            or c["AreaRebBot"] != 0 or c["aDistForPos"] <= 0):
        return None
    dp=c["CGFibTop"]+c["CGPTBot"]
    if not 0<c["cDistForPos"]<dp:return None
    fps=c["EqFpuBot"]*(1-c["kFactorBot"]*c["cDistForPos"]/dp)
    mr=c["PhiFactor"]*c["AreaPTBot"]*c["EqFpsForPos"]*(dp-c["aDistForPos"]/2)
    return dict(dp=dp,fps_mpa=fps/1000,Mr=mr,
                fps_match=abs(fps-c["EqFpsForPos"])<=1.0,
                mr_match=abs(mr-c["ResistPos"])<=max(.1,abs(c["ResistPos"])*1e-5))

def sensitivity_at_row(review, row, phi=.90):
    """Conditional diagnostic only, not a proposed/checking resistance factor."""
    from core.uls_flexure_review import CompressionBlock, solve, bound_capacity
    p=review["section_outline"]; b=CompressionBlock(p["outer"][0],p["hole"],row["Compression face"]=="Top")
    if phi not in (.75,.90):raise ValueError("Unsupported trial factor.")
    args=(b,row["Aps projected (mm²)"],row["dp (mm)"],review["le_mm"],review["fpe"],review["fpy"],review["fc"])
    lo=solve(*args,row["Pu min (kN)"],phi);hi=solve(*args,row["Pu max (kN)"],phi)
    if lo is None or hi is None:return None
    mr=bound_capacity(lo,hi,b.centroid,row["dp (mm)"],phi)
    return dict(Mr=mr,dc=_dc(row["Mu (kN·m)"],mr),fps_min=min(lo["fps"],hi["fps"]),fps_max=max(lo["fps"],hi["fps"]))
