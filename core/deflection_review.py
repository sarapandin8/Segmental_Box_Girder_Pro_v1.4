"""Source-gated vertical displacement review; not a beam or staged solver."""
from copy import deepcopy
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
from math import isfinite
import json
from pathlib import Path
import pandas as pd

from core.serviceability_audit import displacement_audit

SOURCE_POLICY="CSI_VERTICAL_REVIEW_1"
POLICY="CSI_VERTICAL_AUDIT_2"
ROLES={"transfer":"Transfer stage total","permanent":"Final sustained (net camber)","service":"Final service total","live":"Incremental live load + impact"}
REQUIRED={"transfer","service","live"}
LIMITATIONS=[
 "Only sampled vertical displacements from the same confirmed bridge line, coordinate system, analysis run and displacement datum. The workbook alone does not verify the analysis model or load contents.",
 "No additional prestress, DEAD, SDL, creep or shrinkage deformation is calculated or added. Final sustained and total service cases must already contain the appropriate final actions; a linear prestress multiplier is not a staged-construction deflection analysis.",
 "Live-load result is the separately exported incremental service railway live-load/dynamic contribution. Do not subtract independent total or permanent envelopes to obtain it; confirm no duplicate dynamic factor.",
 "For support-chord-relative review, supports must correspond to actual bearing-center stations and the same line/datum. Independent envelope extrema yield conservative interval bounds, not a simultaneous deflected shape. No interpolation or beyond-sample extreme proof.",
 "Only the explicitly entered live-load and optional case/direction-specific project limits are compared. Blank transfer, permanent and service directions remain unassessed. Track twist, lateral displacement, rotation, differential rail displacement, dynamic comfort, construction and time-dependent deformation acceptance remain outside this review."
]
MAX_BYTES=15*1024*1024
MAX_ROWS=12000

def digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def number(value,label):
    if isinstance(value,bool):raise ValueError(f"{label}: numeric value required")
    try:v=float(value)
    except (TypeError,ValueError):raise ValueError(f"{label}: numeric value required") from None
    if not isfinite(v):raise ValueError(f"{label}: finite value required")
    return v

def _label(value):
    return "" if value is None or pd.isna(value) else str(value).strip()

def read_excel(raw, filename, sheet=None):
    if not raw or len(raw)>MAX_BYTES:raise ValueError("Empty or oversized workbook (15 MB maximum).")
    if Path(filename).suffix.lower() not in {".xlsx",".xls"}:raise ValueError("Use Excel .xlsx or .xls.")
    try:
        with pd.ExcelFile(BytesIO(raw)) as wb:
            if sheet is None:return list(wb.sheet_names)
            if sheet not in wb.sheet_names:raise ValueError("Worksheet not found.")
            frame=wb.parse(sheet,header=None,nrows=MAX_ROWS+1,dtype=object,keep_default_na=False)
    except Exception as e:raise ValueError(f"Cannot read workbook: {e}") from None
    if len(frame)>MAX_ROWS or frame.shape[1]>80:raise ValueError("Workbook exceeds supported row/column limit.")
    return frame.values.tolist()

