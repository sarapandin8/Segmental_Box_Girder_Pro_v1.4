"""Source-gated Section 7 member review UI."""
import pandas as pd
import streamlit as st
from core.fea_results import read_csibridge_force_workbook
from core.joint_envelope import source_extrema, source
from core.shared_uls import ROUTE, LABEL, BASIS, CONFIRM
from core.uls_source_roles import validate_concrete_uls_role, audit_uls_pair
from core.member_shear_torsion import current, save, context
from core.shear_torsion_figures import ordered_rows

def show_result(rec, sub="7.1 Basis", project=None):
    r=rec["result"];q=r["requirements"]
    st.markdown("### "+r["status"])
    a,b,c=st.columns(3)
    a.metric("Concrete shear cap D/C",f"{q['v_cap_dc']:.3f}")
    b.metric("Combined section dimensions D/C",f"{q['dimension_dc']:.3f}")
    c.metric("Additional longitudinal Al",f"{q['al_mm2']:,.1f} mm²")
    a,b,c=st.columns(3)
    a.metric("Vertical shear Av/s — each web",f"{q['av_web_mm2_mm']:.3f} mm²/mm")
    b.metric("Torsion At/s — each wall",f"{q['at_mm2_mm']:.3f} mm²/mm")
    c.metric("Combined — each web",f"{q['web_combined_mm2_mm']:.3f} mm²/mm")
    st.caption(f"Spacing screen ≤ {r['spacing_screen_mm']:.1f} mm; {r['included_cuts']} actual cuts in the reviewed B-region. Max |V3| {q['v3_kn']:,.1f} kN is reported but not checked.")
    st.dataframe(pd.DataFrame([dict(Check=k,Case=v["case"],Station_m=v["x_m"],Cut=v["cut"],Side=v["side"],Vu_kN=v["vu_kn"],Tu_kNm=v["tu_knm"],V_step=v["v_step"],T_step=v["t_step"],V_row=v["v_row"],T_row=v["t_row"]) for k,v in r["governing"].items()]),hide_index=True,use_container_width=True)
    if r["source"].get("route")==ROUTE:
        g=r["governing"]["Concrete shear cap"]
        st.info(f"Governing signed shear: FEA {g['v_fea_signed_kn']:,.1f} + primary Vp {g['vp_kn']:,.1f} = {g['v_design_signed_kn']:,.1f} kN.")
        with st.expander("Primary PT actions at actual cuts"):
            st.dataframe(pd.DataFrame(r["source"]["primary_actions"]),hide_index=True,use_container_width=True)
        if project is not None:
            from core.shared_uls import derive
            st.download_button("Download local tendon force trace (CSV)",pd.DataFrame(derive(project)["primary_tendon_trace"]).to_csv(index=False).encode("utf-8-sig"),"primary_tendon_trace.csv","text/csv",key="primary_trace_"+sub)
    if r["provided"]:
        st.dataframe(pd.DataFrame([{"Comparison":k,"D/C":r["provided"][k]} for k in ("web_dc","flange_dc","al_dc","spacing_dc")]),hide_index=True,use_container_width=True)
    else:st.info("No current actual reinforcement comparison. Requirements only.")
    audit=r["numeric_audit"]
    st.caption(f"Numerical cross-check: {audit['case_cut_checks']:,} case/cut groups · {audit['corner_checks']:,} independent component corners · US customary conversion. Not a separate design model.")
    from visualization.report_span_figures import member_chart, member_force_chart, show as show_report_span
    choices=[None]+sorted({row["case"] for row in r["rows"]})
    case=st.selectbox("Plot case",choices,format_func=lambda x:"Per-cut envelope across cases" if x is None else x,key="member_chart_case_"+sub)
    if project is not None and sub in ("7.3 Shear Check","7.4 Torsion Check"):
        component="V2" if sub=="7.3 Shear Check" else "T"
        note=("Orange ±φVn,max is the reviewed concrete shear cap, not the actual reinforcement-dependent shear resistance." if component=="V2"
              else "No standalone torsion resistance is established by this review; see combined dimension D/C and steel requirements below.")
        try:
            show_report_span(member_force_chart(project,r,rec["config"],component,case),f"member_force_{component}",
                "Signed concrete-only demand at actual cuts. Grey areas lie outside the reviewed B-region. Lines connect sampled cuts; actual deviator jumps may lie between cuts. "+note)
        except (ValueError,KeyError,TypeError,ArithmeticError) as exc:
            st.warning("Member force diagram withheld: "+str(exc))
    kinds=("dc","transverse","al") if sub in ("7.3 Shear Check","7.4 Torsion Check","7.5 Reinforcement") else ("dc","al")
    for kind in kinds:
        show_report_span(member_chart(r,kind,case,rec["config"]),f"member_chart_{sub}_{kind}",
            "Actual imported cuts; per-cut maxima are independent (not coincident). Grey regions are outside the confirmed B-region. Lines guide the eye.")
    st.download_button("Download reviewed member rows (CSV)",pd.DataFrame(r["rows"]).to_csv(index=False).encode("utf-8-sig"),"member_shear_torsion_rows.csv","text/csv",key="member_csv_"+sub)

    with st.expander("Calculation scope and limitations"):
        st.write(f"Vc={r['vc_kn']:.2f} kN; Vn cap={r['vn_cap_kn']:.2f} kN; K={r['k']:.3f}; φ={r['phi']:.3f}; d={r['d_mm']:.1f} mm.")
        for note in r["limits"]:st.write("• "+note)
        st.write("Source SHA-256: "+r["source"]["sha256"])

