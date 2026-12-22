from io import BytesIO
from copy import deepcopy
from zipfile import ZipFile
import pytest
from openpyxl import Workbook
from core.tendon_response_audit import HEADERS,ROLES
from core.tendon_batch_audit import audit_batch_zip,DEFAULT_PREFIXES

def workbook(f):
    wb=Workbook();ws=wb.active;ws.title="Tendon Losses";ws.append(HEADERS)
    for x,p,s,z in [(0,100,98,f[0]),(1,99,97,f[0]),(1,99,97,f[1]),(2,98,96,f[1])]:
        ws.append([x,p,s,s,z])
    buf=BytesIO();wb.save(buf);return buf.getvalue()

def setup(target=90.):
    t={"tendon":"T1-L","bridge_obj":"B","material":"steel","load_name":"PT","pre_type":"Post Tension",
       "force_imported_kN":100.,"area_mm2":100.,"jack_from":"Start",
       "vertical_profile":[{"x_m":0.,"dp_top_m":0.},{"x_m":2.,"dp_top_m":0.,"seg_type":"Linear"}],
       "horizontal_profile":[{"x_m":0.,"horiz_off_m":1.},{"x_m":2.,"horiz_off_m":1.,"seg_type":"Linear"}]}
    right=deepcopy(t);right["tendon"]="T1-R"
    for p in right["horizontal_profile"]:p["horiz_off_m"]=-1.
    model={"tendons":[t,right]}
    result={"pe_kn":2*target,"tendons":[{"Tendon":n,"Jack stage":1,"Pj (kN)":100.,
             "Aps (mm²)":100.,"Pe (kN)":target} for n in ("T1-L","T1-R")]}
    return model,result

def archive(names=("T1-L",), *, omitted=None, extra=None):
    b=BytesIO()
    with ZipFile(b,"w") as z:
        for name in names:
            for role,f in zip(ROLES,[(80,90),(2,4),(-1,1),(72,81)]):
                if (name,role)!=omitted:
                    z.writestr(f"folder/{DEFAULT_PREFIXES[role]}_{name}.xlsx",workbook(f))
        if extra:z.writestr(extra,workbook((80,90)))
    return b.getvalue()

def test_mirror_no_valid_reduction():
    m,r=setup()
    a=audit_batch_zip(archive(),m,r,.9,confirmed=True,mirror_confirmed=True)
    assert a["direct"]==1 and a["mirrored"]==1
    assert a["totals"]["final_kn"]==pytest.approx(159)
    assert a["totals"]["unscaled_kn"]==176
    assert a["required_ratio"]==pytest.approx(87/85)
    assert not a["valid_reduction"] and a["factor_ok"]
    assert "NO VALID REDUCTION" in a["status"]
    assert a["rows"][1]["Source"]=="MIRROR OF T1-L"
    assert a["rows"][0]["Largest same-distance PT jump (kN)"]==10
    assert a["review_only"]

def test_actual_all_direct_and_valid_ratio():
    m,r=setup(83)
    a=audit_batch_zip(archive(("T1-L","T1-R")),m,r,.9,confirmed=True)
    assert a["direct"]==2 and a["mirrored"]==0
    assert a["required_ratio"]==pytest.approx(80/85)
    assert a["valid_reduction"]

def test_mirror_requires_confirmation():
    m,r=setup()
    with pytest.raises(ValueError,match="explicitly confirm symmetry"):
        audit_batch_zip(archive(),m,r,.9,confirmed=True)

def test_mirror_geometry_or_order_rejected():
    m,r=setup()
    m["tendons"][1]["horizontal_profile"][1]["horiz_off_m"]=-2
    with pytest.raises(ValueError,match="geometry mismatch"):
        audit_batch_zip(archive(),m,r,.9,confirmed=True,mirror_confirmed=True)
    m,r=setup();r["tendons"][1]["Jack stage"]=2
    with pytest.raises(ValueError,match="same jacking stage"):
        audit_batch_zip(archive(),m,r,.9,confirmed=True,mirror_confirmed=True)

def test_partial_real_data_never_overwritten_with_mirror():
    m,r=setup()
    with pytest.raises(ValueError,match="missing SDL"):
        audit_batch_zip(archive(("T1-L","T1-R"),omitted=("T1-R","SDL")),m,r,.9,confirmed=True,mirror_confirmed=True)

def test_scale_mismatch_suppresses_matching_ratio():
    m,r=setup(83)
    a=audit_batch_zip(archive(),m,r,.8,confirmed=True,mirror_confirmed=True)
    assert a["required_ratio"] is None and not a["valid_reduction"] and not a["factor_ok"]

def test_archive_reject_ambiguous_or_unknown_names():
    m,r=setup()
    with pytest.raises(ValueError,match="Duplicate"):
        audit_batch_zip(archive(extra="another/DEAD_T1-L.xlsx"),m,r,.9,confirmed=True,mirror_confirmed=True)
    with pytest.raises(ValueError,match="Unrecognized"):
        audit_batch_zip(archive(extra="unknown.xlsx"),m,r,.9,confirmed=True,mirror_confirmed=True)


def test_initial_ledger_distinguishes_curve_and_solved_response():
    m,r=setup()
    for t in r["tendons"]:
        t.update({"friction (MPa)":10.,"anchorage (MPa)":20.,"Jacking ES (MPa)":30.})
    a=audit_batch_zip(archive(),m,r,.9,confirmed=True,mirror_confirmed=True)
    l=a["initial_ledger"]
    assert l["App friction loss (kN)"]==pytest.approx(2)
    assert l["CSI curve friction loss (kN)"]==pytest.approx(2)
    assert l["App seating loss (kN)"]==pytest.approx(4)
    assert l["CSI curve seating loss (kN)"]==pytest.approx(4)
    assert l["CSI other curve loss (kN)"]==0
    assert l["App jacking ES loss (kN)"]==pytest.approx(6)
    assert l["CSI pattern-to-solved response gap (kN)"]==pytest.approx(24)
    assert l["App PT-only initial force (kN)"]==pytest.approx(188)
    assert l["CSI PT-only initial force (kN)"]==pytest.approx(170)
