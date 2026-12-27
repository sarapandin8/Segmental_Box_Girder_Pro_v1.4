"""Section 9: explicit workbook mapping, signed displacement and criterion review."""
from hashlib import sha256
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from core.deflection_review import ROLES, read_excel, parse_source, store_source, current, save, digest

def summary_rows(r):
    return [{"Case":z["case"],"Role":ROLES[z["role"]],"Downward max (mm)":z["down_mm"],"Upward max (mm)":z["up_mm"],"Down x (m)":z["governing_down"]["x_m"] if z["down_mm"]>0 else None,"Up x (m)":z["governing_up"]["x_m"] if z["up_mm"]>0 else None,"Sample count":len(z["rows"]),"LL D/C":z["dc"]} for z in r["results"]]

def _chart(z,r):
    rows=z["rows"];x=[a["x_m"] for a in rows];lo=[a["review_lo_mm"] for a in rows];hi=[a["review_hi_mm"] for a in rows]
    fig=go.Figure()
    fig.add_scatter(x=x,y=lo,mode="lines+markers",name="Lower bound",line=dict(color="#174a9c",width=1.5),marker=dict(size=4),customdata=[a["lo_row"] for a in rows],hovertemplate="Station %{x:.4f} m<br>%{y:.3f} mm<br>Response row %{customdata}<extra></extra>")
    if lo!=hi:
        fig.add_scatter(x=x,y=hi,mode="lines+markers",name="Upper bound",fill="tonexty",fillcolor="rgba(185,229,241,.65)",line=dict(color="#174a9c",width=1.5),marker=dict(size=4),customdata=[a["hi_row"] for a in rows],hovertemplate="Station %{x:.4f} m<br>%{y:.3f} mm<br>Response row %{customdata}<extra></extra>")
    if r["config"]["basis"]=="chord":
        for kind in ("lo","hi"):
            raw=[a[kind+"_mm"] for a in rows]
            if kind=="hi" and raw==[a["lo_mm"] for a in rows]:continue
            fig.add_scatter(x=x,y=raw,mode="lines",name="Raw "+("minimum" if kind=="lo" else "maximum"),visible="legendonly",line=dict(color="#777",dash="dot",width=1))
    fig.add_hline(y=0,line_color="#444",line_width=1)
    if z["role"]=="live":
        fig.add_hline(y=-r["limit_mm"],line_color="#df8331",line_dash="dash",annotation_text="Downward limit")
        if r["config"]["direction"]=="absolute":fig.add_hline(y=r["limit_mm"],line_color="#df8331",line_dash="dash",annotation_text="Upward limit")
    else:
        for a in r.get("stage_comparisons",[]):
            if (a["role"],a["case"])==(z["role"],z["case"]) and a["limit_mm"] is not None:
                fig.add_hline(y=a["limit_mm"]*(1 if a["direction"]=="up" else -1),line_color="#df8331",line_dash="dash",annotation_text=a["direction"].title()+"ward stage limit")
    fig.update_layout(template="plotly_white",height=365,margin=dict(l=65,r=25,t=35,b=55),xaxis_title="Station from confirmed origin (m)",yaxis_title="Vertical displacement (mm; up +)",legend=dict(orientation="h",y=1.1))
    st.plotly_chart(fig,use_container_width=True,key="defl_plot_"+digest([z["role"],z["case"]])[:16])

