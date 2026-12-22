"""Read-only audit of four CSI Tendon Response Form Excel exports.

Exports have no unit, tendon, case, or model identifier. Require explicit user
mapping; do not use the results as an authenticated FEA source or system factor.
Retain the left/right force values at repeated distances for integration.
"""
from io import BytesIO
from hashlib import sha256
import math
import numpy as np
from openpyxl import load_workbook

ROLES = ("PT", "DEAD", "SDL", "FINAL_PT")
HEADERS = ("Distance", "Prior to Seating", "After Seating", "After Other Losses", "Response at Step 1")
MAX_ROWS = 100_000


def tendon_arc_length(tendon):
    """Geometric chord length from the adopted straight-segment profiles."""
    v, h = tendon["vertical_profile"], tendon["horizontal_profile"]
    for p in (v,h):
        x = [float(r["x_m"]) for r in p]
        if len(x) < 2 or x[0] != 0 or any(b <= a for a,b in zip(x,x[1:])):
            raise ValueError("Invalid adopted profile stations.")
        if any("linear" not in str(r.get("seg_type","")).lower() for r in p[1:]):
            raise ValueError("Only linear adopted tendon profiles are supported.")
    if not math.isclose(float(v[-1]["x_m"]),float(h[-1]["x_m"]),abs_tol=1e-6):
        raise ValueError("Adopted vertical and horizontal profile extents differ.")
    x = np.array(sorted({float(r["x_m"]) for r in v+h}))
    y = np.interp(x,[r["x_m"] for r in h],[r["horiz_off_m"] for r in h])
    z = np.interp(x,[r["x_m"] for r in v],[r["dp_top_m"] for r in v])
    if not np.isfinite(np.column_stack((x,y,z))).all():
        raise ValueError("Invalid profile geometry.")
    return float(np.linalg.norm(np.column_stack((np.diff(x),np.diff(y),np.diff(z))),axis=1).sum())


def read_response(data):
    try:
        book = load_workbook(BytesIO(data),read_only=True,data_only=True)
    except Exception as exc:
        raise ValueError("Could not read Excel Tendon Response export.") from exc
    try:
        if "Tendon Losses" not in book.sheetnames:
            raise ValueError("Expected worksheet 'Tendon Losses'.")
        sheet = book["Tendon Losses"]
        if sheet.max_row and sheet.max_row > MAX_ROWS+1:
            raise ValueError("Tendon Response export exceeds row limit.")
        rows = sheet.values
        header = next(rows,())
        if tuple(header[:5]) != HEADERS or any(v is not None for v in header[5:]):
            raise ValueError("Unexpected Tendon Response headers; export Force, not Stress or Bridge Object Forces.")
        out=[]
        for row in rows:
            if all(v is None for v in row):
                continue
            valid=lambda v:isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
            if len(out) >= MAX_ROWS or len(row)<5 or any(v is not None for v in row[5:]) or not valid(row[0]) or not valid(row[4]) or (not all(valid(v) for v in row[1:4]) and not all(v is None for v in row[1:4])):
                raise ValueError("Non-numeric, unexpected or excessive response rows.")
            out.append([float(v) if v is not None else np.nan for v in row[:5]])
        a=np.asarray(out,dtype=float)
        if a.ndim!=2 or len(a)<2 or a.shape[1]!=5:
            raise ValueError("At least two valid response rows are needed.")
        d=a[:,0]
        if abs(d[0])>1e-6 or d[-1]<=0 or np.any(np.diff(d)<0):
            raise ValueError("Response distances must start at zero and be nondecreasing; preserve original row order.")
        if not np.isfinite(a[[0,-1],1:4]).all() or np.any(a[:,1:4]<=0):
            raise ValueError("Initial force curves must be positive tension.")
        _, counts=np.unique(d,return_counts=True)
        if np.any(counts>2):
            raise ValueError("More than two entries at a distance: unsupported export format.")
        return a
    finally:
        book.close()


def integrate(d,force):
    return float(np.sum(np.diff(d)*(force[:-1]+force[1:])/2)/(d[-1]-d[0]))