def parse_source(raw, filename, sheet, mapping, role, case, bridge, run, line, reference):
    """Map actual values, never infer a force column is a displacement."""
    if role not in ROLES or not all(isinstance(x,str) and x.strip() for x in (case,bridge,run,line,reference)):
        raise ValueError("Select role and enter actual case, bridge object, run, response line and source reference.")
    if mapping.get("confirmed") is not True:raise ValueError("Confirm vertical displacement source, units, direction and load content.")
    if mapping.get("station_unit") not in ("m","mm") or mapping.get("value_unit") not in ("m","mm") or type(mapping.get("up_sign")) is not int or mapping.get("up_sign") not in (-1,1):
        raise ValueError("Confirm station and displacement units and sign.")
    mode=mapping.get("mode")
    if mode not in ("single","wide","long"):raise ValueError("Select a supported source shape.")
    data=read_excel(raw,filename,sheet)
    header=mapping.get("header_row")
    first,last=mapping.get("first_row"),mapping.get("last_row")
    if not all(type(x) is int for x in (header,first,last)) or not 1<=header<first<=last<=len(data):
        raise ValueError("Select valid header and actual numeric Excel row range.")
    keys=["station","value"] if mode=="single" else ["station","low","high"] if mode=="wide" else ["station","value","step"]
    cols=[mapping.get(k) for k in keys]
    if any(type(x) is not int or x<0 or x>=len(data[header-1]) for x in cols) or len(set(cols))!=len(cols):
        raise ValueError("Map distinct valid columns.")
    headers=[_label(data[header-1][x]) for x in cols]
    if not all(headers):raise ValueError("Mapped columns require visible nonblank headers.")
    # Reject clearly wrong force/stress/tendon exports, not arbitrary CSI aliases.
    titles=" ".join([sheet,filename]+[_label(x) for x in data[header-1]]).lower()
    if any(x in titles for x in ("tendon losses","bridge object forces","bridge obj forces","prior to seating","after seating","kn-m","kn/m2","kn/mm2")):
        raise ValueError("Force, stress or tendon-loss data cannot be adopted as displacements.")
    if any(h.lower() in {"p","v2","v3","t","m2","m3","axial force","shear","moment","stress"} for h in headers[1:]):
        raise ValueError("Mapped response is labeled as force or stress.")
    station_scale=1 if mapping["station_unit"]=="m" else .001
    value_scale=1000 if mapping["value_unit"]=="m" else 1
    sign=mapping["up_sign"]
    rows=defaultdict(dict)
    for i in range(first,last+1):
        a=data[i-1]
        x=number(a[cols[0]],f"Row {i} station")*station_scale
        if x<0:raise ValueError(f"Row {i}: station must be measured from the confirmed nonnegative origin.")
        # round at sub-micrometre scale, reject conflicting duplicates
        x=round(x,9)
        def push(k,v):
            if k in rows[x]:
                if rows[x][k][0]!=v:raise ValueError(f"Conflicting duplicate station/response {x:g} m {k}; select a single response line and unambiguous records (no automatic averaging).")
                rows[x][k][1].append(i)
            else:rows[x][k]=[v,[i]]
        if mode=="wide":
            low=number(a[cols[1]],f"Row {i} minimum")*value_scale
            high=number(a[cols[2]],f"Row {i} maximum")*value_scale
            if low>high:raise ValueError(f"Row {i}: minimum exceeds maximum.")
            push("min",low);push("max",high)
        elif mode=="single":push("single",number(a[cols[1]],f"Row {i} displacement")*value_scale)
        else:
            step=_label(a[cols[2]]).lower()
            if step not in ("min","max","minimum","maximum"):raise ValueError(f"Row {i}: only explicit Min/Max step types supported.")
            push(step[:3],number(a[cols[1]],f"Row {i} displacement")*value_scale)
    if len(rows)<3:raise ValueError("At least three distinct actual stations required.")
    records=[]
    for x,a in sorted(rows.items()):
        if mode=="single":
            v,i=a["single"]; low=high=v;lr=hr=i
        else:
            if set(a)!={"min","max"}:raise ValueError(f"Incomplete Min/Max at {x:g} m.")
            low,lr=a["min"];high,hr=a["max"]
            if low>high:raise ValueError(f"Minimum exceeds maximum at {x:g} m.")
        if sign==-1:low,high,lr,hr=-high,-low,hr,lr
        records.append(dict(x_m=x,lo_mm=low,hi_mm=high,lo_row=lr[0],hi_row=hr[0],lo_rows=lr,hi_rows=hr))
    s=dict(policy=SOURCE_POLICY,filename=Path(filename).name,sheet=sheet,sha256=sha256(raw).hexdigest(),role=role,case=str(case).strip(),bridge=str(bridge).strip(),run=str(run).strip(),line=str(line).strip(),reference=str(reference).strip(),mapping=deepcopy(mapping),headers=headers,records=records)
    s["fingerprint"]=digest(s)
    return s

