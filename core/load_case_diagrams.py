"""Optional reporting-only Bridge Object Forces source; never a design stage."""
from core.fea_results import LOAD_CASE_STAGE, read_csibridge_force_workbook, stage_integrity_gates
from core.report_forces import force_stage_data

def load_case_source(project):
    return project.get("fea_results",{}).get("load_case_source",{})

def validated_load_case_data(project):
    p=load_case_source(project)
    bridge=str(project.get("project",{}).get("bridge_object",""))
    d=force_stage_data(p,LOAD_CASE_STAGE,bridge)
    # Use source station coordinates; do not shift/extend to theoretical supports.
    # Require a non-degenerate extent and check actual project length if available.
    span=project.get("project",{}).get("span_m")
    if d["keys"][0][0]>=d["keys"][-1][0]:
        raise ValueError("Load-case diagrams require at least two distinct stations.")
    if span is not None and float(span)>0:
        gates=stage_integrity_gates(p,bridge,span_m=float(span))
        if any(g["Status"]!="READY" for g in gates):
            raise ValueError("Load-case stations do not reconcile with active span/source checks.")
    return d

def import_load_case_source(project,raw,filename):
    """Atomic on success; reject malformed or mismatching replacements."""
    p=read_csibridge_force_workbook(raw,filename=filename,stage=LOAD_CASE_STAGE)
    temporary={"project":project.get("project",{}),"fea_results":{"load_case_source":p}}
    validated_load_case_data(temporary)
    project.setdefault("fea_results",{})["load_case_source"]=p
    # A replacement must not silently carry previous case exclusions.
    prefs=project["fea_results"].setdefault("force_diagram_preferences",{})
    if not isinstance(prefs,dict):
        prefs={};project["fea_results"]["force_diagram_preferences"]=prefs
    prefs.pop("load_cases",None)
    return p

def selected_basic_cases(project,d):
    prefs=project.get("fea_results",{}).get("force_diagram_preferences",{})
    saved=prefs.get("load_cases") if isinstance(prefs,dict) else None
    if isinstance(saved,list) and all(isinstance(c,str) and c in d["case_names"] for c in saved):
        return [c for c in d["case_names"] if c in saved]
    return list(d["case_names"])

def selected_uls_case(project,d):
    prefs=project.get("fea_results",{}).get("force_diagram_preferences",{})
    saved=prefs.get("uls_case") if isinstance(prefs,dict) else None
    return saved if saved in d["case_names"] else None
