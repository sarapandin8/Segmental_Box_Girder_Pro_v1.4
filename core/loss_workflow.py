"""Single transaction for every Section 4 view. Keep the last valid calculation
when a proposed calculation fails; all consumers still check current sources.
"""
from copy import deepcopy
from core.segmental_loss import solve,input_fingerprint
from core.loss_engineering_audit import compare_loss
from core.tendon_adoption import adopted_tendon_area_basis,tendon_model_fingerprint

COMPONENT_VIEW={
    "4.2 Friction":("friction",),
    "4.3 Anchor Set":("anchorage",),
    "4.4 Elastic Shortening":("elastic",),
    "4.5 Time-Dependent Losses":("creep","shrinkage","relaxation"),
}
LABELS={"friction":"Friction","anchorage":"Anchor set","elastic":"Net elastic (incl. SW/SDL)",
        "creep":"Creep","shrinkage":"Shrinkage","relaxation":"Steel relaxation"}

def calculate(project,cfg):
    """Actual model/confirmed schedule and current source checked by solver.
    Do not update the project unless both numerical gates pass."""
    tl=project["tendon_layout"];model=tl.get("adopted_model") or {};working=tl.get("model") or {}
    if not adopted_tendon_area_basis(project)["ready"] or not working.get("valid") or tendon_model_fingerprint(working)!=tendon_model_fingerprint(model):
        raise ValueError("Adopt matching current Section 2.4 tendon model.")
    schedule=tl.get("actual_strand_schedule") or {}
    coarse=solve(project,model,schedule,cfg,cells=80,steps=100)
    result=solve(project,model,schedule,cfg,cells=160,steps=200)
    delta=abs(result["loss_pct"]-coarse["loss_pct"])
    if delta>.25:
        raise ValueError(f"Discretization difference {delta:.3f} percentage points exceeds 0.25; result not saved.")
    audit=compare_loss(project,model,schedule,cfg,result)
    if not audit["passed"]:
        raise ValueError(f"Independent numerical discrepancy: {audit['delta_loss_pp']:.4f} pp total, {audit['max_component_mpa']:.3f} MPa component, {audit['max_tendon_mpa']:.3f} MPa tendon. Result not saved.")
    result["convergence_loss_pct_points"]=delta
    result["input_fingerprint"]=input_fingerprint(project,model,schedule,cfg)
    audit["input_fingerprint"]=result["input_fingerprint"]
    result["engineering_audit"]=audit
    ps=project["prestress"]
    ps["segmental_time_step_inputs"]=deepcopy(cfg)
    ps["segmental_time_step_result"]=result
    return result

def component_rows(result,sub):
    keys=COMPONENT_VIEW.get(sub,tuple(LABELS))
    rows=[{"Component":LABELS[k],"Average loss (MPa)":result["components"][k],
           "% of Pj":100*result["components"][k]/result["fpj_mpa"]} for k in keys]
    return rows
