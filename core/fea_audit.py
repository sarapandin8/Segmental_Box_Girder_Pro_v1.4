"""Read-only evidence for engineering review. No design demand adoption or solver."""
from __future__ import annotations

from math import isfinite
from typing import Any

from core.fea_results import AUDIT_COMPONENT_UNITS, FORCE_COMPONENTS, STAGE_LABELS, stage_source_status

COMPONENT_UNITS = {"P": "kN", "V2": "kN", "V3": "kN", "T": "kN·m", "M2": "kN·m", "M3": "kN·m"}


def component_source_audit(payload: dict, components=tuple(COMPONENT_UNITS)) -> list[dict[str, Any]]:
    """One signed minimum and maximum per field; never a coincident vector."""
    records = payload.get("records", [])
    result = []
    for component in components:
        if component not in COMPONENT_UNITS:
            raise ValueError("Unsupported force component")
        try:
            available = bool(records) and all(isfinite(float(r[component])) for r in records)
        except (KeyError, TypeError, ValueError):
            available = False
        if not available:
            result.append({"Component": component, "Unit": COMPONENT_UNITS[component], "Bound": "—",
                           "Value": None, "Distance (m)": None, "Cut": None, "Side": "—",
                           "OutputCase": "—", "StepType": "—", "Source row": None,
                           "Source state": "NOT AVAILABLE — re-export / re-import"})
            continue
        for bound, fn in (("Min", min), ("Max", max)):
            r = fn(records, key=lambda row: float(row[component]))
            result.append({"Component": component, "Unit": COMPONENT_UNITS[component], "Bound": bound,
                           "Value": float(r[component]), "Distance (m)": float(r["Distance"]),
                           "Cut": int(r["SectCutNum"]), "Side": str(r["LocType"]),
                           "OutputCase": str(r["OutputCase"]), "StepType": str(r.get("StepType") or "Single"),
                           "Source row": int(r["SourceRow"]), "Source state": str(r["SourceState"])})
    return result


def source_audit_findings(imports: dict, project: dict) -> list[dict[str, str]]:
    """Advisories, distinct from the import gate. No inferred load factors or axis mapping."""
    findings = []
    active = str(project.get("bridge_object", ""))
    design_code = str(project.get("design_code", ""))
    for stage, label in STAGE_LABELS.items():
        p = imports.get(stage, {})
        if stage_source_status(p, active)["status"] != "READY":
            continue
        source_code = str(p.get("program_control", {}).get("BridgeCode", "")).strip()
        if not source_code or source_code.lower() not in design_code.lower():
            findings.append({"Stage": label, "Review": "Design-code metadata", "Evidence":
                             f"CSiBridge: {source_code or 'not supplied'}; app: {design_code or 'not supplied'}. "
                             "Review actual load combination factors; metadata alone does not prove a mismatch in analysis loads."})
        for field in AUDIT_COMPONENT_UNITS:
            rows = component_source_audit(p, (field,))
            if rows[0]["Value"] is None:
                evidence = f"{field} not retained. Re-import an original workbook containing this column; do not assume zero."
            else:
                magnitude = max(abs(r["Value"]) for r in rows)
                evidence = f"{field} max |value| = {magnitude:,.3f} {COMPONENT_UNITS[field]}; review local axis and design scope before adoption."
            findings.append({"Stage": label, "Review": "Additional force component", "Evidence": evidence})
    return findings


def reference_preview_allowed(project: dict, imports: dict) -> bool:
    """Only the unchanged reference identity without an imported force source can display reference calculations."""
    return (
        str(project.get("name", "")).strip() == "BG40"
        and str(project.get("bridge_object", "")).strip() == "B2_SPAN1"
        and project.get("span_m") == 40.0
        and not any(isinstance(p, dict) and p.get("valid") for p in imports.values())
    )