def context(p):
    # Same cache exclusions as Section 8: avoid invalidating on display-only
    # refreshes. Analysis source records and PT handoff changes still invalidate.
    ps={k:v for k,v in p.get("prestress",{}).items() if k not in {"crsh_Ac_m2","u_total_m","V_over_S_m","V_over_S_mm","V_over_S_in","h0_m","h0_in"}}
    lc={k:v for k,v in p.get("load_components",{}).items() if k not in {"wind_vb_m_s","wind_c_ws","wind_c_ws_wl"}}
    return digest(dict({k:p.get(k) for k in ("project","materials","section","criteria","loads","rail_loads","bridge_model","fea_results")},prestress=ps,load_components=lc,tendon_layout=p.get("tendon_layout")))

def _sources(p):
    return p.get("deflection_sources",[])

def store_source(p,s):
    validate_source(s)
    if s["bridge"]!=p.get("project",{}).get("bridge_object"):raise ValueError("Source bridge object does not match active project.")
    ss=[x for x in _sources(p) if (x["role"],x["case"])!=(s["role"],s["case"])]
    for x in ss:
        if x["role"]!=s["role"] and x["case"].casefold()==s["case"].casefold():raise ValueError("Same named case assigned to different roles. Confirm distinct CSI cases.")
        if x["role"]!=s["role"] and [(r["x_m"],r["lo_mm"],r["hi_mm"]) for r in x["records"]]==[(r["x_m"],r["lo_mm"],r["hi_mm"]) for r in s["records"]]:
            raise ValueError("Identical displacement histories assigned to different roles. Verify the distinct load cases and re-export; no automatic assumption.")
        if x["sha256"]==s["sha256"] and x["sheet"]==s["sheet"] and all(x["mapping"][k]==s["mapping"][k] for k in ("first_row","last_row")) and x["role"]!=s["role"]:
            raise ValueError("Same workbook/sheet/row range already used for a different role. Export distinct actual load cases.")
    p["deflection_sources"]=ss+[deepcopy(s)]

def validate_source(s):
    if s.get("policy")!=SOURCE_POLICY or s.get("fingerprint")!=digest({k:v for k,v in s.items() if k!="fingerprint"}):
        raise ValueError("Invalid saved displacement source; reimport.")
    if s["role"] not in ROLES or len(s["records"])<3:raise ValueError("Unsupported displacement source.")
    if not all(isinstance(s.get(k),str) and s[k].strip() for k in ("case","bridge","run","line","reference")):
        raise ValueError("Saved displacement source missing identity/reference.")
    m=s["mapping"]
    if m.get("mode") not in ("single","wide","long") or m.get("confirmed") is not True:
        raise ValueError("Invalid saved displacement mapping.")
    prev=-1
    for r in s["records"]:
        x=number(r["x_m"],"Station");lo=number(r["lo_mm"],"Minimum");hi=number(r["hi_mm"],"Maximum")
        if x<=prev or lo>hi:raise ValueError("Invalid station order or envelope.")
        for prefix in ("lo","hi"):
            ids=r[prefix+"_rows"]
            if not isinstance(ids,list) or not ids or r[prefix+"_row"]!=ids[0] or any(type(i) is not int or not m["first_row"]<=i<=m["last_row"] for i in ids) or len(set(ids))!=len(ids):
                raise ValueError("Invalid saved displacement source row trace.")
        if m["mode"]=="single" and (lo!=hi or r["lo_rows"]!=r["hi_rows"]):
            raise ValueError("Invalid single-state displacement trace.")
        prev=x

