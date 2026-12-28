"""Independent-extrema typical joint demand screen. Explicit dry-joint legacy benchmark; not LRFD 2020 acceptance."""
from copy import deepcopy
from hashlib import sha256
from math import cos, radians, isfinite
import json

from core.dxf_geometry_review import current_record
from core.fea_results import stage_integrity_gates
from core.joint_contact import contact_screen
from core.uls_source_roles import validate_concrete_uls_role
from core.shear_torsion_audit import joint_demand_audit, resistance_audit, equal

VERSION = 4
LIMITATIONS = [
    "AASHTO LRFD 2020 Art. 5.12.5.4.2 and commentary require epoxied match-cast joints or cast-in-place closure joints; dry joints were removed from LRFD in 2003. A dry joint requires a separately approved project basis.",
    "Independent absolute maxima may be at different stations or load cases. Their sum bounds the stated web-action model only if the reviewed load, geometry and distribution bounds cover every typical joint.",
    "Each web is screened for either torque direction; the two web envelopes are not simultaneous. No equal load sharing among individual keys is assumed. No global vertical shear credit is taken for slab keys.",
    "Gross-section elastic stress screening is not a nonlinear contact/opening, slip, individual key, flange, local deviator/anchorage, closure, construction-stage, fatigue or member shear-torsion interaction verification. Review these separately.",
    "A factored web resistance must be externally substantiated for the actual joint type, group geometry, minimum concurrent contact compression, shear directions and all included actions. A demand/resistance screen is not final design acceptance.",
]

def digest(v):
    return sha256(json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()).hexdigest()

def source(project, choice):
    if choice == "dedicated":
        return project.get("joint_uls_source",{})
    if choice == "shared_secondary":
        from core.shared_uls import derive
        return derive(project)
    if choice == "existing":
        return project.get("fea_results",{}).get("stage_imports",{}).get("uls",{})
    return {}

def context(project, choice):
    return digest({
        "project":project.get("project",{}),
        "materials":project.get("materials",{}),
        "section":project.get("section",{}),
        "prestress":project.get("prestress",{}),
        "loads":project.get("loads",{}),
        "load_components":project.get("load_components",{}),
        "criteria":project.get("criteria",{}), "bridge_model":project.get("bridge_model",{}),
        "tendon_layout":project.get("tendon_layout",{}),
        "fea":project.get("fea_results",{}),
        "key_review":project.get("dxf_geometry_reviews",{}).get("shear_keys"),
        "source":source(project,choice),
    })

def source_extrema(project, choice):
    p=project["project"]; src=source(project,choice)
    if src.get("stage")!="uls": raise ValueError("Import a validated ULS Bridge Object Forces workbook.")
    span=float(p["span_m"])
    gates=stage_integrity_gates(src,p["bridge_object"],span_m=span)
    bad=[g["Gate"] for g in gates if g["Gate severity"]=="BLOCKING" and g["Status"]!="READY"]
    if bad: raise ValueError("ULS source blocked: "+", ".join(bad))
    rec=src["records"]
    if set(src["bridge_objects"])!={p["bridge_object"]} or any(r["BridgeObj"]!=p["bridge_object"] for r in rec):
        raise ValueError("Active bridge object mismatch.")
    units=src["units"]
    if str(units.get("V3","")).upper()!="KN": raise ValueError("V3 (kN) is required; missing lateral shear is not treated as zero.")
    for r in rec:
        if not all(isfinite(float(r[k])) for k in ("V2","V3","T")): raise ValueError("Invalid force value.")
    by_case={}
    for r in rec: by_case.setdefault(r["OutputCase"],set()).add(r["StepType"])
    if any(v not in ({""},{"Max","Min"}) for v in by_case.values()):
        raise ValueError("Incomplete Max/Min envelope.")
    out={}
    for k in ("V2","V3","T"):
        r=max(rec,key=lambda r:abs(float(r[k])))
        out[k]={"absolute":abs(float(r[k])),"signed":float(r[k]),"case":r["OutputCase"],
                "step":r["StepType"] or "Single","cut":int(r["SectCutNum"]),"x_m":float(r["Distance"]),
                "side":r["LocType"],"row":int(r["SourceRow"])}
    return {"components":out,"filename":src["filename"],"sha256":src["sha256"],
            "extent_m":[min(float(r["Distance"]) for r in rec),max(float(r["Distance"]) for r in rec)],
            "rows":len(rec),"cases":len(by_case),"cuts":len({r["SectCutNum"] for r in rec}),
            **({"route":choice,"derived_fingerprint":src["derived_fingerprint"],"force_basis":src["force_basis"],"primary_actions":src["primary_actions"]} if choice=="shared_secondary" else {})}