def audit_response(files, tendon, factor, *, confirmed=False, dc_factor=1., sdl_factor=1.):
    """files: role -> (filename, bytes). Diagnostic only, never modifies project."""
    if confirmed is not True:
        raise ValueError("Confirm the units, same tendon/model, exact case mapping and signed load factors.")
    if set(files)!=set(ROLES):
        raise ValueError("Supply all four role-specific workbooks.")
    if any(not math.isfinite(float(v)) for v in (factor,dc_factor,sdl_factor)) or not 0<float(factor)<=1 or min(dc_factor,sdl_factor)<0:
        raise ValueError("Invalid trial factor or permanent case factors.")
    pj,area=float(tendon["force_imported_kN"]),float(tendon["area_mm2"])
    if not all(math.isfinite(v) and v>0 for v in (pj,area)):
        raise ValueError("Missing adopted jack force or tendon area.")
    data={r:read_response(files[r][1]) for r in ROLES}
    a=data["PT"]
    for role,b in data.items():
        if a.shape!=b.shape or not np.allclose(a[:,:4],b[:,:4],rtol=0,atol=1e-6,equal_nan=True):
            raise ValueError(f"{role}: distances/initial loss curves do not match PT; do not average or reorder duplicate rows.")
    d=a[:,0]
    length=tendon_arc_length(tendon)
    if abs(d[-1]-length) > max(.005,1e-5*length):
        raise ValueError(f"Response length {d[-1]:.4f} m differs from adopted tendon arc {length:.4f} m.")
    # Adopted one-end stressing only; reconcile jack input with the correct end.
    jack=str(tendon.get("jack_from","")).lower().strip()
    if jack not in ("start","end"):
        raise ValueError("This audit supports one-end jacking only.")
    if not math.isclose(a[0 if jack=="start" else -1,1],pj,rel_tol=1e-5,abs_tol=.001):
        raise ValueError("Prior-to-seating force at jack end does not match imported Pj. Check tendon and force units.")
    pt,dc,sdl,final=(data[r][:,4] for r in ROLES)
    if np.any(pt<=0) or np.any(final<=0):
        raise ValueError("PT-only and final PT response must be tension positive.")
    residual=final-float(factor)*pt
    max_error=float(np.max(np.abs(residual)))
    # Four-decimal rounding from both independent exports; allow 0.001 kN.
    factor_ok=bool(max_error<=.001)
    permanent=dc*float(dc_factor)+sdl*float(sdl_factor)
    actual=final+permanent
    if np.any(actual<=0):
        raise ValueError("Computed permanent-state tendon is nonpositive: outside review scope.")
    def mean(z):
        valid=np.isfinite(z)
        return integrate(d[valid],z[valid])
    mean_final=mean(actual)
    columns={"Distance (m)":d, "Prior to Seating (kN)":a[:,1],
             "After Seating (kN)":a[:,2],"After Other Losses (kN)":a[:,3],
             "PT-only (kN)":pt,"DEAD (kN)":dc,"SDL (kN)":sdl,
             "Scaled PT observed (kN)":final,"Permanent-state total (kN)":actual,
             "Scale residual (kN)":residual}
    return {"rows":[{k:float(v[i]) if np.isfinite(v[i]) else None for k,v in columns.items()} for i in range(len(d))],
            "sources":[{"Role":r,"Filename":str(files[r][0]),"SHA-256":sha256(files[r][1]).hexdigest()} for r in ROLES],
            "length_m":float(d[-1]),"arc_expected_m":length,"row_count":len(d),"stations":len(set(d)),"response_only_rows":int(np.sum(~np.isfinite(a[:,1]))),
            "pj_kn":pj,"area_mm2":area,"prior_kn":mean(a[:,1]),"seated_kn":mean(a[:,2]),
            "other_kn":mean(a[:,3]),"pt_kn":mean(pt),"dc_kn":mean(dc),"sdl_kn":mean(sdl),
            "permanent_kn":mean(permanent),"unscaled_kn":mean(pt+permanent),"scaled_kn":mean(final),
            "final_kn":mean_final,"loss_pct":100*(1-mean_final/pj),"fpe_mpa":mean_final*1000/area,
            "min_final_kn":float(np.min(actual)),"max_final_kn":float(np.max(actual)),
            "factor":float(factor),"observed_factor":mean(final)/mean(pt),"max_error_kn":max_error,
            "factor_ok":factor_ok,"review_only":True}
