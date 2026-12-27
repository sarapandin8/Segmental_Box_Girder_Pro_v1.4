"""Source-gated Section 7 member review UI."""
import pandas as pd
import streamlit as st
from core.fea_results import read_csibridge_force_workbook
from core.joint_envelope import source_extrema
from core.uls_source_roles import validate_concrete_uls_role, audit_uls_pair
from core.member_shear_torsion import current, save, context
from core.shear_torsion_figures import ordered_rows

def show_result(rec, sub="7.1 Basis"):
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
    if r["provided"]:
        st.dataframe(pd.DataFrame([{"Comparison":k,"D/C":r["provided"][k]} for k in ("web_dc","flange_dc","al_dc","spacing_dc")]),hide_index=True,use_container_width=True)
    else:st.info("No current actual reinforcement comparison. Requirements only.")
    audit=r["numeric_audit"]
    st.caption(f"Numerical cross-check: {audit['case_cut_checks']:,} case/cut groups · {audit['corner_checks']:,} independent component corners · US customary conversion. Not a separate design model.")
    import plotly.graph_objects as go
    choices=[None]+sorted({row["case"] for row in r["rows"]})
    case=st.selectbox("Plot case",choices,format_func=lambda x:"Per-cut envelope across cases" if x is None else x,key="member_chart_case_"+sub)
    fields=(("av_web_mm2_mm","Shear each web"),("at_mm2_mm","Torsion each wall"),("web_combined_mm2_mm","Combined each web")) if sub in ("7.3 Shear Check","7.4 Torsion Check","7.5 Reinforcement") else (("v_cap_dc","Concrete shear cap"),("dimension_dc","Combined dimensions"))
    v=ordered_rows(r["rows"],[k for k,label in fields],case)
    fig=go.Figure()
    for field,label in fields:
        fig.add_scatter(x=[q["x_m"] for q in v],y=[q[field] for q in v],mode="lines+markers",name=label,
                        customdata=[[q["cut"],q["side"]] for q in v],hovertemplate="x=%{x:.4f} m · cut %{customdata[0]} %{customdata[1]}<br>%{y:.4f}<extra></extra>")
    steel=fields[0][0]=="av_web_mm2_mm"
    if not steel:fig.add_hline(y=1,line_dash="dash",line_color="#b76a29")
    fig.update_layout(xaxis_title="Station (m)",yaxis_title="Required steel (mm²/mm)" if steel else "Demand / limit",height=350,legend=dict(orientation="h",y=1.1),margin=dict(l=40,r=10,t=50,b=40))
    st.plotly_chart(fig,use_container_width=True,key="member_chart_"+sub)
    st.caption("Actual imported cuts, including distinct Before/After identities. Lines guide the eye; no coincident component or between-cut state inferred.")
    st.download_button("Download reviewed member rows (CSV)",pd.DataFrame(r["rows"]).to_csv(index=False).encode("utf-8-sig"),"member_shear_torsion_rows.csv","text/csv",key="member_csv_"+sub)

    with st.expander("Calculation scope and limitations"):
        st.write(f"Vc={r['vc_kn']:.2f} kN; Vn cap={r['vn_cap_kn']:.2f} kN; K={r['k']:.3f}; φ={r['phi']:.3f}; d={r['d_mm']:.1f} mm.")
        for note in r["limits"]:st.write("• "+note)
        st.write("Source SHA-256: "+r["source"]["sha256"])