def show_result(r,roles=None,details=True):
    st.subheader(r["status"])
    audit=r["numeric_audit"]
    st.caption(f"Independent arithmetic cross-check: {audit['sample_checks']:,} samples / {audit['corner_checks']:,} ordinate combinations; max difference {audit['max_abs_error_mm']:.2e} mm.")
    if r["config"]["basis"]=="chord":st.caption("Click the gray raw series in the legend to compare original displacement with reviewed support-relative bounds. These are not simultaneous envelope shapes.")
    cols=st.columns(3)
    cols[0].metric("Entered LL limit",f"{r['limit_mm']:.2f} mm")
    cols[1].metric("Governing LL D/C",f"{r['governing_dc']:.3f}")
    cols[2].metric("Governing LL case",r["governing_case"])
    zs=[z for z in r["results"] if roles is None or z["role"] in roles]
    if not zs:st.info("No source for this stage.");return
    table=[s for s in summary_rows(r) if roles is None or s["Role"] in [ROLES[k] for k in roles]]
    st.dataframe(pd.DataFrame(table),hide_index=True,use_container_width=True)
    if roles is None or "permanent" in roles:
        if not r["permanent_available"]:st.info("Final sustained camber not imported. Final total service is not a substitute.")
    checks=[a for a in r.get("stage_comparisons",[]) if roles is None or a["role"] in roles]
    if checks:
        st.markdown("**Stage displacement / camber criteria**")
        st.dataframe(pd.DataFrame([{"Role":ROLES[a["role"]],"Case":a["case"],"Direction":a["direction"],"Demand (mm)":a["demand_mm"],"Limit (mm)":a["limit_mm"],"D/C":a["dc"],"Station (m)":a["x_m"],"Source row":a["source_row"],"Status":a["status"],"Reference":a["reference"]} for a in checks]),hide_index=True,use_container_width=True)
        st.caption("Each direction checked only against its separately entered criterion. Blank limits are not passes; total service is not final sustained camber.")
    for z in zs:
        st.markdown(f"#### {ROLES[z['role']]} — {z['case']}")
        _chart(z,r)
        st.caption(f"{z['filename']} / {z['sheet']} · {len(z['rows'])}/{z['raw_stations']} actual stations · max gap {z['gap_m']:.3f} m. Lines guide the eye, not interpolated checks.")
        if details:
            with st.expander("Signed station and source-row trace"):
                st.dataframe(pd.DataFrame([{"Support":name,"Station (m)":z[k]["x_m"],"Raw min (mm)":z[k]["lo_mm"],"Raw max (mm)":z[k]["hi_mm"],"Min Excel row":z[k]["lo_row"],"Max Excel row":z[k]["hi_row"]} for name,k in (("Left","left"),("Right","right"))]),hide_index=True,use_container_width=True)
                st.dataframe(pd.DataFrame(z["rows"]),hide_index=True,use_container_width=True)
                st.write("Original workbook SHA-256: "+z["sha256"])
            st.download_button("Download station trace CSV",pd.DataFrame(z["rows"]).to_csv(index=False).encode(),file_name=f"deflection_{digest([z['role'],z['case']])[:10]}.csv",mime="text/csv",key="defl_csv_"+digest([z["role"],z["case"]])[:16])
    with st.expander("Method and limitations"):
        for n in r["limitations"]:st.write(n)

def _import(p,k):
    st.markdown("#### Import displacement case")
    st.markdown("[CSI help — Bridge Object Response Display](https://docs.csiamerica.com/help-files/csibridge/Home_tab/Display_panel/Show_Bridge_Forces_Stresses.htm). In the bridge response plot, select **Displacement → Vertical**, the intended response line and case, then Export to Excel. Prefer actual section-cut samples including bearing-center stations. Use Max/Min for multivalued cases. Do not export only an extreme or a combined stress/force table.")
    st.caption("One case and response line per mapped row range. The exact CSiBridge 2017 workbook layout has not yet been supplied; explicit column mapping avoids assuming its format. Do not combine unrelated response lines or repeated cuts.")
    f=st.file_uploader("Displacement Excel workbook",type=["xlsx","xls"],key=k+"_file")
    if f is None:return
    raw=f.getvalue();fk=k+"_"+sha256(raw).hexdigest()[:12]
    try:
        names=read_excel(raw,f.name);sheet=st.selectbox("Worksheet",names,key=fk+"_sheet")
        data=read_excel(raw,f.name,sheet)
        if len(data)<4:raise ValueError("Not enough rows for displacement review.")
    except ValueError as e:st.error(str(e));return
    fk+="_"+digest(sheet)[:8]
    st.dataframe(pd.DataFrame([[str(v) for v in row] for row in data[:12]],index=range(1,min(len(data),12)+1)),use_container_width=True)
    a,b,c=st.columns(3)
    header=a.number_input("Header row (Excel)",1,len(data)-3,1,step=1,key=fk+"_header")
    first=b.number_input("First numeric row",header+1,len(data),header+1,step=1,key=fk+f"_first_{header}")
    last=c.number_input("Last numeric row",first,len(data),len(data),step=1,key=fk+f"_last_{first}")
    labels={i:f"{i+1}: {v}" for i,v in enumerate(data[header-1])}
    mode=st.radio("Response table shape",["single","wide","long"],format_func=lambda x:{"single":"One signed response per station","wide":"Min / Max columns","long":"Min / Max step rows"}[x],key=fk+"_mode")
    def opt(label,key,hints=()):
        values=list(labels)
        defaults=[i for i,v in labels.items() if any(h in str(data[header-1][i]).lower() for h in hints)]
        return st.selectbox(label,[None]+values,index=values.index(defaults[0])+1 if len(defaults)==1 else 0,format_func=lambda x:"Select column" if x is None else labels[x],key=fk+f"_{header}_{key}")
    m=dict(header_row=int(header),first_row=int(first),last_row=int(last),mode=mode)
    m["station"]=opt("Station column","station",("distance","station"))
    if mode=="wide":
        m["low"]=opt("Minimum response column","low",("minimum","min"))
        m["high"]=opt("Maximum response column","high",("maximum","max"))
    else:
        m["value"]=opt("Signed vertical displacement column","value",("vertical","displacement","u3"))
        if mode=="long":m["step"]=opt("Min / Max step column","step",("step type","steptype"))
    a,b,c=st.columns(3)
    m["station_unit"]=a.selectbox("Station unit",["m","mm"],index=None,key=fk+"_sunit")
    m["value_unit"]=b.selectbox("Displacement unit",["mm","m"],index=None,key=fk+"_vunit")
    m["up_sign"]=c.selectbox("Meaning of positive displacement",[1,-1],index=None,format_func=lambda x:"Upward +" if x==1 else "Downward +",key=fk+"_sign")
    role=st.selectbox("Physical load role",list(ROLES),index=None,format_func=ROLES.get,key=fk+"_role")
    case=st.text_input("Actual exported CSI case / combination name",key=fk+"_case")
    previous=p.get("deflection_sources",[])
    prior=previous[0] if previous else {}
    bridge=st.text_input("Bridge object as exported",value=str(p["project"].get("bridge_object","")),key=fk+"_bridge")
    run=st.text_input("Model / analysis run reference",value=prior.get("run",""),key=fk+"_run")
    line=st.text_input("Vertical response location / line (e.g. entire section, bottom center)",value=prior.get("line",""),key=fk+"_line")
    st.caption("Bridge, run and line may be suggested from the active project / prior import; verify against the actual export.")
    ref=st.text_area("Source settings, coordinate basis and exact load composition / dynamic factor reference",key=fk+"_ref")
    m["confirmed"]=st.checkbox("I verified the selected rows, true vertical component, station origin, units, sign, exact physical load role, data coverage and run. Live role includes only the incremental railway live action + required dynamic effect, once.",key=fk+"_confirmed")
    if st.button("Map and adopt displacement source",key=fk+"_adopt"):
        try:
            s=parse_source(raw,f.name,sheet,m,role,case,bridge,run,line,ref)
            store_source(p,s);st.success(f"Saved {case}: {len(s['records'])} stations; review basis must be confirmed.")
        except (ValueError,TypeError,KeyError,ArithmeticError) as e:st.error(str(e))