def stage_comparisons(results, config):
    """Optional separately entered upward/downward magnitudes at actual samples.
    Never infer sustained camber from total service or assign LL limits to stages.
    """
    expected={(z["role"],z["case"]) for z in results if z["role"]!="live"}
    entries=config.get("stage_limits",[])
    if not isinstance(entries,list):raise ValueError("Invalid stage displacement limit map.")
    lookup={}
    for item in entries:
        key=(item["role"],item["case"])
        if key not in expected or key in lookup:raise ValueError("Stage displacement limit mapping must match imported non-live cases.")
        ref=item.get("reference") or ""
        limits={}
        for direction in ("up","down"):
            raw=item.get(direction+"_mm")
            if raw is not None:
                v=number(raw,direction+" stage displacement limit")
                if v<=0:raise ValueError("Stage displacement limits must be positive magnitudes or blank.")
                limits[direction]=v
        if limits and (not isinstance(ref,str) or not ref.strip()):
            raise ValueError("Enter a project criterion reference for stage displacement limits.")
        if ref and not limits:raise ValueError("Stage displacement reference supplied without a limit.")
        lookup[key]=(limits,ref)
    out=[]
    for z in results:
        if z["role"]=="live":continue
        limits,ref=lookup.get((z["role"],z["case"]),({}, ""))
        for direction in ("up","down"):
            demand=z[direction+"_mm"];limit=limits.get(direction)
            dc=demand/limit if limit is not None else None
            if dc is not None and not isfinite(dc):raise ValueError("Nonfinite stage displacement utilization.")
            tr=z["governing_"+direction]
            out.append(dict(role=z["role"],case=z["case"],direction=direction,demand_mm=demand,limit_mm=limit,dc=dc,
                reference=ref if limit is not None else "",x_m=tr["x_m"] if demand>0 else None,
                source_row=tr["hi_row" if direction=="up" else "lo_row"] if demand>0 else None,
                status="LIMIT NOT SET" if dc is None else "EXCEEDS — REVIEW" if dc>1 else "WITHIN SCREEN ONLY"))
    return out