def _source_only_member_diagram(project, sub, epoch):
    """Allow reviewing already imported forces before member review exists."""
    from core.report_forces import force_stage_data
    from visualization.force_diagrams import uls_envelope_figure
    from visualization.report_span_figures import show
    if sub not in ("7.3 Shear Check","7.4 Torsion Check"):
        return
    component="V2" if sub=="7.3 Shear Check" else "T"
    bridge=project.get("project",{}).get("bridge_object","")
    sources=[(project.get("joint_uls_source"),"Dedicated concrete-only ULS import"),
             (project.get("fea_results",{}).get("stage_imports",{}).get("uls"),"Section 5 ULS import — analysis only")]
    for payload,label in sources:
        if not payload:continue
        try:data=force_stage_data(payload,"uls",bridge)
        except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError):continue
        st.caption(label+" · Source-only preview. No member resistance or design D/C until the member review is current in 7.1.")
        selected=st.selectbox("ULS force diagram case",[None]+data["case_names"],
            format_func=lambda v:"All imported ULS cases" if v is None else v,
            key=f"member_source_only_{component}_{epoch}")
        show(uls_envelope_figure(data,component,selected),f"member_source_only_{component}",
             "Signed imported demand only. The member force basis and applicability have not been verified; do not use this plot as design acceptance.")
        return

