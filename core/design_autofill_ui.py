"""Compact Section 6.1: proposals from current inputs; explicit adoption."""
import math
import re
import streamlit as st
from core.design_autofill import uls_proposal,usable_wall,wall_trace
from core.sls_stress_review import _hash,wall_reduction
from core.uls_flexure_review import stress_block

def render_uls_basis(project,src,L,cuts,model,old,key):
    p=uls_proposal(project,src,L,model)
    g=p["section"];auto=old.get("auto_basis") or {}
    m=project["materials"]
    a,b,c,d=st.columns(4)
    a.metric("Cut extent",f"{L:.3f} m")
    b.metric("Tendons / Aps",f"{p['tendon_count']} / {p['area_mm2']:,.0f} mm²")
    c.metric("Concrete fc",f"{p['fc_mpa']:.1f} MPa")
    d.metric("Section B × D",f"{g['width_m']:.3f} × {g['depth_m']:.3f} m")
    st.caption("Linked: Section 2 adopted polygon and tendons · Section 1 material · Section 5 ULS. "+p["source"])
    st.caption("Calculation uses the full adopted polygon. Full effective width and actual prismatic region must be confirmed; reduced effective width is not solved by this route.")
    stations=[float(x) for v in p["support_descriptions"] for x in re.findall(r"x\s*=\s*(\d+(?:\.\d+)?)\s*m",v)]
    if len(stations)>=2 and not math.isclose(max(stations)-min(stations),L,abs_tol=.001) and not math.isclose(max(stations)-min(stations),float(project["project"].get("span_m",L)),abs_tol=.001):
        st.warning("Stored support labels differ from both nominal and imported extents: "+ " / ".join(p["support_descriptions"])+". Review actual model/supports before confirming; labels are not used as calculation geometry.")
    # A linked route is always available as a choice, even if the ledger is
    # absent, so the missing source is visible instead of a blank manual field.
    modes=["linked_minimum","manual"]
    mode=st.radio("Effective prestress",modes,index=modes.index(old.get("fpe_mode","linked_minimum")) if old.get("fpe_mode") in modes else 0,
        format_func=lambda v:"Section 4.6 — automatic (minimum local fpe)" if v=="linked_minimum" else "Manual — documented design fpe",
        horizontal=True,key=key+"_mode")
    if mode=="linked_minimum":
        fpe=p["fpe"];fref=p["fpe_reference"]
        if fpe is None:st.warning("Current reconciled fpe is missing. Complete / recalculate Section 4.6, or select a documented manual value. No legacy or assumed loss substituted.")
        else:st.success(f"Linked minimum local final fpe = {fpe:,.3f} MPa. Review the estimate before adoption.")
    else:
        a,b=st.columns([1,2])
        fpe=a.number_input("Reviewed final fpe (MPa)",min_value=0.,value=old.get("fpe_mpa") if old.get("fpe_mode")=="manual" else None,format="%.3f",key=key+"_fpe")
        fref=b.text_input("Effective stress reference / engineer adoption",old.get("fpe_reference","") if old.get("fpe_mode")=="manual" else "",key=key+"_ref")
    candidate=usable_wall(p)
    old_wall=old.get("wall_slenderness")
    wall_modes=["polygon_bound","manual"] if candidate is not None else ["manual"]
    default_wall=auto.get("wall_mode","manual" if old_wall is not None else wall_modes[0])
    wall_mode=st.radio("Wall slenderness Xu/t",wall_modes,index=wall_modes.index(default_wall) if default_wall in wall_modes else 0,
        format_func=lambda v:f"Section 2 polygon bound — {candidate:.3f}" if v=="polygon_bound" else "Manually reviewed ratio",
        key=key+"_wallmode",horizontal=True)
    wnote=""
    if wall_mode=="polygon_bound":
        slender=candidate
        st.caption("Geometric upper-bound candidate, not the exact code ratio. Confirm clear dimensions and net thickness for both webs/flanges; otherwise use a documented manual ratio.")
    else:
        if candidate is None:st.caption("Automatic enclosed-wall candidate unavailable or outside this solver's Xu/t range. Use actual reviewed wall dimensions; do not substitute a nominal value.")
        a,b=st.columns([1,2])
        slender=a.number_input("Reviewed maximum wall slenderness Xu/t",min_value=0.,value=old_wall if default_wall=="manual" else None,format="%.3f",key=key+"_wall")
        prior_note=auto.get("wall_note","") if auto.get("wall_mode")=="manual" else old.get("geometry_reference","") if old_wall is not None and not auto else ""
        wnote=b.text_input("Wall dimensions / review reference",prior_note,key=key+"_wallnote")
    # All imported ULS cases are proposed, not classified or adopted by name.
    all_cases=p["cases"]
    default_cases=[x for x in old.get("cases",all_cases) if x in all_cases]
    with st.expander("Review scope, source references and advanced settings",expanded=False):
        a,b=st.columns(2)
        start=a.number_input("Reviewed interval start (m)",0.,L,float(old.get("start_m",0.)),format="%.5f",key=key+"_start")
        end=b.number_input("Reviewed interval end (m)",0.,L,float(old.get("end_m",L)),format="%.5f",key=key+"_end")
        st.caption("Imported extent is a candidate only. Exclude non-prismatic sections, discontinuities and sections not represented by the adopted polygon.")
        sign=st.selectbox("Positive CSI M3 causes",[1,-1],index=0 if old.get("m3_sign",1)==1 else 1,
            format_func=lambda v:"Top compression" if v==1 else "Bottom compression",key=key+"_sign")
        selected=st.multiselect("Confirmed factored strength cases",all_cases,default=default_cases,key=key+"_cases")
        st.caption(p["run"]["note"])
        prior_run=old.get("run_reference","") if auto.get("run_mode","manual")=="manual" else ""
        run_override=st.text_input("Actual CSI model / run reference (optional if workbook identity used)",prior_run,key=key+"_run")
        if not run_override.strip():st.caption("Reference: "+p["run"]["reference"])
        pt_note=st.text_input("Strength / prestress basis notes (optional)",auto.get("pt_note",old.get("pt_basis","") if not auto else ""),key=key+"_pt")
        geo_note=st.text_area("Geometry / effective width / exclusions notes (optional)",auto.get("geometry_note",old.get("geometry_reference","") if not auto else ""),key=key+"_geo")
        st.caption("Recorded model: "+p["model_description"]+" · "+(" / ".join(p["support_descriptions"]) or "supports not recorded"))
        st.caption("The model description and support labels are not proof of the actual bearings or full-span external tendon assumptions.")
        st.caption(wall_trace(p))
        st.latex(r"f_{ps}=\min\left(f_{py}, f_{pe}+6205.28\frac{d_p-c}{\ell_e}\right),\quad \ell_e=\ell_i\ (N_s=0)")
        st.latex(r"C=\alpha_1 f'_c A_c/1000,\quad T=A_{ps,proj} f_{ps}/1000,\quad C-T=P_u/\phi")
        st.caption("Existing restricted PT-only screen; AASHTO 2020 5.6.3.1.2 and 5.6.2.2. Conditional tension-controlled flexure trial φ = 0.90 (classification unverified); hollow-column reduction not applied to this girder. No full flexural code acceptance.")
        st.markdown("[CSI — Include Tendon Forces](https://docs.csiamerica.com/help-files/csibridge/Home_tab/Display_panel/Show_Bridge_Forces_Stresses.htm)")
    run_override=run_override.strip()
    run=run_override or p["run"]["reference"]
    geo=(p["geometry_reference"]+f" Reviewed interval {start:.5f}–{end:.5f} m; "
        "full polygon effective for selected cuts (engineer reviewed; no effective-width calculation).")
    if geo_note.strip():geo+=" "+geo_note.strip()
    pt=p["pt_basis"]+(" "+pt_note.strip() if pt_note.strip() else "")
    trace=wall_trace(p) if wall_mode=="polygon_bound" else "Manual reviewed wall ratio: "+wnote.strip()
    cfg=dict(run_reference=run,pt_basis=pt,geometry_reference=geo,fpe_reference=fref,
        start_m=start,end_m=end,m3_sign=sign,wall_slenderness=slender,
        fpe_mode=mode,fpe_mpa=fpe if mode=="manual" else None,cases=selected,
        auto_basis=dict(model_hash=p["model_hash"],geometry_hash=g["geometry_hash"],
            run_mode="manual" if run_override else p["run"]["mode"],wall_mode=wall_mode,
            wall_trace=trace,wall_note=wnote,geometry_note=geo_note,pt_note=pt_note))
    st.caption(f"Review scope: {start:.3f}–{end:.3f} m · {len(selected)}/{len(all_cases)} imported cases · "
        f"positive M3 → {'top' if sign==1 else 'bottom'} compression. Change in advanced settings.")
    # No silent auto-approval. Changing *any* candidate or scope requires fresh confirmation.
    st.markdown("**Engineer confirmation**")
    st.caption("Confirm actual model/run and selected factored cases; entire-section external + secondary PT only (primary excluded; verify actual combination, not toggle alone); "
        "P tension positive, centroidal moments and indicated M3 sign; full effective polygon, actual prismatic cut interval and both sides; "
        "normal-weight concrete; simply supported full-span external tendons, Ns=0, actual anchor lengths. Confirm wall ratio covers all applicable net walls and reviewed fpe. "
        "M2, reinforcement, joints, local/stability and ultimate tendon geometry remain outside this screen.")
    conf=st.checkbox("I confirm this calculation basis and applicable scope.",key=key+"_conf_"+_hash(cfg)[:12])
    cfg.update(confirmed=conf,normal_weight=conf,simple_span=conf)
    missing=[]
    if fpe is None or not math.isfinite(fpe) or not 0<fpe<=p["fpy_mpa"]:
        missing.append("Effective prestress: current Section 4.6 minimum or positive reviewed fpe ≤ fpy.")
    elif fpe>min(float(t["jacking_stress_mpa"]) for t in model["tendons"])+1e-8:
        missing.append("Effective prestress exceeds the lowest adopted jacking stress.")
    if mode=="manual" and not fref.strip():missing.append("Manual fpe: enter its actual calculation / design reference.")
    try:wall_reduction(slender)
    except ValueError as exc:missing.append(str(exc))
    if wall_mode=="manual" and not wnote.strip():missing.append("Manual wall ratio: enter the actual wall-dimension/review reference.")
    if start>=end or sum(start-1e-8<=x[1]<=end+1e-8 for x in cuts)<2:missing.append("Review interval: select at least two actual cuts.")
    if not selected:missing.append("Select at least one actual strength case.")
    try:stress_block(p["fc_mpa"])
    except ValueError as exc:missing.append(str(exc))
    if not 0<p["fpy_mpa"]<=float(m["fpu_mpa"]):missing.append("Section 1: invalid fpy/fpu.")
    pr=project["project"]
    if "AASHTO" not in pr.get("design_code","") or "2020" not in pr.get("design_code","") or not all(k in str(pr.get("tendon_system","")).lower() for k in ("external","unbonded")):
        missing.append("This route is restricted to AASHTO 2020 external/unbonded post-tensioning.")
    if not conf:missing.append("Confirm the actual engineering basis above.")
    if missing:st.warning("Before calculation:\n"+"\n".join("- "+v for v in missing))
    return cfg,missing
