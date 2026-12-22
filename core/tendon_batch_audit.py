"""Read-only ZIP audit of original CSI Tendon Response sheets.

The export doesn't embed case/line object IDs or units: exact filename mapping
is an engineer-attested convention, not authenticated analysis provenance.
Mirroring fills a missing side only after explicit confirmation and independent
checks of the adopted geometry, jacking schedule, material, Pj and Aps.
"""
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZipFile, BadZipFile
from hashlib import sha256
import math
import numpy as np
from core.tendon_response_audit import audit_response, ROLES

DEFAULT_PREFIXES = {"PT":"PS_Box_Total_Prim+Sec","DEAD":"DEAD","SDL":"SDL","FINAL_PT":"PS_Box Total_at 27000"}
MAX_ZIP_FILES=512
MAX_ZIP_BYTES=100_000_000
MAX_MEMBER_BYTES=10_000_000

def _matching_name(name):
    base, sep, side = name.rpartition("-")
    return base+"-"+("R" if side=="L" else "L") if sep and base and side in ("L","R") else None

def _mirror_geometry(left, right):
    for field in ("bridge_obj","material","load_name","pre_type","jack_from"):
        if not left.get(field) or left.get(field)!=right.get(field):
            raise ValueError(f"Mirrored pair differs or lacks {field}.")
    for field in ("area_mm2","force_imported_kN"):
        if not math.isclose(float(left[field]),float(right[field]),rel_tol=1e-8,abs_tol=1e-7):
            raise ValueError(f"Mirrored pair differs in {field}.")
    for field,value,sign in (("vertical_profile","dp_top_m",1),("horizontal_profile","horiz_off_m",-1)):
        v,h=left[field],right[field]
        if len(v)<2 or len(h)<2:
            raise ValueError("Missing mirrored profiles.")
        x=np.asarray([p["x_m"] for p in v],dtype=float)
        y=np.asarray([p["x_m"] for p in h],dtype=float)
        if any("linear" not in str(p.get("seg_type","")).lower() for p in v[1:]+h[1:]):
            raise ValueError("Only straight-segment mirror profiles are supported.")
        if not (np.isfinite(x).all() and np.isfinite(y).all() and np.all(np.diff(x)>0) and np.all(np.diff(y)>0)
                and abs(x[0]-y[0])<=1e-6 and abs(x[-1]-y[-1])<=1e-6):
            raise ValueError("Mirrored profile domains differ.")
        stations=np.union1d(x,y)
        a=np.interp(stations,x,[p[value] for p in v])
        b=np.interp(stations,y,[p[value] for p in h])
        if not np.allclose(a,sign*b,rtol=0,atol=1e-6):
            raise ValueError(f"Mirror geometry mismatch: {field}.")