def render_member_review(project,sub,epoch):
    st.warning("RESTRICTED MEMBER B-REGION REVIEW — NOT DRY-JOINT DESIGN OR FINAL CODE ACCEPTANCE. Local and lateral shear checks remain separate.")
    rec,status=current(project)
    if sub!="7.1 Basis":
        if rec:show_result(rec,sub,project)
        else:
            st.info(status+" — complete 7.1 Basis first.")
            _source_only_member_diagram(project,sub,epoch)
        return
    from core.workflow_inputs import saved_config
    from core.workflow_ui import edit_review
    old=rec["config"] if rec else saved_config(project,"member_shear_torsion_review")
    k=f"member_st_{epoch}"
    if not edit_review(project,rec,old,save,k):
        show_result(rec,sub,project);return
    st.caption("AASHTO LRFD 2020 Art. 5.12.5.3.8a-e — alternative segmental member shear/torsion procedure. Normal-weight concrete; symmetric single-cell, no torsion waiver, no assumed longitudinal PT credit.")
    choices=[ROUTE,"dedicated"]
    default=old.get("source","dedicated" if old and project.get("joint_uls_source") else ROUTE)
    choice=st.radio("ULS force basis",choices,index=choices.index(default) if default in choices else 0,
                    format_func=lambda x:LABEL+" — no new upload" if x==ROUTE else "Advanced: independently verified concrete-only ULS workbook",key=k+"_choice")
    if choice==ROUTE:
        st.caption(BASIS)
    else:
        if not project.get("joint_uls_source") or st.checkbox("Replace saved dedicated ULS workbook",key=k+"_edit_source"):
            f=st.file_uploader("Dedicated concrete-only ULS workbook",type=["xlsx","xls"],key=k+"_file")
            if st.button("Import dedicated ULS source",disabled=f is None,key=k+"_import"):
                try:
                    a=read_csibridge_force_workbook(f.getvalue(),filename=f.name,stage="uls")
                    if a.get("bridge_objects")!=[project["project"]["bridge_object"]]:raise ValueError("Bridge object mismatch.")
                    project["joint_uls_source"]=a;st.success("Dedicated source imported.")
                except (ValueError,TypeError,KeyError) as e:st.error(str(e))
    try:
        validate_concrete_uls_role(project,choice);ex=source_extrema(project,choice);payload=source(project,choice)
    except (ValueError,KeyError,TypeError,ArithmeticError) as e:
        st.info(str(e));return
    st.caption(f"{ex['filename']} · {ex['cases']} cases · {ex['cuts']} cuts · original SHA {ex['sha256'][:12]}.")
    if choice==ROUTE:
        v=[r["V2"] for r in ex["primary_actions"]]
        a,b,d=st.columns(3)
        a.metric("Source", "Section 5 ULS")
        b.metric("Primary Vp min",f"{min(v):,.1f} kN")
        d.metric("Primary Vp max",f"{max(v):,.1f} kN")
    else:
        st.caption("Confirm independently that dedicated actions already include primary PT exactly once.")
    k+="_"+choice+"_"+context(project)[:14]
    st.write("Current review: **"+status+"**")
    st.caption("Geometry values below are reviewed bounds, not inferred from unrelated DXF. d = 0.8 h intentionally; real section h and code material input linked.")
    from core.workflow_inputs import member_geometry_proposal
    from core.design_autofill import common_proposal
    try:
        proposal=common_proposal(project,[payload])
        geom=member_geometry_proposal(project)
    except (ValueError,KeyError,TypeError,ArithmeticError) as exc:
        st.info("Adopt matching Section 2 geometry: "+str(exc));return
    st.caption(geom["note"])
    with st.form(k+"_form"):
        c={"source":choice}
        c["run_reference"]=st.text_input("Analysis / factored case and PT load-factor reference",old.get("run_reference",proposal["run"]["reference"]))
        c["geometry_reference"]=st.text_area("Uniform symmetric B-region and effective geometry reference",old.get("geometry_reference",proposal["geometry_reference"]+" "+geom["note"]))
        c["resistance_reference"]=st.text_input("Approved member resistance factor / design basis (not joint)",old.get("resistance_reference","AASHTO 2020 alternative segmental member screen; verify project-approved resistance factor."))
        c["fpc_reference"]=st.text_input("Minimum unfactored prestress-only compression basis",old.get("fpc_reference","No beneficial compression enhancement (fpc=0); verify nonnegative actual prestress-only compression throughout scope."))
        stations=sorted({float(r["Distance"]) for r in payload["records"]})
        a,b=st.columns(2)
        c["start_m"]=a.selectbox("B-region start cut station (m)",stations,index=stations.index(old["start_m"]) if old.get("start_m") in stations else 0,format_func=lambda x:f"{x:.6f}")
        c["end_m"]=b.selectbox("B-region end cut station (m)",stations,index=stations.index(old["end_m"]) if old.get("end_m") in stations else len(stations)-1,format_func=lambda x:f"{x:.6f}")
        a,b,d=st.columns(3)
        c["bv_total_mm"]=a.number_input("Minimum total net web width bv (mm)",min_value=0.,value=float(old.get("bv_total_mm",geom.get("bv_total_mm",0))))
        c["be_min_mm"]=b.number_input("Minimum effective torsion-path thickness be (mm)",min_value=0.,value=float(old.get("be_min_mm",geom.get("be_min_mm",0))))
        c["ao_min_m2"]=d.number_input("Minimum shear-flow enclosed Ao (m²)",min_value=0.,value=float(old.get("ao_min_m2",geom.get("ao_min_m2",0))),format="%.4f")
        a,b,d=st.columns(3)
        c["ph_max_m"]=a.number_input("Maximum longitudinal torsion chord perimeter ph (m)",min_value=0.,value=float(old.get("ph_max_m",geom.get("ph_max_m",0))),format="%.4f")
        c["dv_min_mm"]=b.number_input("Reviewed minimum effective shear depth dv (mm)",min_value=0.,value=float(old.get("dv_min_mm",geom.get("dv_min_mm",0))))
        c["shortest_dimension_mm"]=d.number_input("Reviewed shortest cross-section dimension (mm)",min_value=0.,value=float(old.get("shortest_dimension_mm",geom.get("shortest_dimension_mm",0))))
        a,b=st.columns(2)
        c["phi"]=a.number_input("Approved member φ (≤ 0.85)",min_value=0.,max_value=.85,value=float(old.get("phi",.85)),format="%.3f")
        c["fpc_min_mpa"]=b.number_input("Minimum verified fpc (MPa; zero = no enhancement)",min_value=0.,value=float(old.get("fpc_min_mpa",0)),format="%.3f")
        c["normal_weight"]=st.checkbox("Normal-weight concrete, fc ≤ 10 ksi, fy ≤ 60 ksi",value=False)
        c["confirmed"]=st.checkbox((CONFIRM if choice==ROUTE else "I verified dedicated concrete-only ULS, V2 vertical, primary effective PT at factor 1 exactly once and all governing cases.")+" Valid B-region bounds at and between cuts, symmetric shear split, plane sections, fpc ≥ entered value; exclude special joints, anchorages, deviators and D-regions.",value=False)
        st.markdown("#### Optional actual reinforcement comparison")
        c["compare_reinforcement"]=st.checkbox("Compare independently reviewed available reinforcement (not DXF symbol counts)",value=old.get("compare_reinforcement",False))
        a,b,d=st.columns(3)
        c["web_available_mm2_mm"]=a.number_input("Available transverse steel per web (mm²/mm)",min_value=0.,value=float(old.get("web_available_mm2_mm",0)),format="%.4f")
        c["flange_available_mm2_mm"]=b.number_input("Available transverse steel per flange (mm²/mm)",min_value=0.,value=float(old.get("flange_available_mm2_mm",0)),format="%.4f")
        c["al_available_mm2"]=d.number_input("Available additional perimeter Al (mm²)",min_value=0.,value=float(old.get("al_available_mm2",0)))
        c["provided_spacing_mm"]=st.number_input("Maximum actual transverse spacing (mm)",min_value=0.,value=float(old.get("provided_spacing_mm",0)))
        c["reinforcement_reference"]=st.text_area("Actual available steel, anchorage and continuity evidence",old.get("reinforcement_reference",""))
        c["reinforcement_confirmed"]=st.checkbox("Available area is effective, anchored, continuous where required, distributed correctly, net of flexure/transverse bending and other demands; no unverified longitudinal PT credit.",value=False)
        submit=st.form_submit_button("Calculate and save member shear–torsion review",type="primary")
    if submit:
        try:save(project,c);st.rerun()
        except (ValueError,TypeError,KeyError,ArithmeticError) as e:st.error(str(e))
    if rec:show_result(rec,project=project)
