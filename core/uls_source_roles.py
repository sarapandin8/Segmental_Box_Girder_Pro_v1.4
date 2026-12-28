"""Keep differently defined ULS action sources separate.

The original CSI Excel format does not record the Include Tendon Forces toggle
reliably. Identical files/force records cannot substantiate distinct roles.
"""
def _action_identity(payload):
    cols=("BridgeObj","SectCutNum","Distance","LocType","OutputCase","StepType","P","V2","V3","T","M2","M3")
    return sorted(tuple(str(r.get(k,"")) for k in cols) for r in payload.get("records",[]))

def validate_concrete_uls_role(project, choice):
    if choice=="shared_secondary":
        from core.shared_uls import derive
        derive(project)
        return
    if choice!="dedicated":
        raise ValueError("Choose the derived Section 5 external + secondary route, or import a separate concrete-only ULS workbook with independently verified actions. Raw Section 5 alone does not include primary PT.")
    a=project.get("joint_uls_source",{})
    b=project.get("fea_results",{}).get("stage_imports",{}).get("uls",{})
    if not a.get("records"):
        raise ValueError("Import a dedicated concrete-only ULS workbook.")
    if b.get("records") and ((a.get("sha256") and a.get("sha256")==b.get("sha256")) or _action_identity(a)==_action_identity(b)):
        raise ValueError("ULS source-role conflict: dedicated and Section 5 results are identical. Re-export separate force data with the correct Include Tendon Forces setting.")


def audit_uls_pair(project):
    """Read-only coverage audit, not a reconstruction of tendon forces.

    A common case/cut/step identity is necessary for the simplest same-run
    comparison across the two roles, but is never proof of run provenance,
    correct combinations or Include Tendon Forces settings. Exact case names
    and step types are intentional; no silent case alias or station matching.
    """
    from collections import defaultdict
    from core.fea_results import stage_integrity_gates
    p=project.get("project",{})
    bridge=p.get("bridge_object","")
    a=project.get("fea_results",{}).get("stage_imports",{}).get("uls",{})
    b=project.get("joint_uls_source",{})
    result={"status":"PAIR SOURCE MISSING","note":"Optional independent comparison requires both exports; not required for the shared Section 5 + primary PT route.", "cases":[],
            "matched":0,"inclusive_only":0,"concrete_only":0,"inclusive_rows":0,"concrete_rows":0}
    if not a.get("records") or not b.get("records"):return result
    for role,payload in (("Tendon-inclusive",a),("Concrete-only",b)):
        if payload.get("stage")!="uls":
            return dict(result,status="PAIR SOURCE INVALID",note=f"{role} source is not ULS.")
        try:
            gates=stage_integrity_gates(payload,bridge,span_m=float(p["span_m"]))
            failures=[g["Gate"] for g in gates if g["Status"]!="READY" and g["Gate severity"]=="BLOCKING"]
        except (ValueError,TypeError,KeyError,ArithmeticError,AttributeError,IndexError):
            return dict(result,status="PAIR SOURCE INVALID",note=f"{role} source could not be audited.")
        if failures:
            return dict(result,status="PAIR SOURCE INVALID",note=f"{role}: "+", ".join(failures))
    def grouped(payload):
        groups=defaultdict(set)
        for row in payload["records"]:
            # Do not compare different step semantics or renumbered cuts.
            groups[str(row["OutputCase"])].add((str(row.get("CaseType","")),int(row["SectCutNum"]),round(float(row["Distance"]),9),
                        str(row["LocType"]),str(row["StepType"]),str(row["SourceState"])))
        return groups
    ga,gb=grouped(a),grouped(b)
    result["inclusive_rows"]=len(a["records"])
    result["concrete_rows"]=len(b["records"])
    for case in sorted(set(ga)|set(gb)):
        x,y=ga.get(case,set()),gb.get(case,set())
        common,xonly,yonly=x&y,x-y,y-x
        result["matched"]+=len(common)
        result["inclusive_only"]+=len(xonly)
        result["concrete_only"]+=len(yonly)
        def sample(keys):
            return "; ".join(f"cut {k[1]} / {k[2]:.6f} m / {k[3]} / {k[4] or 'Single'} ({k[0]})" for k in sorted(keys)[:2])
        result["cases"].append({"Case":case,"Matched rows":len(common),"Inclusive only":len(xonly),"Concrete only":len(yonly),
              "Example inclusive only":sample(xonly),"Example concrete only":sample(yonly)})
    try:validate_concrete_uls_role(project,"dedicated")
    except ValueError as exc:return dict(result,status="PAIR ROLE CONFLICT",note=str(exc))
    if result["inclusive_only"] or result["concrete_only"]:
        return dict(result,status="PAIR COVERAGE DIFFERS — REVIEW",note=f"{result['matched']} common row identities; {result['inclusive_only']} inclusive-only, {result['concrete_only']} concrete-only. Reconcile cases, cuts, sides and step types or document separately reviewed scope. Local checks are not a common full-span ULS proof.")
    return dict(result,status="PAIR COVERAGE MATCH — VERIFY FORCE ROLES",note=f"{result['matched']} identical case/cut/side/step identities. Values are not compared or subtracted; verify actual model/run, cases and Include Tendon Forces settings independently.")
