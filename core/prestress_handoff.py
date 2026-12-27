"""Prestress review handoff and explicit CSiBridge reanalysis provenance.

A changed workbook hash is necessary here, not proof of recalculation. Recording
a reviewed reanalysis does not adopt losses into design or validate the model.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import math

from core.fea_results import STAGE_LABELS, stage_source_status, package_integrity_gates
from core.segmental_loss import REVISION, input_fingerprint, source_span, validate_schedule
from core.tendon_adoption import adopted_tendon_area_basis, tendon_model_fingerprint
from core.loss_engineering_audit import audit_is_current

POLICY = "csibridge-loss-handoff-1"
SLS_FACTOR_POLICY = "elements-linear-sls-factor-1"
ROUTES = {
    "loads": "Tendons as loads — native friction / seating + reviewed other losses",
    "elements": "Tendons as elements — staged analysis with verified native losses",
    "elements_linear": "Tendons as elements — linear static, final SLS prestress-case factor",
    "equivalent": "Equivalent forces — separately reviewed release / final stage targets",
}
ROUTE_NOTES = {
    "loads": (
        "Keep the actual jack input and JackFrom. Check CSI curvature, wobble and anchorage parameters "
        "against the adopted tendon route and hardware. The app's extra deviator angle may not be modeled "
        "the same way. The manual elastic shortening, creep, shrinkage and relaxation fields are stress units, "
        "not percentages. Enter only reviewed components not represented elsewhere; the app's final net elastic "
        "component includes release and SDL response and is NOT a direct elastic-shortening field. "
        "Check specified tendon-force distributions and actual transfer/final stage structural effects independently."
    ),
    "elements": (
        "Keep actual jack input and friction/seating basis. CSI may calculate elastic shortening through "
        "element compatibility, and creep/shrinkage/relaxation through staged time-dependent analysis. "
        "Verify tendon/material properties, construction stages and enabled nonlinear time-dependent effects. "
        "Set manual component stress to zero only where that component is already modeled. "
        "Compare actual release/final tendon-force profiles to the reviewed targets; do not add total loss."
    ),
    "elements_linear": (
        "Keep original Pj. Use a separate linear static prestress-only case, with native initial losses and no manual/automatic long-term losses. "
        "Apply the reviewed SLS factor only to that case in the final Linear Add combination, not to other loads or the tendon jacking input. "
        "DC and sustained SDL tendon-force contributions remain at their reviewed factors; preserve the initial transfer case. "
        "This is an equivalent linear force approximation, not a staged analysis. Review local tendon forces and structural effects."
    ),
    "equivalent": (
        "These release and final force averages are review targets, not a complete equivalent-load model. "
        "Engineer must establish separate stage-specific prestress actions, including spatial force/eccentricity "
        "distribution and appropriate load factors. Do not put Pe into the jack input with the original native "
        "losses still active. Never substitute final loss for actual release. Validate all ULS and SLS cases."
    ),
}


def _hash(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def _now():
    return datetime.now(timezone.utc).isoformat()


def current_loss_result(project):
    """Only current, converged representative results; source extent is a live gate."""
    try:
        tl = project.get("tendon_layout", {})
        model = tl.get("adopted_model") or {}
        working = tl.get("model") or {}
        schedule = tl.get("actual_strand_schedule") or {}
        ps = project.get("prestress", {})
        cfg = ps.get("segmental_time_step_inputs") or {}
        result = ps.get("segmental_time_step_result") or {}
        if not (cfg and result and adopted_tendon_area_basis(project)["ready"] and working.get("valid")):
            return None
        if tendon_model_fingerprint(working) != tendon_model_fingerprint(model):
            return None
        if validate_schedule(model, schedule, project)[1] or source_span(project, model)[1]:
            return None
        if result.get("revision") != REVISION or result.get("review_only") is not True:
            return None
        if result.get("input_fingerprint") != input_fingerprint(project, model, schedule, cfg):
            return None
        if not audit_is_current(result):
            return None
        convergence = float(result["convergence_loss_pct_points"])
        if not math.isfinite(convergence) or not 0 <= convergence <= .25:
            return None
        if any(not math.isfinite(float(result[k])) for k in ("pj_kn", "pe_kn", "fpe_mpa", "loss_pct", "release_pe_kn", "release_fpe_mpa", "release_loss_pct", "span_m")):
            return None
        if result["pj_kn"] <= 0 or result["pe_kn"] <= 0 or result["release_pe_kn"] <= 0:
            return None
        if len(result.get("tendons", [])) != len(model["tendons"]):
            return None
        return result
    except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError):
        return None


def _scope(project, result):
    # Include FEA setup, not FEA outputs. Conservative on changes to load/criteria
    # definitions: the old run cannot be attested against a different model basis.
    return _hash({"policy": POLICY, "result": result,
                  **{k: project.get(k) for k in ("project", "criteria", "bridge_model", "load_components", "rail_loads")}})


def _imports(project):
    return project.get("fea_results", {}).get("stage_imports", {})


def _hashes(project):
    return {k: str(_imports(project).get(k, {}).get("sha256") or "").lower() for k in STAGE_LABELS}


def _normalized_hashes(project):
    """Bind the recorded run to the actual normalized analysis data as well as file SHA."""
    return {stage:_hash({k:payload.get(k) for k in ("stage","bridge_objects","units","records","source_semantics")})
            for stage in STAGE_LABELS for payload in [_imports(project).get(stage,{})]}


def _valid_sha(sha):
    return len(sha) == 64 and all(c in "0123456789abcdef" for c in sha)


def _record(project):
    record = project.get("prestress", {}).get("csibridge_handoff")
    return record if isinstance(record, dict) else {}


def handoff_status(project):
    result = current_loss_result(project)
    record = _record(project)
    hashes = _hashes(project)
    rows = []
    active = str(project.get("project", {}).get("bridge_object") or "")
    baseline_raw = record.get("baseline_hashes")
    baseline = baseline_raw if isinstance(baseline_raw, dict) else {}
    for stage, label in STAGE_LABELS.items():
        payload = _imports(project).get(stage, {})
        ready = stage_source_status(payload, active)["status"] == "READY" and _valid_sha(hashes[stage])
        old = hashes[stage] == baseline.get(stage, "")
        state = ("SOURCE MISSING / INVALID" if not ready else
                 "BASELINE / RE-EXPORT REQUIRED" if old else
                 "NEW FILE — REVIEW REQUIRED") if record else ("SOURCE AVAILABLE" if ready else "SOURCE MISSING / INVALID")
        rows.append({"Stage": label, "Baseline SHA-256": str(baseline.get(stage) or "")[:12] or "—",
                     "Active SHA-256": hashes[stage][:12] or "—", "Active filename": payload.get("filename") or "—",
                     "Status": state})
    state = {"status": "", "note": "", "rows": rows, "record": record, "can_record": False, "prepared": False, "gates": []}
    def finish(status, note):
        return {**state, "status": status, "note": note}
    if not result:
        return finish("NO CURRENT LOSS", "Complete or recalculate the representative loss review in 4.6; resolve any tendon / FEA extent mismatch.")
    if not record:
        return finish("HANDOFF REQUIRED", "Prepare the CSiBridge modeling route and capture the current FEA source identities in 4.6.")
    if (record.get("policy") != POLICY or record.get("scope") != _scope(project, result)
            or record.get("route") not in ROUTES or not record.get("id") or not record.get("model_reference")
            or record.get("id") != _hash({k:v for k,v in record.items() if k not in ("id","reanalysis")})
            or set(baseline) != set(STAGE_LABELS) or any(not isinstance(v,str) for v in baseline.values())):
        return finish("HANDOFF STALE", "Loss result or FEA setup changed. Prepare a new handoff in 4.6; previous workbooks remain available as source evidence.")
    if record.get("route") == "elements_linear":
        factor = saved_linear_sls_factor(project)
        if not factor or record.get("sls_factor_id") != factor.get("id"):
            return finish("HANDOFF STALE", "Linear SLS trial factor changed or is missing. Review and prepare a new handoff in 4.6.")
    state["prepared"] = True
    if any(r["Status"] != "NEW FILE — REVIEW REQUIRED" for r in rows):
        return finish("AWAITING RE-EXPORT", "After preparing the handoff, re-run the reviewed CSI model and replace all three force workbooks. Identical file contents cannot establish a new export.")
    try:
        gates = package_integrity_gates(_imports(project), active, span_m=result["span_m"])
        state["gates"] = [r for r in gates if r["Status"] != "READY"]
    except (TypeError, ValueError, KeyError, AttributeError, ArithmeticError):
        return finish("REANALYSIS SOURCE REVIEW", "The imported source integrity audit could not be completed. Recheck the three workbooks.")
    if state["gates"]:
        return finish("REANALYSIS SOURCE REVIEW", "New files are present, but their source-package integrity gates require review in 5.5.")
    att = record.get("reanalysis") or {}
    if not isinstance(att, dict):
        att = {}
    same_run=(att.get("handoff_id")==record.get("id") and att.get("source_hashes")==hashes)
    if same_run and "normalized_hashes" in att and att["normalized_hashes"]!=_normalized_hashes(project):
        return finish("REANALYSIS SOURCE CONTENT CHANGED", "Saved normalized force data changed under the same file identities. Restore/re-import the verified original exports or obtain new exports; do not simply reconfirm altered rows.")
    if (same_run and att.get("normalized_hashes")==_normalized_hashes(project)
            and isinstance(att.get("run_reference"),str) and att["run_reference"].strip() and att.get("confirmed") is True):
        for row in rows:
            row["Status"] = "RECORDED — ENGINEER REVIEW"
        return finish("REANALYSIS RECORDED", "User-confirmed model/run reference and three new source identities recorded. This is not proof of an actual CSI run or a design PASS.")
    state["can_record"] = True
    if same_run and "normalized_hashes" not in att:
        return finish("REANALYSIS REVIEW", "Earlier attestation lacks normalized result fingerprints. Verify the original workbooks and model/run, then reconfirm in 5.1; existing sources are preserved.")
    return finish("REANALYSIS REVIEW", "All three file identities changed and source integrity passed. Review applicable tendon response / equivalent actions and actual stage/load cases, then record the analysis run in 5.1.")


def prepare_handoff(project, route, reference, confirmed):
    result = current_loss_result(project)
    if not result:
        raise ValueError("A current converged 4.6 loss result is required.")
    if route not in ROUTES or not str(reference).strip() or not confirmed:
        raise ValueError("Select the actual CSI modeling route, document the model/stage reference and confirm the review.")
    record = {"policy": POLICY, "scope": _scope(project, result), "route": route,
              "model_reference": str(reference).strip(), "prepared_at_utc": _now(),
              "baseline_hashes": _hashes(project), "loss_input_fingerprint": result["input_fingerprint"],
              "bridge_object": project["project"]["bridge_object"], "span_m": result["span_m"],
              "release_pe_kn": result["release_pe_kn"], "final_pe_kn": result["pe_kn"],
              "loss_pct": result["loss_pct"]}
    if route == "elements_linear":
        factor = saved_linear_sls_factor(project)
        if not factor:
            raise ValueError("Record the current linear SLS prestress-case trial factor first in 4.6.")
        record["sls_factor_id"] = factor["id"]
        record["sls_factor"] = factor["factor"]
        record["sls_factor_basis"] = factor["basis"]
    record["id"] = _hash(record)
    project["prestress"]["csibridge_handoff"] = record
    return record


def record_reanalysis(project, reference, confirmed):
    state = handoff_status(project)
    if not state["can_record"]:
        raise ValueError("Prepare a current handoff and replace all three validated force workbooks before recording a run.")
    if not isinstance(reference,str) or not reference.strip() or confirmed is not True:
        raise ValueError("Enter a CSI run reference and confirm the actual analysis and response review.")
    record = _record(project)
    record["reanalysis"] = {"handoff_id": record["id"], "source_hashes": _hashes(project),
                            "normalized_hashes": _normalized_hashes(project),
                            "run_reference": str(reference).strip(), "confirmed": True,
                            "recorded_at_utc": _now()}
    return record["reanalysis"]


def review_target_rows(project, result):
    """Human review CSV, never a CSI import template."""
    cfg = project["prestress"]["segmental_time_step_inputs"]
    return [{"BridgeObj": project["project"]["bridge_object"], "Extent (m)": result["span_m"],
             "Release age (days)": cfg["jack_age_days"], "Final age (days)": cfg["final_age_days"],
             "Review purpose": "Representative mean targets only — not direct CSI inputs",
             "Loss input ID": result["input_fingerprint"], **r,
             "Release loss (%)": 100*(1-r["Pe release (kN)"]/r["Pj (kN)"])}
            for r in result["tendons"]]


def linear_sls_factor(target_pe_kn, pt_case_kn, permanent_case_kn):
    """Trial multiplier of the isolated, already solved prestress case.

    All forces are tension-positive sums of spatial means for the same tendons.
    Other permanent effects are signed and stay at their actual load factors.
    This is not a multiplier of the original tendon jack input.
    """
    try:
        target, pt, perm = map(float, (target_pe_kn, pt_case_kn, permanent_case_kn))
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Enter valid tendon-force totals in kN.") from exc
    if not all(math.isfinite(v) for v in (target, pt, perm)) or target <= 0 or pt <= 0:
        raise ValueError("Target Pe and prestress-only mean force must be positive finite values; permanent contribution must be finite.")
    if pt + perm <= 0:
        raise ValueError("Unscaled permanent-state tendon tension must be positive; review signs and case mapping.")
    factor = (target - perm) / pt
    if not math.isfinite(factor) or not 0 < factor <= 1:
        raise ValueError("No valid reduction factor in (0, 1]. Review the actual prestress case, permanent contribution, signs and target; do not clip or increase Pj.")
    return {"target_pe_kn": target, "pt_case_kn": pt, "permanent_case_kn": perm,
            "unscaled_pe_kn": pt+perm, "factor": factor, "predicted_pe_kn": factor*pt+perm,
            "reduction_pct": 100*(1-factor)}


def estimated_linear_sls_factor(result):
    """Decompose the existing app solver into approximate *linear case* means.

    The stress history is not a CSI case solution. The jacking-only average is
    after seating and grouped lock-off; elastic changes at release/SDL belong
    to the unscaled permanent load contribution. The remaining net time loss
    is represented by reducing the prestress-only case; no solver revision.
    """
    rows = []
    try:
        for row in result["tendons"]:
            area, pj, pe, f, a, es, el, cr, sh, rel = map(float, (
                row["Aps (mm²)"], row["Pj (kN)"], row["Pe (kN)"],
                row["friction (MPa)"], row["anchorage (MPa)"], row["Jacking ES (MPa)"],
                row["elastic (MPa)"], row["creep (MPa)"], row["shrinkage (MPa)"], row["relaxation (MPa)"]))
            if not all(math.isfinite(v) for v in (area,pj,pe,f,a,es,el,cr,sh,rel)) or min(area,pj,pe) <= 0:
                raise ValueError("Nonpositive/nonfinite tendon area or force.")
            pt = pj-area*(f+a+es)/1000
            perm = -area*(el-es)/1000
            time_loss = area*(cr+sh+rel)/1000
            if pt <= 0 or not math.isclose(pt+perm-time_loss, pe, rel_tol=1e-8, abs_tol=1e-5):
                raise ValueError("Tendon loss component reconciliation failed.")
            rows.append({"Tendon": str(row["Tendon"]), "Pj (kN)": pj,
                         "App PT-only proxy (kN)": pt, "App permanent increment (kN)": perm,
                         "Time-dependent loss (kN)": time_loss, "Final Pe target (kN)": pe,
                         "Individual trial factor": (pe-perm)/pt})
        target = float(result["pe_kn"])
        if not rows or not math.isclose(sum(r["Final Pe target (kN)"] for r in rows), target, rel_tol=1e-8, abs_tol=1e-5):
            raise ValueError("Tendon total does not match the adopted loss result.")
        if not math.isclose(sum(r["Pj (kN)"] for r in rows), float(result["pj_kn"]), rel_tol=1e-8, abs_tol=1e-5):
            raise ValueError("Jacking total does not match the adopted loss result.")
    except (TypeError, KeyError, OverflowError) as exc:
        raise ValueError("Complete current 4.6 loss results are required.") from exc
    data = linear_sls_factor(target, sum(r["App PT-only proxy (kN)"] for r in rows),
                             sum(r["App permanent increment (kN)"] for r in rows))
    for row in rows:
        predicted = data["factor"]*row["App PT-only proxy (kN)"]+row["App permanent increment (kN)"]
        row["Pe at common trial factor (kN)"] = predicted
        row["Target difference (%)"] = 100*(predicted/row["Final Pe target (kN)"]-1)
    return {**data, "basis": "APP PROXY — NOT CSI VERIFIED", "rows": rows}


def saved_linear_sls_factor(project):
    """Return a still-current, explicitly recorded engineer-review trial only."""
    result = current_loss_result(project)
    rec = project.get("prestress", {}).get("csibridge_linear_sls_factor")
    if not result or not isinstance(rec, dict):
        return None
    try:
        if (rec.get("policy") != SLS_FACTOR_POLICY or rec.get("scope") != _scope(project, result)
            or rec.get("basis") not in ("app_proxy", "csi_totals", "section_proxy") or not rec.get("reference")
            or rec.get("confirmed") is not True):
            return None
        payload = {k:v for k,v in rec.items() if k != "id"}
        if rec.get("id") != _hash(payload):
            return None
        if rec["basis"] == "section_proxy":
            a=rec["section_evidence"]
            if not (_valid_sha(a["sha256"]) and a["review_only"] is True
                    and 0<=float(a["fit_start_m"])<float(a["fit_end_m"])<=float(result["span_m"])):
                return None
            kn=1-float(a["td_N_integral"])/float(a["pt_N_integral"])
            km=1-float(a["td_M3_integral"])/float(a["pt_M3_integral"])
            if not (0<kn<=1 and 0<km<=1 and math.isclose(kn,float(rec["factor"]),rel_tol=1e-10)
                    and math.isclose(km,float(a["moment_factor"]),rel_tol=1e-10)):
                return None
            return rec
        calc = linear_sls_factor(result["pe_kn"], rec["pt_case_kn"], rec["permanent_case_kn"])
        if not math.isclose(calc["factor"], float(rec["factor"]), rel_tol=1e-10):
            return None
        if rec["basis"] == "app_proxy":
            proxy = estimated_linear_sls_factor(result)
            if any(not math.isclose(calc[k], proxy[k], rel_tol=1e-10, abs_tol=1e-8)
                   for k in ("pt_case_kn", "permanent_case_kn")):
                return None
        return rec
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return None


def save_linear_sls_factor(project, basis, reference, confirmed, *, pt_case_kn=None, permanent_case_kn=None):
    result = current_loss_result(project)
    if not result:
        raise ValueError("A current 4.6 loss result is required.")
    if basis not in ("app_proxy", "csi_totals") or confirmed is not True or not isinstance(reference,str) or not reference.strip():
        raise ValueError("Choose the basis, document the actual CSI cases and confirm the modeling conditions.")
    if basis == "app_proxy":
        proxy = estimated_linear_sls_factor(result)
        pt_case_kn, permanent_case_kn = proxy["pt_case_kn"], proxy["permanent_case_kn"]
    calc = linear_sls_factor(result["pe_kn"], pt_case_kn, permanent_case_kn)
    rec = {"policy": SLS_FACTOR_POLICY, "scope": _scope(project, result), "basis": basis,
           "reference": reference.strip(), "confirmed": True, "recorded_at_utc": _now(),
           "loss_input_fingerprint": result["input_fingerprint"], **calc}
    rec["id"] = _hash(rec)
    project["prestress"]["csibridge_linear_sls_factor"] = rec
    return rec


def save_section_sls_factor(project, data, reference, confirmed, **options):
    """Persist only the evidence summary of an explicitly reviewed SECTION trial.
    Not a physical Pe match or engineering approval. Re-run the audit from source.
    """
    from core.section_force_handoff import audit_section_forces
    result=current_loss_result(project)
    if not result or confirmed is not True or not isinstance(reference,str) or not reference.strip():
        raise ValueError("Current loss result, CSI model reference and explicit section-trial review required.")
    a=audit_section_forces(data,project,project["tendon_layout"]["adopted_model"],result,confirmed=True,**options)
    # Optional old final output is QA only; it cannot establish the initial factor.
    if a["scale_ok"] is False:
        raise ValueError("Resolve the observed combination factor mismatch before recording a section trial.")
    evidence={k:a[k] for k in ("sha256","cases","fit_start_m","fit_end_m","selected_count",
                 "review_only","moment_factor","pt_N_integral","td_N_integral","pt_M3_integral","td_M3_integral",
                 "initial_N_max_pct","initial_M3_max_pct","td_N_max_residual_pct","td_M3_max_residual_pct","warnings","scale_ok",
                 "requested_start_fraction","requested_end_fraction","dc_factor","sdl_factor","applied_factor","has_final","scale_residual")}
    rec={"policy":SLS_FACTOR_POLICY,"scope":_scope(project,result),"basis":"section_proxy",
         "reference":reference.strip(),"confirmed":True,"recorded_at_utc":_now(),
         "loss_input_fingerprint":result["input_fingerprint"],"factor":a["factor"],
         "reduction_pct":100*(1-a["factor"]),"section_evidence":evidence}
    rec["id"]=_hash(rec)
    project["prestress"]["csibridge_linear_sls_factor"]=rec
    return rec
