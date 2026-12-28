"""Read-only decision dashboard. A session may retain *display rows* from an
analysis page, never an analysis result or an extra persisted project field.

For configuration-only reviews, validate the same saved source and config
fingerprints as the analysis route, without calling evaluate(). The current
result must be visited in its own analysis workspace after a JSON reload.
"""
from copy import deepcopy
from math import isfinite
from core import uls_flexure_review as flex, sls_stress_review as sls
from core import deflection_review as defl, transfer_auto as transfer
from core.member_shear_torsion import current as member_current
from core.joint_envelope import current as joint_current
from core.design_summary import summarize_checks, auto_transfer_rows, DRAFT

MODULES = {
    "flexure": ("6 ULS Flexure", "6.1 Basis", "ULS P–M3", "Review actual external + secondary PT strength cases (primary excluded), adopted section and effective tendon stress."),
    "member": ("7 ULS Shear / Torsion", "7.1 Basis", "Member shear / torsion", "Review concrete-only strength source, web geometry, provided reinforcement and B-region scope."),
    "joint": ("7 ULS Shear / Torsion", "7.7 Conservative Joint Envelope", "Typical joint / shear keys", "Review actual shear-key resistance, approved contact criteria and effective joint geometry."),
    "sls": ("8 SLS Stress", "8.1 Basis", "SLS normal / principal stress", "Review actual transfer and service resultants, stage stress limits and local exclusions."),
    "auto": ("8 SLS Stress", "8.2 Transfer", "Automatic transfer", "Review release ledger, effective web thickness, B-region and release criterion."),
    "deflection": ("9 Deflection", "9.1 Criteria", "Displacement / deflection", "Review displacement-source cases, bearing datum, sample coverage and project criteria."),
}
CONFIG_ONLY = {
    "flexure": flex.confirmed_basis,
    "sls": sls.confirmed_basis,
    "auto": transfer.confirmed_basis,
    "deflection": defl.confirmed_basis,
}

def _rows(key, result, state):
    if key == "auto":
        return auto_transfer_rows(result, state, True)
    return summarize_checks({key: (result, state)}, selected={key})

def remember(cache, project, key, result, state):
    """Called only in analysis workspaces. Retain compact, detached rows."""
    if key not in CONFIG_ONLY:
        raise ValueError("Only configuration-only reviews use session display rows.")
    token, _ = CONFIG_ONLY[key](project)
    if token is None or result is None:
        cache.pop(key, None)
        return
    rows = _rows(key, result, state)
    if not rows:
        cache.pop(key, None)
        return
    cache[key] = (token, state, deepcopy(rows))

def _missing(key, state):
    ws, sub, label, _ = MODULES[key]
    chapter = ws.split()[0]
    return dict(Chapter=chapter, Check=label, Status=state, Value=None, Unit="", Governing="—",
                Coverage="No current comparison available on this dashboard; open the indicated workspace.")

def is_exceeded(row):
    status = str(row["Status"]).upper()
    # A strict 1.33 Mu screen is not the same as an actual resistance failure.
    return any(t in status for t in ("EXCEED", "FAIL")) and "NOT EVALUATED" not in status

def _is_review(row):
    return is_exceeded(row) or row["Status"] not in ("WITHIN SCREEN ONLY", "WITHIN ENTERED LIMITS")

def register(project, cache=None):
    """No evaluate() calls; no mutation of project or provided display rows."""
    cache = {} if cache is None else cache
    all_rows, actions, modules = [], [], []
    for key, (ws, sub, label, action) in MODULES.items():
        if key in CONFIG_ONLY:
            token, state = CONFIG_ONLY[key](project)
            entry = cache.get(key)
            if token is not None and entry and entry[0] == token:
                _, state, rows = entry
                rows = deepcopy(rows)
            else:
                if token is not None:
                    state = "CONFIRMED BASIS — OPEN REVIEW"
                rows = [_missing(key, state)]
        else:
            try:
                rec, state = (member_current if key == "member" else joint_current)(project)
                rows = _rows(key, rec, state) if rec else [_missing(key, state)]
            except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError, IndexError):
                state = "INVALID SAVED REVIEW — REVIEW REQUIRED"
                rows = [_missing(key, state)]
        if not rows:
            state = "NO DISPLAYED COMPARISONS — REVIEW REQUIRED"
            rows = [_missing(key, state)]
        for row in rows:
            row["Workspace"] = sub
            all_rows.append(row)
        exceeded = [r for r in rows if is_exceeded(r)]
        pending = [r for r in rows if _is_review(r) and not is_exceeded(r)]
        status = ("EXCEEDS — REVIEW" if exceeded else state if all(r["Value"] is None for r in rows) and len(rows)==1
                  else "REVIEW REQUIRED" if pending else "WITHIN REVIEWED SCREENS ONLY")
        modules.append(dict(key=key, workspace=ws, subpage=sub, label=label, status=status, action=action))
        if exceeded or pending:
            first = exceeded or pending
            # One action per module. All individual comparisons remain in the register.
            issue = first[0]
            actions.append(dict(key=key, workspace=ws, subpage=sub,
                                Priority="1 — Exceeds" if exceeded else "2 — Review",
                                Module=label, Issue=issue["Check"]+" — "+issue["Status"],
                                Governing=issue["Governing"], Action=action,
                                Count=len(exceeded)+len(pending)))
    candidates = [r for r in all_rows if r["Unit"] == "D/C" and isinstance(r["Value"], (float,int))
                  and not isinstance(r["Value"],bool) and isfinite(r["Value"]) and r["Value"] >= 0]
    governing = max(candidates,key=lambda r:r["Value"],default=None)
    return dict(status=DRAFT, rows=all_rows, modules=modules,
                actions=sorted(actions,key=lambda a:a["Priority"]), governing=governing,
                exceeds=sum(is_exceeded(r) for r in all_rows))