def audit_batch_zip(data, model, result, factor, *, confirmed=False, mirror_confirmed=False,
                    prefixes=None, dc_factor=1., sdl_factor=1.):
    if confirmed is not True:
        raise ValueError("Confirm the filename-to-case mapping, force units, model run and sustained load factors.")
    prefixes=dict(DEFAULT_PREFIXES if prefixes is None else prefixes)
    if set(prefixes)!=set(ROLES) or any(not isinstance(v,str) or not v.strip() or any(c in v for c in "/\\") for v in prefixes.values()):
        raise ValueError("Specify four valid exact case filename prefixes.")
    if len(set(v.casefold() for v in prefixes.values()))!=len(ROLES):
        raise ValueError("Case filename prefixes must be distinct.")
    tendons={t["tendon"]:t for t in model["tendons"]}
    targets={t["Tendon"]:t for t in result["tendons"]}
    if not tendons or len(tendons)!=len(model["tendons"]) or len(targets)!=len(result["tendons"]) or set(tendons)!=set(targets):
        raise ValueError("Current loss targets must cover all unique adopted tendons.")
    for name,t in tendons.items():
        row=targets[name]
        for field,a,b in (("Pj",row["Pj (kN)"],t["force_imported_kN"]),("Aps",row["Aps (mm²)"],t["area_mm2"])):
            if not math.isclose(float(a),float(b),rel_tol=1e-8,abs_tol=1e-6):
                raise ValueError(f"{name}: current {field} does not match adopted source.")
        if not math.isfinite(float(row["Pe (kN)"])) or float(row["Pe (kN)"])<=0:
            raise ValueError(f"{name}: invalid final target.")
    name_map={}
    for role in ROLES:
        for name in tendons:
            key=f"{prefixes[role]}_{name}.xlsx".casefold()
            if key in name_map:raise ValueError("Ambiguous filename mapping.")
            name_map[key]=(name,role)
    found={}
    if len(data)>MAX_ZIP_BYTES:
        raise ValueError("ZIP exceeds audit size limit.")
    try:
        with ZipFile(BytesIO(data)) as zipf:
            infos=[i for i in zipf.infolist() if not i.is_dir()]
            if len(infos)>MAX_ZIP_FILES or sum(i.file_size for i in infos)>MAX_ZIP_BYTES:
                raise ValueError("Archive contains too many or too large members.")
            for i in infos:
                path=PurePosixPath(i.filename.replace("\\","/"))
                if path.is_absolute() or ".." in path.parts or i.file_size>MAX_MEMBER_BYTES:
                    raise ValueError("Unsafe or oversized archive member.")
                # Ignore only conventional OS metadata, not unrecognized response workbooks.
                if path.name in (".DS_Store","Thumbs.db") or "__MACOSX" in path.parts:
                    continue
                match=name_map.get(path.name.casefold())
                if not match:
                    raise ValueError(f"Unrecognized archive filename: {path.name}. Use <case prefix>_<adopted tendon>.xlsx.")
                name,role=match
                files=found.setdefault(name,{})
                if role in files:
                    raise ValueError(f"Duplicate {name}/{role} in archive.")
                files[role]=(i.filename,zipf.read(i))
    except (BadZipFile,RuntimeError,OSError,NotImplementedError) as exc:
        raise ValueError("Cannot read response ZIP.") from exc
    if not found:
        raise ValueError("No matching response workbooks.")
    audit={}
    for name,files in found.items():
        if set(files)!=set(ROLES):
            missing=", ".join(sorted(set(ROLES)-set(files)))
            raise ValueError(f"{name}: missing {missing}; do not mirror partial data.")
        try:
            audit[name]=audit_response(files,tendons[name],factor,confirmed=True,dc_factor=dc_factor,sdl_factor=sdl_factor)
        except ValueError as exc:
            raise ValueError(f"{name}: {exc}") from exc
    direct=set(audit); source={name:name for name in direct}
    for name in tendons:
        if name in direct:continue
        if mirror_confirmed is not True:
            raise ValueError(f"{name}: missing direct results; explicitly confirm symmetry or supply its four workbooks.")
        pair=_matching_name(name)
        if pair not in direct:
            raise ValueError(f"{name}: no direct mirror counterpart.")
        try:
            _mirror_geometry(tendons[name],tendons[pair])
            if targets[name]["Jack stage"]!=targets[pair]["Jack stage"]:
                raise ValueError("Mirrored tendons are not in the same jacking stage.")
        except (ValueError,KeyError,TypeError) as exc:
            raise ValueError(f"{name}/{pair}: mirror gate rejected: {exc}") from exc
        audit[name]=audit[pair]
        source[name]=pair
    # Aggregate only after every adopted tendon is represented. The same mean
    # force contributes once per physical tendon; do not multiply Pj by arc length.
    rows=[]
    for name in tendons:
        a=audit[name]; target=float(targets[name]["Pe (kN)"])
        jumps=[(abs(b["PT-only (kN)"]-v["PT-only (kN)"]),v["Distance (m)"])
               for v,b in zip(a["rows"],a["rows"][1:]) if b["Distance (m)"]==v["Distance (m)"]]
        jump, pos=max(jumps,default=(0.,None))
        rows.append({"Tendon":name,"Source":"DIRECT EXPORT" if name in direct else f"MIRROR OF {source[name]}",
                     "Pj (kN)":a["pj_kn"],"Aps (mm²)":a["area_mm2"],"Arc (m)":a["length_m"],
                     "Prior to seating (kN)":a["prior_kn"],"After seating (kN)":a["seated_kn"],"After other losses (kN)":a["other_kn"],
                     "PT at 1 (kN)":a["pt_kn"],"DEAD mean (kN)":a["dc_kn"],"SDL mean (kN)":a["sdl_kn"],
                     "Signed permanent increment (kN)":a["permanent_kn"],"Unscaled permanent Pe (kN)":a["unscaled_kn"],
                     "Scaled PT mean (kN)":a["scaled_kn"],"CSI final Pe (kN)":a["final_kn"],"App target Pe (kN)":target,
                     "CSI minus target (%)":100*(a["final_kn"]/target-1),"CSI loss (%)":a["loss_pct"],
                     "Required ratio (diagnostic)":(target-a["permanent_kn"])/a["pt_kn"],
                     "Largest same-distance PT jump (kN)":jump,"Jump arc distance (m)":pos,
                     "Scale residual max (kN)":a["max_error_kn"],"Factor arithmetic OK":a["factor_ok"]})
    # Compare the nominal load-pattern curves separately from the solved
    # tendon element response. The after-other-to-response difference is
    # deliberately NOT labelled pure elastic shortening.
    fields=("friction (MPa)","anchorage (MPa)","Jacking ES (MPa)")
    initial_ledger=None
    if all(all(k in targets[name] for k in fields) for name in tendons):
        for row in rows:
            name=row["Tendon"]; a=audit[name]; t=targets[name]; area=float(a["area_mm2"])/1000
            app_f=float(t[fields[0]])*area; app_a=float(t[fields[1]])*area; app_es=float(t[fields[2]])*area
            row.update({
                "App friction loss (kN)":app_f,"CSI curve friction loss (kN)":a["pj_kn"]-a["prior_kn"],
                "App seating loss (kN)":app_a,"CSI curve seating loss (kN)":a["prior_kn"]-a["seated_kn"],
                "CSI other curve loss (kN)":a["seated_kn"]-a["other_kn"],
                "App jacking ES loss (kN)":app_es,
                "CSI pattern-to-solved response gap (kN)":a["other_kn"]-a["pt_kn"],
                "App PT-only initial force (kN)":a["pj_kn"]-app_f-app_a-app_es,
                "CSI PT-only initial force (kN)":a["pt_kn"]})
        keys=("App friction loss (kN)","CSI curve friction loss (kN)","App seating loss (kN)","CSI curve seating loss (kN)",
              "CSI other curve loss (kN)","App jacking ES loss (kN)","CSI pattern-to-solved response gap (kN)",
              "App PT-only initial force (kN)","CSI PT-only initial force (kN)")
        initial_ledger={k:sum(row[k] for row in rows) for k in keys}
        initial_ledger["CSI minus app PT-only (kN)"]=initial_ledger["CSI PT-only initial force (kN)"]-initial_ledger["App PT-only initial force (kN)"]
        if initial_ledger["App PT-only initial force (kN)"]<=0:raise ValueError("Invalid app initial PT baseline.")
        initial_ledger["CSI minus app PT-only (%)"]=100*initial_ledger["CSI minus app PT-only (kN)"]/initial_ledger["App PT-only initial force (kN)"]
        if not all(math.isfinite(v) for v in initial_ledger.values()):raise ValueError("Invalid initial force reconciliation.")
    totals={k:sum(a[k] for a in audit.values()) for k in ("pj_kn","area_mm2","prior_kn","seated_kn","other_kn","pt_kn","dc_kn","sdl_kn","permanent_kn","unscaled_kn","scaled_kn","final_kn")}
    target=sum(float(t["Pe (kN)"]) for t in targets.values())
    if not math.isclose(target,float(result["pe_kn"]),rel_tol=1e-8,abs_tol=1e-6):
        raise ValueError("Per-tendon final targets do not reconcile with app system target.")
    ok=all(a["factor_ok"] for a in audit.values())
    ratio=(target-totals["permanent_kn"])/totals["pt_kn"]
    reducible=ok and math.isfinite(ratio) and 0<ratio<=1
    if not ok:status="SCALE MISMATCH — REVIEW"
    elif not reducible:status="NO VALID REDUCTION FACTOR — REVIEW"
    else:status="REVIEW ONLY — MATCHING RATIO"
    return {"rows":rows,"profiles":{name:{"source":source[name],"rows":audit[name]["rows"]} for name in tendons},"direct":len(direct),"mirrored":len(tendons)-len(direct),"expected":len(tendons),
            "sources":[{"Tendon":name,**s} for name in sorted(direct) for s in audit[name]["sources"]],
            "archive_sha256":sha256(data).hexdigest(),"factor":float(factor),"factor_ok":ok,
            "max_error_kn":max(a["max_error_kn"] for a in audit.values()),"totals":totals,"target_kn":target,
            "required_ratio":ratio if ok else None,"valid_reduction":reducible,"status":status,
            "loss_pct":100*(1-totals["final_kn"]/totals["pj_kn"]),"fpe_mpa":totals["final_kn"]*1000/totals["area_mm2"],
            "unscaled_loss_pct":100*(1-totals["unscaled_kn"]/totals["pj_kn"]),
            "target_gap_kn":target-totals["unscaled_kn"],"initial_ledger":initial_ledger,"review_only":True}