def number(c,k,low,high=None,strict=False):
    x=float(c[k])
    if not isfinite(x) or x<low or (strict and x==low) or (high is not None and x>high):
        raise ValueError(f"Invalid {k}: review the physical bound.")
    return x

def geometry_reconciliation(project,review):
    """CAD bounding dimensions versus stored polygon extent, not design equivalence."""
    sec=project["section"]
    dims={"cad_width_mm":float(review["width_mm"]),"cad_depth_mm":float(review["depth_mm"]),
          "section_width_mm":1000*float(sec["B_m"]),"section_depth_mm":1000*float(sec["D_m"])}
    if any(not isfinite(v) or v<=0 for v in dims.values()):
        raise ValueError("Invalid CAD or adopted section size.")
    dims["width_difference_mm"]=dims["cad_width_mm"]-dims["section_width_mm"]
    dims["depth_difference_mm"]=dims["cad_depth_mm"]-dims["section_depth_mm"]
    # 1 mm is a review trigger, not a structural acceptance tolerance.
    dims["review_required"]=max(abs(dims["width_difference_mm"]),abs(dims["depth_difference_mm"]))>1.
    return dims


def calculate(project,c):
    validate_concrete_uls_role(project,c["source"])
    ex=source_extrema(project,c["source"])
    if not c.get("source_confirmed") or not str(c.get("run_reference","")).strip():
        raise ValueError("Confirm concrete-only ULS source, final prestress, all relevant factored combinations and cut coverage.")
    if not c.get("bounds_confirmed") or not str(c.get("bound_reference","")).strip():
        raise ValueError("Confirm identical typical joints and conservative geometry/distribution bounds with a reference.")
    keys,status=current_record(project,"shear_keys")
    if not keys or keys["role"]!="actual" or not keys["adopted_geometry"]:
        raise ValueError("Adopt the actual shear-key DXF geometry in 7.6 first (including matching concrete strength).")
    if c.get("joint_type") not in ("match-cast epoxy","match-cast dry"):
        raise ValueError("Confirm match-cast dry or epoxy typical joints.")
    r=keys["review"]
    reconciliation=geometry_reconciliation(project,r)
    w=next(v for v in r["summary"] if v["type"]=="C")
    if min(w["left"],w["right"])<=0 or w["left"]+w["right"]!=w["total"]:
        raise ValueError("Both web key counts must be resolved.")
    ao=number(c,"ao_min_m2",0,(r["width_mm"]*r["depth_mm"])/1e6,True)
    ll=number(c,"web_length_max_m",0,None,True)
    theta=number(c,"theta_max_deg",0,89)
    g=number(c,"g2",.5,1)
    g3=number(c,"g3",0)
    v=ex["components"]
    f2=g*v["V2"]["absolute"]/cos(radians(theta))
    qt=v["T"]["absolute"]/(2*ao)
    ft=qt*ll
    f3=g3*v["V3"]["absolute"]
    demand=f2+ft+f3
    if not all(isfinite(i) for i in (demand,qt)): raise ValueError("Nonfinite calculated demand.")
    numeric_audit=joint_demand_audit(source(project,c["source"])["records"],c,ex,demand)
    resistance=None
    contact=None
    service=None
    transfer=None
    result_status="DEMAND ONLY — RESISTANCE NOT ESTABLISHED"
    route=c.get("contact_mode","none")
    if route not in ("none","elastic_uls","external_verified"):
        raise ValueError("Select a recognized joint contact route.")
    if route=="elastic_uls":
        if c["source"]=="shared_secondary" and c.get("contact_m3_sign")!=-1:
            raise ValueError("Shared ULS primary moment assumes positive M3 compresses top; reconcile signs or use the dedicated route.")
        contact=contact_screen(project,source(project,c["source"]),"uls",c)
    if c.get("review_transfer_contact") is True:
        transfer=contact_screen(project,project.get("fea_results",{}).get("stage_imports",{}).get("transfer",{}),"transfer",c)
    if c.get("review_service_contact") is True:
        service=contact_screen(project,project.get("fea_results",{}).get("stage_imports",{}).get("service",{}),"service",c)
    if c.get("resistance_mode") not in ("none","external","legacy_dry"):
        raise ValueError("Unknown resistance comparison mode.")
    if c["resistance_mode"]=="legacy_dry" and c["joint_type"]!="match-cast dry":
        raise ValueError("Legacy dry-joint equation cannot be used for epoxy.")
    if c.get("resistance_mode") in ("external","legacy_dry"):
        if reconciliation["review_required"] and not str(c.get("geometry_reconciliation_reference","")).strip():
            raise ValueError("CAD / adopted section dimension difference: confirm reference datum and applicable joint geometry before comparing resistance.")
        if not c.get("contact_confirmed") or not str(c.get("capacity_reference","")).strip():
            raise ValueError("Document approved factored resistance, contact evidence, factors and joint scope.")
        if route=="none":
            raise ValueError("Select a verified contact route before comparing resistance.")
        if route=="elastic_uls":
            compression=contact["min_mpa"]
            if not contact["screen_ok"]:
                result_status="ULS CONTACT SCREEN NOT SATISFIED — RESISTANCE WITHHELD"
        else:
            compression=number(c,"min_compression_mpa",0,None,True)
            if not str(c.get("external_contact_reference","")).strip():
                raise ValueError("Separate verified contact analysis reference required.")
        if service is not None and not service["screen_ok"]:
            result_status="SERVICE CONTACT SCREEN NOT SATISFIED — RESISTANCE WITHHELD"
        if transfer is not None and not transfer["screen_ok"]:
            result_status="TRANSFER CONTACT SCREEN NOT SATISFIED — RESISTANCE WITHHELD"

    if c["resistance_mode"] in ("external","legacy_dry") and "WITHHELD" not in result_status:
        if c["resistance_mode"]=="legacy_dry":
            if c["joint_type"]!="match-cast dry":raise ValueError("Legacy dry-joint equation cannot be used for epoxy.")
            phi=number(c,"phi_key",0,1,True);eta=number(c,"eta_group",0,1,True)
            fc=number({"fc":r["drawing_fc_mpa"]},"fc",0,None,True)
            # Legacy AASHTO Guide (1999), Art. 12.2.21; SI equivalent.
            # Ignore smooth-contact friction; group and resistance factors require documented project basis.
            stress=fc**.5*(0.9961+0.2048*compression)
            area_one=w["base_width_mm"]*w["base_height_mm"]/1e6
            # Geometric footprint is an upper bound, not automatic effective shear area.
            gl=area_one*w["left"];gr=area_one*w["right"]
            if not isfinite(area_one) or area_one<=0:raise ValueError("Invalid key base geometry.")
            if not str(c.get("effective_area_reference","")).strip():
                raise ValueError("Document the effective key failure-plane area, engagement and both shear directions.")
            al=number(c,"left_effective_area_m2",0,gl+1e-9,True)
            ar=number(c,"right_effective_area_m2",0,gr+1e-9,True)
            al=min(al,gl);ar=min(ar,gr)
            left_nom=1000*al*stress
            right_nom=1000*ar*stress
            left=phi*eta*left_nom;right=phi*eta*right_nom
            legacy={"phi_key":phi,"eta_group":eta,"key_stress_mpa":stress,
                    "left_nominal_kn":left_nom,"right_nominal_kn":right_nom,
                    "left_area_m2":al,"right_area_m2":ar,"left_geometric_area_m2":gl,"right_geometric_area_m2":gr,
                    "smooth_friction_kn":0}
        else:
            left=number(c,"left_r_kn",0,None,True);right=number(c,"right_r_kn",0,None,True)
            legacy=None
        dc_l=demand/left;dc_r=demand/right
        if not all(isfinite(i) for i in (dc_l,dc_r)):raise ValueError("Invalid D/C.")
        resistance={"min_compression_mpa":compression,"left_kn":left,"right_kn":right,
                    "left_dc":dc_l,"right_dc":dc_r,"mode":c["resistance_mode"],"legacy":legacy}
        label="LEGACY DRY BENCHMARK" if legacy else "ENTERED RESISTANCE"
        result_status=(f"EXCEEDS {label} — REVIEW" if max(dc_l,dc_r)>1 else
                       f"WITHIN {label} — REVIEW ONLY")
    if c.get("resistance_mode")=="none" and contact is not None and not contact["screen_ok"]:
        result_status="ULS CONTACT SCREEN NOT SATISFIED — DEMAND ONLY"
    if service is not None and not service["screen_ok"] and c.get("resistance_mode")=="none":
        result_status="SERVICE CONTACT SCREEN NOT SATISFIED — DEMAND ONLY"
    if transfer is not None and not transfer["screen_ok"] and c.get("resistance_mode")=="none":
        result_status="TRANSFER CONTACT SCREEN NOT SATISFIED — DEMAND ONLY"
    result={"version":VERSION,"status":result_status,"extrema":ex,"geometry":{"left_keys":w["left"],"right_keys":w["right"],
            "web_base_area_m2":w["base_area_mm2"]/1e6,"drawing_reference":keys["reference"],"drawing_fc_mpa":r["drawing_fc_mpa"]},
            "f2_kn":f2,"qt_kn_m":qt,"ft_kn":ft,"f3_kn":f3,"demand_kn":demand,
            "resistance":resistance,"contact_mode":route,"contact":contact,"transfer_contact":transfer,"service_contact":service,"limitations":LIMITATIONS+(
                ["Dry joint: non-LRFD-2020 detail. Legacy AASHTO Guide (1999) Art. 12.2.21 benchmark: Vn = 1000 Ak sqrt(fc) (0.9961 + 0.2048 sigma_n) kN; Ak in m², fc and sigma_n in MPa. Smooth friction omitted. Factored benchmark = phi_key eta_group Vn. Multiple-key group effects and the selected factors must be independently justified; the equation can overestimate resistance. No LRFD 2020 joint acceptance."]
                if c["joint_type"]=="match-cast dry" else [])}
    numeric_audit["resistance_web_checks"]=resistance_audit(resistance,c,result["geometry"])
    if resistance:
        for side in ("left","right"):
            equal(resistance[side+"_dc"],demand/resistance[side+"_kn"],side+" joint D/C")
    result["numeric_audit"]=numeric_audit
    result["geometry_reconciliation"]=reconciliation
    return result


def save(project,c):
    r=calculate(project,c)
    record={"config":deepcopy(c),"result":r,"context":context(project,c["source"])}
    record["fingerprint"]=digest(record)
    project["joint_envelope_review"]=record
    return record

def current(project):
    record=project.get("joint_envelope_review")
    if not record:return None,"NOT CALCULATED"
    try:
        if record["result"]["version"]!=VERSION or digest({k:v for k,v in record.items() if k!="fingerprint"})!=record["fingerprint"]:
            return None,"INVALID SAVED RECORD"
        if record["context"]!=context(project,record["config"]["source"]):
            return None,"STALE — SOURCE OR PROJECT CHANGED"
        validate_concrete_uls_role(project,record["config"]["source"])
        return record,record["result"]["status"]
    except (ValueError,TypeError,KeyError,OverflowError):
        return None,"INVALID SAVED RECORD"