def render_member_review(project,sub,epoch):
    st.warning("RESTRICTED MEMBER B-REGION REVIEW — NOT DRY-JOINT DESIGN OR FINAL CODE ACCEPTANCE. Local and lateral shear checks remain separate.")
    rec,status=current(project)
    if sub!="7.1 Basis":
        if rec:show_result(rec,sub)
        else:st.info(status+" — complete 7.1 Basis first.")
        return
    from core.workflow_inputs import saved_config
    from core.workflow_ui import edit_review
    old=rec["config"] if rec else saved_config(project,"member_shear_torsion_review")
    k=f"member_st_{epoch}"
    if not edit_review(project,rec,old,save,k):
        show_result(rec,sub);return
    st.caption("AASHTO LRFD 2020 Art. 5.12.5.3.8a-e — alternative segmental member shear/torsion procedure. Normal-weight concrete; symmetric single-cell, no torsion waiver, no assumed longitudinal PT credit.")
    if not project.get("joint_uls_source") or st.checkbox("Import / replace saved concrete-only ULS source",key=k+"_edit_source"):
        f=st.file_uploader("Dedicated concrete-only ULS workbook (member and joint)",type=["xlsx","xls"],key=k+"_file")
        if st.button("Import dedicated concrete-only ULS source",disabled=f is None,key=k+"_import"):
            try:
                a=read_csibridge_force_workbook(f.getvalue(),filename=f.name,stage="uls")
                if a.get("bridge_objects")!=[project["project"]["bridge_object"]]:raise ValueError("Bridge object mismatch.")
                project["joint_uls_source"]=a;st.success("Dedicated ULS source imported; verify force basis.")
            except (ValueError,TypeError,KeyError) as e:st.error(str(e))
    try:
        validate_concrete_uls_role(project,"dedicated");ex=source_extrema(project,"dedicated")
    except (ValueError,KeyError,TypeError) as e:
        st.info(str(e));return
    st.caption(f"{ex['filename']} · {ex['cases']} cases · {ex['cuts']} cuts · SHA {ex['sha256'][:12]}. CSI: Entire Bridge Section, Include Tendon Forces OFF, correct load-factor treatment of primary effective PT.")
    pair=audit_uls_pair(project)
    if pair["status"].startswith("PAIR COVERAGE MATCH"):st.info(pair["note"])
    else:st.warning(pair["status"]+" — "+pair["note"])
    if pair["cases"]:
        with st.expander("Paired ULS coverage by output case"):
            st.dataframe(pd.DataFrame(pair["cases"]),hide_index=True,use_container_width=True)
    k+="_"+context(project)[:14]
    st.write("Current review: **"+status+"**")
    st.caption("Geometry values below are reviewed bounds, not inferred from unrelated DXF. d = 0.8 h intentionally; real section h and code material input linked.")
    from core.workflow_inputs import member_geometry_proposal
    from core.design_autofill import common_proposal
    try:
        proposal=common_proposal(project,[project["joint_uls_source"]])
        geom=member_geometry_proposal(project)
    except (ValueError,KeyError,TypeError,ArithmeticError) as exc:
        st.info("Adopt matching Section 2 geometry: "+str(exc));return
    st.caption(geom["note"])
    with st.form(k+"_form"):
        c={}
        c["run_reference"]=st.text_input("Analysis / factored case and PT load-factor reference",old.get("run_reference",proposal["run"]["reference"]))
        c["geometry_reference"]=st.text_area("Uniform symmetric B-region and effective geometry reference",old.get("geometry_reference",proposal["geometry_reference"]+" "+geom["note"]))
        c["resistance_reference"]=st.text_input("Approved member resistance factor / design basis (not joint)",old.get("resistance_reference","AASHTO 2020 alternative segmental member screen; verify project-approved resistance factor."))
        c["fpc_reference"]=st.text_input("Minimum unfactored prestress-only compression basis",old.get("fpc_reference","No beneficial compression enhancement (fpc=0); verify nonnegative actual prestress-only compression throughout scope."))
        stations=sorted({float(r["Distance"]) for r in project["joint_uls_source"]["records"]})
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
        c["confirmed"]=st.checkbox("I verified the separate concrete-only force source, V2 vertical, all cases, primary effective PT at factor 1 exactly once without unqualified beneficial Vp, valid B-region bounds at and between cuts, symmetric direct shear split, single-cell plane-section assumption and fpc ≥ entered value. Exclude special joints, anchorage/deviators and D-regions.",value=False)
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
    if rec:show_result(rec)