def evaluate(p,c):
    ss=_sources(p)
    if not ss:raise ValueError("Import displacement results first.")
    if c.get("confirmed") is not True or not all(isinstance(c.get(k),str) and c[k].strip() for k in ("run","line","geometry_reference","limit_reference","coverage_reference","load_reference")):
        raise ValueError("Confirm analysis identity, support geometry, project criterion, load and sampling coverage.")
    start,end=number(c.get("start_m"),"Left support station"),number(c.get("end_m"),"Right support station")
    L=number(c.get("design_span_m"),"Effective design span")
    gap=number(c.get("max_gap_m"),"Maximum approved station spacing")
    if not 0<=start<end or L<=0 or not 0<gap<end-start:raise ValueError("Enter increasing support stations, positive design span and smaller positive sampling gap.")
    if c.get("basis") not in ("chord","already_relative","absolute"):raise ValueError("Select displacement datum.")
    mode=c.get("limit_mode")
    val=number(c.get("limit_value"),"Live-load limit")
    if val<=0 or mode not in ("ratio","mm"):raise ValueError("Enter positive explicit project limit.")
    limit=L*1000/val if mode=="ratio" else val
    if not isfinite(limit) or limit<=0:raise ValueError("Invalid calculated limit.")
    if c.get("direction") not in ("absolute","downward"):raise ValueError("Select project limit direction.")
    roles=set()
    seen=set()
    histories={}
    case_roles={}
    range_roles={}
    results=[]
    for s in ss:
        validate_source(s)
        if s["bridge"]!=p["project"]["bridge_object"] or s["run"]!=c["run"] or s["line"]!=c["line"]:
            raise ValueError("All displacement sources must match active bridge, confirmed run and response line.")
        ident=(s["role"],s["case"])
        if ident in seen:raise ValueError("Duplicate saved role and case.")
        seen.add(ident)
        case_id=s["case"].casefold()
        if case_id in case_roles and case_roles[case_id]!=s["role"]:raise ValueError("Same named case assigned to different roles.")
        case_roles[case_id]=s["role"]
        region=(s["sha256"],s["sheet"],s["mapping"]["first_row"],s["mapping"]["last_row"])
        if region in range_roles and range_roles[region]!=s["role"]:raise ValueError("Same workbook/sheet/row range assigned to different roles.")
        range_roles[region]=s["role"]
        hist=digest([(r["x_m"],r["lo_mm"],r["hi_mm"]) for r in s["records"]])
        if hist in histories and histories[hist]!=s["role"]:raise ValueError("Identical displacement histories assigned to different roles.")
        histories[hist]=s["role"]
        roles.add(s["role"])
        # No interpolation to supports; actual sample required.
        a=[r for r in s["records"] if start-1e-7<=r["x_m"]<=end+1e-7]
        if len(a)<3 or abs(a[0]["x_m"]-start)>1e-7 or abs(a[-1]["x_m"]-end)>1e-7:
            raise ValueError(f"{s['case']}: actual left/right support stations and interior samples required.")
        worst_gap=max(b["x_m"]-a0["x_m"] for a0,b in zip(a,a[1:]))
        if worst_gap>gap+1e-7:raise ValueError(f"{s['case']}: sample gap {worst_gap:g} m exceeds entered maximum.")
        left,right=a[0],a[-1]
        if c["basis"]=="already_relative" and max(abs(v) for b in (left,right) for v in (b["lo_mm"],b["hi_mm"]))>0.01:
            raise ValueError(f"{s['case']}: source declared support-relative but bearing values are not approximately zero (0.01 mm data screen).")
        rr=[]
        for i,r in enumerate(a):
            t=max(0.,min(1.,(r["x_m"]-start)/(end-start)))
            low,high=r["lo_mm"],r["hi_mm"]
            if c["basis"]=="chord":
                if i in (0,len(a)-1):lo=hi=0. # exact self subtraction
                else:
                    lo=low-((1-t)*left["hi_mm"]+t*right["hi_mm"])
                    hi=high-((1-t)*left["lo_mm"]+t*right["lo_mm"])
            else:lo,hi=low,high
            if not isfinite(lo) or not isfinite(hi):raise ValueError("Non-finite computed displacement.")
            rr.append(dict(**r,review_lo_mm=lo,review_hi_mm=hi,t=t))
        low=min(rr,key=lambda r:r["review_lo_mm"]);high=max(rr,key=lambda r:r["review_hi_mm"])
        down=max(0.,-low["review_lo_mm"]);up=max(0.,high["review_hi_mm"])
        use=max(down,up) if c["direction"]=="absolute" else down
        results.append(dict(role=s["role"],case=s["case"],filename=s["filename"],sheet=s["sheet"],sha256=s["sha256"],reference=s["reference"],mode=s["mapping"]["mode"],headers=s["headers"],mapping=s["mapping"],rows=rr,raw_stations=len(s["records"]),gap_m=worst_gap,left=left,right=right,down_mm=down,up_mm=up,governing_down=low,governing_up=high,demand_mm=use,dc=use/limit if s["role"]=="live" else None))
        results[-1]["numeric_audit"]=displacement_audit(a,results[-1],c,limit)
    if not REQUIRED<=roles:raise ValueError("Transfer, final service total and incremental live load + impact are required. Final sustained camber is optional.")
    live=max((r for r in results if r["role"]=="live"),key=lambda r:r["dc"])
    status="EXCEEDS ENTERED LL LIMIT — REVIEW" if live["dc"]>1 else "WITHIN ENTERED LL LIMIT — SAMPLED REVIEW ONLY"
    return dict(policy=POLICY,config=deepcopy(c),results=results,stage_comparisons=stage_comparisons(results,c),numeric_audit={"sample_checks":sum(z["numeric_audit"]["sample_checks"] for z in results),"corner_checks":sum(z["numeric_audit"]["corner_checks"] for z in results),"max_abs_error_mm":max(z["numeric_audit"]["max_abs_error_mm"] for z in results)},limit_mm=limit,governing_dc=live["dc"],governing_case=live["case"],status=status,limitations=LIMITATIONS,permanent_available="permanent" in roles)

def save(p,c):
    r=evaluate(p,c)
    rec=dict(policy=POLICY,config=deepcopy(c),context=context(p),source_fingerprint=digest(_sources(p)))
    rec["fingerprint"]=digest(rec)
    p["deflection_review"]=rec
    return r

def confirmed_basis(p):
    """Fingerprint gate only; does not evaluate the saved configuration."""
    rec=p.get("deflection_review")
    if not rec:return None,'NOT EVALUATED — import and confirm displacement data'
    try:
        if rec["policy"]!=POLICY or rec["fingerprint"]!=digest({k:v for k,v in rec.items() if k!="fingerprint"}) or rec["context"]!=context(p) or rec["source_fingerprint"]!=digest(_sources(p)):
            return None,'STALE — project or displacement source changed'
        return rec["fingerprint"],"CONFIRMED BASIS"
    except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError,IndexError):return None,'INVALID — reimport and confirm displacement data'


def current(p):
    token,state=confirmed_basis(p)
    if token is None:return None,state
    try:
        rec=p.get("deflection_review")
        r=evaluate(p,rec["config"])
        return r,r["status"]
    except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError,IndexError):return None,'INVALID — reimport and confirm displacement data'