def render_deflection_review(p,sub,epoch):
    k=f"defl_{epoch}"
    st.warning("SAMPLED DISPLACEMENT REVIEW — not a time-dependent structural analysis or full railway serviceability check.")
    r,status=current(p)
    from core.dashboard_review_ui import observe
    observe(p,"deflection",r,status)
    if sub!="9.1 Criteria":
        if r:
            roles={"transfer","permanent","service"} if sub=="9.2 Camber" else {"live"} if sub=="9.3 Live Load Deflection" else None
            show_result(r,roles)
        else:st.info(status+" — complete Section 9.1.")
        return
    from core.workflow_inputs import saved_config
    from core.workflow_ui import edit_review
    old=saved_config(p,"deflection_review")
    if not edit_review(p,r,old,save,k):
        show_result(r,details=False);return
    ss=p.get("deflection_sources",[])
    if not ss or st.checkbox("Import / update displacement sources",key=k+"_edit_sources"):
        _import(p,k)
        ss=p.get("deflection_sources",[])
    if not ss:st.info("Import transfer, final total service and incremental live + impact cases. Optional: final sustained cases for net camber.");return
    st.markdown("#### Saved displacement sources")
    st.dataframe(pd.DataFrame([{"Role":ROLES[s["role"]],"Case":s["case"],"Workbook":s["filename"],"Run":s["run"],"Line":s["line"],"Extent (m)":f"{s['records'][0]['x_m']:.4f}–{s['records'][-1]['x_m']:.4f}","Stations":len(s["records"]),"SHA":s["sha256"][:12]} for s in ss]),hide_index=True,use_container_width=True)
    remove=st.selectbox("Remove a source (if incorrect)",[None]+list(range(len(ss))),format_func=lambda x:"Select source" if x is None else f"{ROLES[ss[x]['role']]} — {ss[x]['case']}",key=k+"_remove_select")
    if st.button("Remove selected source",disabled=remove is None,key=k+"_remove"):
        p["deflection_sources"]=[s for i,s in enumerate(ss) if i!=remove];st.rerun()
    st.write("Current review: **"+status+"**")
    stations=sorted(set.intersection(*[{a["x_m"] for a in s["records"]} for s in ss]))
    if len(stations)<2:st.error("No common actual support stations among sources. Re-export compatible samples.");return
    ck=k+"_"+digest([s["fingerprint"] for s in ss])[:12]
    st.caption("Saved run and response line are reused. Full common station extent is a proposed bearing-to-bearing length only; verify actual bearing axes, design span and approved limit. No reference-model limit is adopted.")
    with st.form(ck+"_criteria"):
        c={}
        c["run"]=st.text_input("Confirmed same model / analysis run reference",old.get("run",ss[0]["run"]))
        c["line"]=st.text_input("Confirmed same vertical response line",old.get("line",ss[0]["line"]))
        a,b=st.columns(2)
        c["start_m"]=a.selectbox("Actual left bearing station (m)",[None]+stations,index=stations.index(old["start_m"])+1 if old.get("start_m") in stations else 1)
        c["end_m"]=b.selectbox("Actual right bearing station (m)",[None]+stations,index=stations.index(old["end_m"])+1 if old.get("end_m") in stations else len(stations))
        c["design_span_m"]=a.number_input("Effective design span for deflection limit (m)",min_value=0.,value=float(old.get("design_span_m",stations[-1]-stations[0])),format="%.4f")
        c["max_gap_m"]=b.number_input("Maximum engineer-approved sample gap (m)",min_value=0.,value=float(old.get("max_gap_m",0.)),format="%.4f")
        c["geometry_reference"]=st.text_area("Support station mapping, response line and design span evidence",old.get("geometry_reference",f"Imported common station extent {stations[0]:.4f}–{stations[-1]:.4f} m; verify actual support axes and limit span."))
        bases={"chord":"Subtract actual support chord (independent bound for envelopes)","already_relative":"Source already relative to verified support chord","absolute":"Absolute displacement from confirmed analysis datum"}
        c["basis"]=st.selectbox("Project criterion displacement datum",list(bases),index=list(bases).index(old["basis"]) if old.get("basis") in bases else None,format_func=bases.get)
        c["coverage_reference"]=st.text_area("Sampling and case coverage reference (all relevant actual cases)",old.get("coverage_reference","Saved mapped displacement workbooks; verify all relevant case and station coverage."))
        c["load_reference"]=st.text_area("Transfer, final sustained/service and live-load-only composition / final analysis PT basis",old.get("load_reference","Saved explicitly mapped source roles; confirm actual load composition and final prestress run."))
        a,b=st.columns(2)
        c["limit_mode"]=a.selectbox("Project live-load criterion",["ratio","mm"],index=["ratio","mm"].index(old["limit_mode"]) if old.get("limit_mode") in ("ratio","mm") else None,format_func=lambda x:"L / denominator" if x=="ratio" else "Explicit limit (mm)")
        c["limit_value"]=b.number_input("Limit denominator N or limit mm",min_value=0.,value=float(old.get("limit_value",0.)),format="%.4f")
        c["direction"]=st.selectbox("Live-load criterion direction",["absolute","downward"],index=["absolute","downward"].index(old["direction"]) if old.get("direction") in ("absolute","downward") else None,format_func=lambda x:"Maximum absolute displacement" if x=="absolute" else "Maximum downward displacement")
        c["limit_reference"]=st.text_area("Approved railway/project design criterion reference (no automatic L/800)",old.get("limit_reference",""))
        with st.expander("Optional transfer, final sustained and total service limits"):
            st.caption("Enter maximum upward/downward magnitude in mm for the actual case on the selected displacement datum. Leave each unchecked direction blank; no default railway criterion.")
            prior={(a["role"],a["case"]):a for a in old.get("stage_limits",[])}
            c["stage_limits"]=[]
            for i,ss0 in enumerate(ss):
                role,case=ss0["role"],ss0["case"]
                if role=="live":continue
                prev=prior.get((role,case),{})
                st.write(ROLES[role]+" — "+case)
                a,b,d=st.columns([1,1,2])
                up=a.number_input("Upward max (mm)",min_value=0.,value=prev.get("up_mm"),key=f"{ck}_up_{i}")
                down=b.number_input("Downward max (mm)",min_value=0.,value=prev.get("down_mm"),key=f"{ck}_down_{i}")
                ref=d.text_input("Applicable limit reference",prev.get("reference",""),key=f"{ck}_ref_{i}")
                c["stage_limits"].append(dict(role=role,case=case,up_mm=up,down_mm=down,reference=ref))
        c["confirmed"]=st.checkbox("I verified the support/chord datum, actual project limit and span, all required load cases and correct dynamic factor, adequate samples and actual final analysis basis. No independent total-minus-permanent subtraction or additional prestress displacement.")
        go_button=st.form_submit_button("Calculate and save displacement review",type="primary")
    if go_button:
        try:save(p,c);st.rerun()
        except (ValueError,TypeError,KeyError,ArithmeticError) as e:st.error(str(e))
    if r:show_result(r,details=False)
