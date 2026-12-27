"""Automatic release independent of imported SLS/ULS workbooks."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from core.transfer_auto import current,save,_inputs,KEY,LIMITATIONS,comparison_cases
from core.principal_tension import preset_limit

def render(project,epoch):
    st.markdown("### Automatic transfer — web principal tension")
    st.caption("Optional calculation from the current Section 4.6 release ledger; no new CSiBridge export. It does not replace or edit imported forces.")
    result,status=current(project)
    from core.dashboard_review_ui import observe
    observe(project,"auto",result,status)
    try:
        loss,cfg,basis,g,model,q=_inputs(project)
    except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError) as e:
        st.info("Automatic route unavailable: "+str(e))
        return
    L=loss["span_m"];old=project.get(KEY,{}).get("config",{})
    former=project.get("sls_elastic_review",{}).get("config",{}).get("principal_tension") or {}
    key=f"transfer_auto_{epoch}_{loss['input_fingerprint'][:12]}"
    a,b,c,d=st.columns(4)
    a.metric("Actual profile extent",f"{L:.3f} m")
    b.metric("Uniform self-weight",f"{q:.2f} kN/m")
    c.metric("Release Pe (path average)",f"{loss['release_pe_kn']:,.1f} kN")
    d.metric("Release age",f"{cfg['jack_age_days']:.1f} d")
    st.caption("These values are linked, not separately entered. The automatic method uses the spatial tendon force, not the mean Pe at every cut.")
    from core.workflow_ui import edit_review
    if edit_review(project,result,old,save,key):
        with st.expander("Automatic release assumptions and reviewed intervals",expanded=not bool(result)):
            regions=st.text_input("Reviewed B-region intervals (m; start:end, comma separated)",",".join(f"{float(a):g}:{float(b):g}" for a,b in old.get("ranges",[])),placeholder="e.g. 1:2, 4:10 (actual reviewed regions only)",key=key+"_ranges")
            st.caption("Only these intervals are evaluated. Exclude anchorage, diaphragm, deviator, joint/local discontinuities and unmodeled construction regions; endpoints refer to confirmed bearing axes.")
            default_t=old.get("tmin_mm",former.get("tmin_mm") or float(project["section"].get("t_web_m",0))*1000 or None)
            a,b,c=st.columns(3)
            t=a.number_input("Minimum effective web thickness (mm)",min_value=0.,value=default_t,key=key+"_t")
            sy=b.number_input("Transverse tensile upper bound (MPa)",min_value=0.,value=old.get("transverse_mpa",former.get("transverse_mpa")),key=key+"_sy")
            extra=c.number_input("Other absolute shear upper bound (MPa)",min_value=0.,value=old.get("other_tau_mpa",former.get("other_tau_mpa")),key=key+"_tau")
            st.caption("Web thickness is a candidate linked from existing inputs, not automatically verified. Review effective deductions and supplemental stresses. Enter zero only with documented basis.")
            routes=["aashto_2020_normal_weight","manual"]
            route=st.radio("Transfer principal criterion",routes,index=routes.index(old.get("limit_source",routes[0])) if old.get("limit_source",routes[0]) in routes else 0,format_func=lambda x:"AASHTO normal-weight early-age screen" if x==routes[0] else "Manual criterion / demand only",horizontal=True,key=key+"_route")
            nw=False;lim=None;lref=""
            if route==routes[0]:
                nw=st.checkbox("Normal-weight concrete confirmed; use actual fci for conservative early-age screen",value=old.get("normal_weight_confirmed",False),key=key+"_nw")
                if nw:
                    try:st.metric("Computed principal tension limit",f"{preset_limit(project,'transfer',True)['limit_mpa']:.3f} MPa")
                    except ValueError as e:st.warning(str(e))
            else:
                lim=st.number_input("Approved transfer tension limit (MPa)",min_value=0.,value=old.get("limit_mpa"),key=key+"_lim")
                lref=st.text_input("Transfer criterion reference",old.get("limit_reference",""),key=key+"_limref")
            ref=st.text_area("Actual bearing/geometry, release load history, effective thickness and supplemental stress/criterion reference",old.get("reference",""),key=key+"_ref")
            ccases=[""]+comparison_cases(project,L)
            compare_case="";compare_confirmed=False
            if len(ccases)>1:
                compare_case=st.selectbox("Optional existing CSiBridge transfer case for comparison",ccases,index=ccases.index(old.get("compare_case","")) if old.get("compare_case","") in ccases else 0,format_func=lambda z:z or "No comparison / no re-import",key=key+"_compare")
                if compare_case:
                    compare_confirmed=st.checkbox("Confirmed same actual self-weight-only release and concrete-only resultants (Include Tendon Forces OFF), tension-positive P, V2 vertical, M3 vertical-plane bending; same station/cut-side reference.",key=key+"_compare_confirm")
            conf=st.checkbox("I confirm released simply supported span; profile endpoints coincide with support axes; one transverse centreline and symmetric tendon forces; centred uniform self-weight only, no other loads or restraint; the entered B-region intervals, both web thicknesses, actual stage/strength and supplemental stress bounds are applicable. Separate D-region and construction-stage design.",key=key+"_conf")
            if st.button("Calculate and save automatic transfer screen",key=key+"_save"):
                try:
                    ranges=[[float(v.strip()) for v in item.split(":")] for item in regions.split(",") if item.strip()]
                    result=save(project,dict(confirmed=conf,reference=ref,ranges=ranges,tmin_mm=t,transverse_mpa=sy,other_tau_mpa=extra,
                        limit_source=route,normal_weight_confirmed=nw,limit_mpa=lim,limit_reference=lref,compare_case=compare_case,compare_confirmed=compare_confirmed))
                    status="AUTOMATIC TRANSFER SCREEN CURRENT"
                    observe(project,"auto",result,status)
                    st.success("Automatic release calculation saved separately from imported results.")
                except (ValueError,TypeError,KeyError,ArithmeticError,AttributeError) as e:st.error(str(e))
    st.caption("Saved result: "+status)
    if not result:return
    gov=result["governing"];a,b,c=st.columns(3)
    a.metric("Principal stress upper bound",f"{gov['principal_mpa']:.3f} MPa")
    b.metric("D/C","—" if gov["dc"] is None else f"{gov['dc']:.3f}")
    c.metric("Reviewed length",f"{result['covered_m']:.3f} / {L:.3f} m")
    st.write(result["status"]+f" · governing interval {gov['start_m']:.3f}–{gov['end_m']:.3f} m")
    rows=result["rows"]
    fig=go.Figure()
    for region in sorted({v["region"] for v in rows}):
        rr=[v for v in rows if v["region"]==region]
        # Show each closed interval bound; never connect across excluded zones.
        xx=[x for v in rr for x in (v["start_m"],v["end_m"],None)]
        yy=[y for v in rr for y in (v["principal_mpa"],v["principal_mpa"],None)]
        fig.add_trace(go.Scatter(x=xx,y=yy,mode="lines",name=f"Region {region}",connectgaps=False))
    if result["limit_mpa"] is not None:fig.add_hline(y=result["limit_mpa"],line_dash="dash",line_color="#D97706")
    fig.update_layout(height=340,xaxis_title="Station (m)",yaxis_title="Principal tension bound (MPa)")
    st.plotly_chart(fig,use_container_width=True,key=key+"_chart")
    frame=pd.DataFrame([{k:v for k,v in a.items() if k!="tendon_trace"} for a in rows])
    with st.expander("Governing interval resultant and tendon traces"):
        st.dataframe(pd.DataFrame([{"Component":k,"Value":v} for k,v in gov.items() if k!="tendon_trace"]),hide_index=True)
        st.dataframe(pd.DataFrame(gov["tendon_trace"]),hide_index=True)
    st.download_button("Download automatic transfer intervals CSV",frame.to_csv(index=False).encode("utf-8-sig"),"automatic_transfer_intervals.csv","text/csv",key=key+"_csv")
    cp=result.get("comparison")
    if cp:
        with st.expander("Existing CSiBridge case comparison — diagnostic only",expanded=True):
            st.caption(f"{cp['case']} · {len(cp['rows'])}/{cp['source_rows']} matching source rows · {cp['filename']}")
            st.dataframe(pd.DataFrame(cp["rows"]),hide_index=True)
            st.caption(cp["note"])
            st.download_button("Download CSI comparison CSV",pd.DataFrame(cp["rows"]).to_csv(index=False).encode("utf-8-sig"),"automatic_transfer_CSI_comparison.csv","text/csv",key=key+"_compcsv")
    for note in LIMITATIONS:st.caption(note)
