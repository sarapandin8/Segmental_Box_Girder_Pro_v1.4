"""Streamlit page for typical-joint independent-extrema demand review."""
import pandas as pd
import streamlit as st
from core.fea_results import read_csibridge_force_workbook
from core.dxf_geometry_review import current_record
from core.joint_envelope import source_extrema, context, save, current, source, geometry_reconciliation
from core.uls_source_roles import validate_concrete_uls_role
from core.shear_torsion_figures import ordered_rows

def table(rows):
    st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)

def show_result(record):
    r=record["result"];c=record["config"]
    st.markdown("### Saved calculation — "+r["status"])
    st.caption(f"{c['joint_type']} · {c['run_reference']} · {r['geometry']['drawing_reference']}")
    a,b,d=st.columns(3)
    a.metric("Required resistance / web",f"{r['demand_kn']:,.1f} kN")
    b.metric("Torsional shear flow",f"{r['qt_kn_m']:,.1f} kN/m")
    d.metric("Web keys L / R",f"{r['geometry']['left_keys']} / {r['geometry']['right_keys']}")
    table([{"Component":"Vertical shear","Expression":"g₂ |V₂|max / cos θ","Demand (kN)":r["f2_kn"]},
           {"Component":"Torsion","Expression":"|T|max Lweb / (2 Ao)","Demand (kN)":r["ft_kn"]},
           {"Component":"Lateral shear","Expression":"g₃ |V₃|max","Demand (kN)":r["f3_kn"]},
           {"Component":"Independent absolute sum","Expression":"F₂ + FT + F₃","Demand (kN)":r["demand_kn"]}])
    recon=r["geometry_reconciliation"]
    if recon["review_required"]:
        st.warning(f"CAD minus adopted section extent: width {recon['width_difference_mm']:+.1f} mm, depth {recon['depth_difference_mm']:+.1f} mm. Not necessarily inconsistent datum; resistance needs documented reconciliation.")
        if c.get("geometry_reconciliation_reference"):st.caption(c["geometry_reconciliation_reference"])
    a=r["numeric_audit"];g=a["local_governing"]
    st.markdown("#### Global envelope verification")
    st.caption(f"{a['case_cut_checks']:,} case/cut groups · {a['corner_checks']:,} component corners. Global demand remains the adopted screen; per-cut values are diagnostics only.")
    st.write(f"Largest local bound {g['bound_kn']:,.2f} kN at {g['case']}, x={g['x_m']:.4f} m, cut {g['cut']} {g['side']}; global reserve {a['global_margin_kn']:,.2f} kN.")
    import plotly.graph_objects as go
    case=st.selectbox("Joint demand plot case",[None]+sorted({z["case"] for z in a["rows"]}),format_func=lambda x:"Per-cut envelope across cases" if x is None else x,key="joint_audit_case")
    vals=ordered_rows(a["rows"],["bound_kn"],case)
    fig=go.Figure(go.Scatter(x=[z["x_m"] for z in vals],y=[z["bound_kn"] for z in vals],mode="lines+markers",name="Local diagnostic bound",customdata=[[z["cut"],z["side"]] for z in vals],hovertemplate="x=%{x:.4f} m · cut %{customdata[0]} %{customdata[1]}<br>%{y:.2f} kN<extra></extra>"))
    fig.add_hline(y=r["demand_kn"],line_dash="dash",line_color="#b76a29",annotation_text="Adopted global bound")
    fig.update_layout(xaxis_title="Station (m)",yaxis_title="Required force per web (kN)",height=320,margin=dict(t=30,b=40,l=40,r=10))
    st.plotly_chart(fig,use_container_width=True,key="joint_bound_chart")
    st.download_button("Download local joint bounds (CSV)",pd.DataFrame(a["rows"]).to_csv(index=False).encode("utf-8-sig"),"joint_demand_diagnostic.csv","text/csv")
    for key,label in (("contact","ULS"),("transfer_contact","Transfer"),("service_contact","Final service")):
        cr=r.get(key)
        if not cr:
            st.caption(f"{label}: no current app-calculated contact stress screen.")
            continue
        st.markdown(f"#### {label} gross-section normal stress screen")
        a,b,d=st.columns(3)
        a.metric("Minimum compression",f"{cr['min_mpa']:.3f} MPa")
        b.metric("Maximum compression",f"{cr['max_mpa']:.3f} MPa")
        d.metric("Screen","WITHIN INPUT LIMITS" if cr["screen_ok"] else "OUTSIDE LIMITS")
        st.caption(f"{cr['start_m']:.3f}–{cr['end_m']:.3f} m · {cr['included_cuts']}/{cr['total_cuts']} cuts · {cr['cases']} cases · reserve {cr['reserve_mpa']:.3f} MPa. Compression positive; negative = tension.")
        qa=cr["numeric_audit"]
        st.caption(f"Independent contact arithmetic: {qa['vertex_corner_checks']:,} vertex/corner checks · maximum difference {qa['max_difference_mpa']:.2e} MPa. Not nonlinear contact analysis.")
        table(cr["case_summary"])
        st.caption("Governing minimum: "+str({k:cr["min_governing"][k] for k in ("case","x_m","cut","side","mode")}))
        st.line_chart(pd.DataFrame(cr["per_cut"])[["x_m","min_mpa","max_mpa"]].set_index("x_m"))
    if r["resistance"]:
        t=r["resistance"]
        table([{"Web":side.title(),"Factored comparison resistance (kN)":t[side+"_kn"],"D/C":t[side+"_dc"]} for side in ("left","right")])
        if t["legacy"]:
            x=t["legacy"]
            st.caption(f"Legacy nominal key-only benchmark: {x['left_nominal_kn']:,.1f} / {x['right_nominal_kn']:,.1f} kN · φ={x['phi_key']:.3f} · group factor={x['eta_group']:.3f} · smooth friction = 0.")
        st.caption(f"Minimum confirmed compression: {t['min_compression_mpa']:.3f} MPa · capacity basis: {c['capacity_reference']}")
    else:st.info("No resistance / D/C is calculated until an independently supported resistance basis is supplied.")
    with st.expander("Limitations and calculation trace"):
        for v in r["limitations"]:st.write("• "+v)
        st.write("Source SHA-256: "+r["extrema"]["sha256"])
        st.write("Bound basis: "+c["bound_reference"])
        st.write("Review fingerprint: "+record["fingerprint"][:24])

def render_joint_envelope(project,epoch):
    k=f"joint_env_{epoch}"
    st.markdown("### Conservative typical-joint envelope")
    st.warning("REVIEW ONLY — no final design acceptance. Independent maxima replace a manual joint-by-joint demand table only for a fully bounded, uniform typical-joint scope.")
    rec,status=current(project)
    st.write("Saved result: **"+status+"**")
    from core.workflow_inputs import saved_config
    from core.workflow_ui import edit_review
    saved_c=saved_config(project,"joint_envelope_review")
    if not edit_review(project,rec,saved_c,save,k):
        show_result(rec);return
    if rec:show_result(rec)
    elif project.get("joint_envelope_review"):st.info("Previous result excluded from current design report. Recalculate after source or project changes.")
    st.markdown("#### 1. ULS force source")
    st.caption("Export Bridge Object Forces, Entire Bridge Section, Include Tendon Forces OFF, kN, m units. Include all governing factored cases and both Max/Min. Keep the existing flexure source unchanged.")
    if not project.get("joint_uls_source") or st.checkbox("Import / replace saved concrete-only ULS source",key=k+"_edit_source"):
        f=st.file_uploader("Dedicated concrete-only ULS workbook",type=["xlsx","xls"],key=k+"_file")
        if st.button("Import dedicated ULS source",disabled=f is None,key=k+"_import"):
            try:
                a=read_csibridge_force_workbook(f.getvalue(),filename=f.name,stage="uls")
                if a["bridge_objects"]!=[project["project"]["bridge_object"]]:raise ValueError("Bridge object mismatch.")
                project["joint_uls_source"]=a
                st.success("Dedicated source saved; confirmation is still required.")
            except Exception as e:st.error(str(e))
    choices=["existing"]+(["dedicated"] if project.get("joint_uls_source") else [])
    default=saved_c.get("source","dedicated" if "dedicated" in choices else "existing")
    choice=st.radio("Force source",choices,index=choices.index(default) if default in choices else 0,
                    format_func=lambda v:"Existing Section 5 ULS (preview unless verified concrete-only)" if v=="existing" else "Dedicated ULS (concrete-only export)",key=k+"_choice")
    if saved_c and choice!=saved_c.get("source"):
        # Keep geometry / criteria as proposals, do not reuse the old run identity.
        saved_c.pop("run_reference",None)
    try: x=source_extrema(project,choice)
    except Exception as e:st.info(str(e));return
    st.caption(f"{x['filename']} · {x['rows']:,} rows · {x['cases']} cases · {x['cuts']} cuts · imported extent {x['extent_m'][0]:.3f}–{x['extent_m'][1]:.3f} m · SHA {x['sha256'][:12]}")
    table([{"Component":a,"Absolute maximum":v["absolute"],"Signed":v["signed"],"Unit":"kN·m" if a=="T" else "kN","Case":v["case"],"Step":v["step"],"Station (m)":v["x_m"],"Cut":v["cut"],"Side":v["side"],"Excel row":v["row"]} for a,v in x["components"].items()])
    try: validate_concrete_uls_role(project,choice)
    except ValueError as e:
        st.warning(str(e))
        return
    keys,state=current_record(project,"shear_keys")
    if not keys or not keys["adopted_geometry"]:
        st.warning("Adopt actual drawing in 7.6 first. Project/drawing fc must match. Force maxima above are source preview only.")
        return
    w=next(v for v in keys["review"]["summary"] if v["type"]=="C")
    st.caption(f"Adopted web type C: {w['left']} L / {w['right']} R · nominal geometric base {w['base_area_mm2']/1e6:.4f} m² total · fc = {keys['review']['drawing_fc_mpa']} MPa.")
    recon=geometry_reconciliation(project,keys["review"])
    if recon["review_required"]:
        st.warning(f"CAD bounding width/depth {recon['cad_width_mm']:.1f}/{recon['cad_depth_mm']:.1f} mm versus adopted section {recon['section_width_mm']:.1f}/{recon['section_depth_mm']:.1f} mm. Confirm datum and geometry before resistance.")
    pts=keys["review"].get("void",[])
    void=0.
    if len(pts)>=3:
        void=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(pts,pts[1:]+pts[:1])))/2e6
        st.caption(f"CAD inner void area: {void:.4f} m² (candidate lower bound for Ao only if the single-cell shear-flow path encloses it throughout the typical scope). Full section depth: {keys['review']['depth_mm']/1000:.3f} m. Verify actual path, inclination, geometry and distribution.")
    # Bind widgets to current calculation sources. Reset confirmations on source changes.
    try: k+="_"+context(project,choice)[:12]
    except Exception as e:st.error(str(e));return
    from core.design_autofill import run_proposal
    rp=run_proposal(project,[source(project,choice)])
    # Existing member geometry is an editable candidate only; joint scope differs.
    member=(project.get("member_shear_torsion_review") or {}).get("config") or {}
    c=dict(source=choice)
    st.markdown("#### 2. Reviewed typical-joint bounds")
    st.caption("No need to enter each joint station if all typical joints have identical details and the bounds cover them. Special joints and construction stages require separate checks.")
    with st.form(k+"_form"):
        c["joint_type"]=st.selectbox("Joint type",["Choose joint type","match-cast dry","match-cast epoxy"],index=["Choose joint type","match-cast dry","match-cast epoxy"].index(saved_c.get("joint_type","Choose joint type")))
        c["run_reference"]=st.text_input("Analysis run / final prestress reference",saved_c.get("run_reference",rp["reference"]))
        c["source_confirmed"]=st.checkbox("I verified concrete-only resultants (Include Tendon Forces OFF), axis V2 vertical / V3 lateral, final prestress, primary PT contribution and all factored combinations/cut coverage including between cuts and concentrated actions.",value=False)
        a,b,d=st.columns(3)
        c["ao_min_m2"]=a.number_input("Minimum Ao (m²)",min_value=0.0,value=float(saved_c.get("ao_min_m2",member.get("ao_min_m2",void))),format="%.4f")
        c["web_length_max_m"]=b.number_input("Maximum web shear-flow path length (m)",min_value=0.0,value=float(saved_c.get("web_length_max_m",0)),format="%.4f")
        c["theta_max_deg"]=d.number_input("Maximum web inclination from vertical (deg)",min_value=0.0,max_value=89.0,value=float(saved_c.get("theta_max_deg",min(89.,max(0.,float(project["section"].get("web_inclination_deg",0)))))),format="%.3f")
        a,b=st.columns(2)
        c["g2"]=a.number_input("Upper bound vertical share per web g₂",min_value=.5,max_value=1.,value=float(saved_c.get("g2",1)),format="%.3f",help="0.5 only if supported by symmetric distribution; 1.0 takes the full vertical force per web but still requires a distribution bound.")
        c["g3"]=b.number_input("Upper bound lateral action coefficient g₃",min_value=0.,value=float(saved_c.get("g3",1)),format="%.3f",help="Review force-to-web transfer; 0 requires evidence. 1 is an initial suggestion, not a guaranteed bound.")
        c["bound_reference"]=st.text_area("Geometry / distribution / typical-joint scope reference",saved_c.get("bound_reference",f"Adopted 7.6 web key drawing; Section 2 stored inclination and candidate enclosed area. Verify all typical-joint path and distribution bounds."))
        c["bounds_confirmed"]=st.checkbox("I verified these lower/upper bounds, web force distribution, single-cell shear-flow model and uniform typical joint applicability; no slab-key global vertical credit.",value=False)
        st.markdown("#### 3. Joint contact stress")
        st.caption("Automatic review uses concrete-only P, M2, M3 at actual cuts in the uniform typical-joint interval. Full-span shear/torsion demand remains conservative; special joints outside the reviewed scope are excluded from contact verification. No extra Pe is added.")
        routes=["none","elastic_uls","external_verified"]
        c["contact_mode"]=st.radio("Contact evaluation route",routes,index=routes.index(saved_c.get("contact_mode","none")),format_func=lambda v:{"none":"Not evaluated (demand only)","elastic_uls":"App elastic ULS cut-bound screen","external_verified":"Independent verified joint-contact analysis"}[v])
        a,b=st.columns(2)
        stations=sorted({float(r["Distance"]) for r in source(project,choice)["records"]})
        c["contact_start_m"]=a.selectbox("Contact review start — actual cut station (m)",stations,index=stations.index(saved_c.get("contact_start_m")) if saved_c.get("contact_start_m") in stations else 0,format_func=lambda x:f"{x:.6f}")
        c["contact_end_m"]=b.selectbox("Contact review end — actual cut station (m)",stations,index=stations.index(saved_c.get("contact_end_m")) if saved_c.get("contact_end_m") in stations else len(stations)-1,format_func=lambda x:f"{x:.6f}")
        a,b=st.columns(2)
        signs=[0,-1,1]
        c["contact_m2_sign"]=a.selectbox("M2 stress sign",signs,index=signs.index(saved_c.get("contact_m2_sign",0)),format_func=lambda x:{0:"Choose",1:"+ M2 compresses left (negative x)",-1:"+ M2 compresses right (positive x)"}[x])
        c["contact_m3_sign"]=b.selectbox("M3 stress sign",signs,index=signs.index(saved_c.get("contact_m3_sign",0)),format_func=lambda x:{0:"Choose",1:"+ M3 compresses bottom (negative y)",-1:"+ M3 compresses top (positive y)"}[x])
        a,b,d=st.columns(3)
        c["contact_reserve_mpa"]=a.number_input("Reviewed stress bound reserve (MPa)",min_value=0.,value=float(saved_c.get("contact_reserve_mpa",0)),format="%.3f")
        c["uls_min_mpa"]=b.number_input("Required ULS compression min (MPa)",min_value=0.,value=float(saved_c.get("uls_min_mpa",0)),format="%.3f")
        c["uls_max_mpa"]=d.number_input("Approved ULS compression max (MPa)",min_value=0.,value=float(saved_c.get("uls_max_mpa",0)),format="%.3f")
        c["contact_geometry_reference"]=st.text_area("Contact section / axes / interval / limits / between-cut reserve evidence",saved_c.get("contact_geometry_reference",""))
        c["contact_geometry_confirmed"]=st.checkbox("For app stress screen: verified tension-positive P, gross net concrete polygon applicable to all typical joints, moment datum at centroid, axis signs, limits and reserve covering between-cut/local effects; separate special joints, no unmodeled opening.",value=False)
        c["external_contact_reference"]=st.text_area("Independent verified contact analysis reference (external route only)",saved_c.get("external_contact_reference",""))
        c["review_transfer_contact"]=st.checkbox("Also screen transfer joint contact using current Section 5 transfer force source",value=saved_c.get("review_transfer_contact",False))
        a,b=st.columns(2)
        c["transfer_min_mpa"]=a.number_input("Required transfer compression min (MPa)",min_value=0.,value=float(saved_c.get("transfer_min_mpa",0)),format="%.3f")
        c["transfer_max_mpa"]=b.number_input("Approved transfer compression max (MPa)",min_value=0.,value=float(saved_c.get("transfer_max_mpa",0)),format="%.3f")
        c["transfer_reference"]=st.text_area("Transfer-stage cases / actual concrete age / contact limits reference",saved_c.get("transfer_reference",""))
        c["transfer_source_confirmed"]=st.checkbox("Confirmed transfer concrete-only force source, actual transfer prestress and material age, signs, applicable limits and full typical scope. This does not verify every erection stage.",value=False)
        c["review_service_contact"]=st.checkbox("Also screen final service joint contact using current Section 5 SLS force source",value=saved_c.get("review_service_contact",False))
        a,b=st.columns(2)
        c["service_min_mpa"]=a.number_input("Required final-service compression min (MPa)",min_value=0.,value=float(saved_c.get("service_min_mpa",0)),format="%.3f")
        c["service_max_mpa"]=b.number_input("Approved final-service compression max (MPa)",min_value=0.,value=float(saved_c.get("service_max_mpa",0)),format="%.3f")
        c["service_reference"]=st.text_area("Final service load combinations / contact limits reference",saved_c.get("service_reference",""))
        c["service_source_confirmed"]=st.checkbox("Confirmed final service concrete-only force source, current prestress, signs, applicable contact limits and full typical scope.",value=False)
        st.markdown("#### 4. Optional resistance comparison")
        st.caption("Dry joints are outside the current AASHTO LRFD 2020 detailing route. Legacy Guide 1999 key-only comparison is permitted here only as a separately documented benchmark; it is not code acceptance.")
        modes=["none","external","legacy_dry"]
        c["resistance_mode"]=st.radio("Resistance basis",modes,index=modes.index(saved_c.get("resistance_mode","none")),format_func=lambda v:{"none":"Demand only","external":"Independently established factored web resistance","legacy_dry":"Dry joint — legacy Guide 1999 key-only benchmark (no smooth friction)"}[v])
        a,b,d=st.columns(3)
        c["min_compression_mpa"]=a.number_input("Minimum confirmed contact compression (MPa) — external route only",min_value=0.,value=float(saved_c.get("min_compression_mpa",0)),format="%.3f")
        c["left_r_kn"]=b.number_input("External factored resistance LEFT (kN)",min_value=0.,value=float(saved_c.get("left_r_kn",0)))
        c["right_r_kn"]=d.number_input("External factored resistance RIGHT (kN)",min_value=0.,value=float(saved_c.get("right_r_kn",0)))
        a,b=st.columns(2)
        c["phi_key"]=a.number_input("Legacy key resistance φ (approved)",min_value=0.,max_value=1.,value=float(saved_c.get("phi_key",0)),format="%.3f")
        c["eta_group"]=b.number_input("Legacy group factor η (approved)",min_value=0.,max_value=1.,value=float(saved_c.get("eta_group",0)),format="%.3f")
        a,b=st.columns(2)
        gl=w["base_width_mm"]*w["base_height_mm"]*w["left"]/1e6;gr=w["base_width_mm"]*w["base_height_mm"]*w["right"]/1e6
        c["left_effective_area_m2"]=a.number_input("Effective LEFT key failure area (m²)",min_value=0.,max_value=gl,value=min(gl,float(saved_c.get("left_effective_area_m2",0))),format="%.6f")
        c["right_effective_area_m2"]=b.number_input("Effective RIGHT key failure area (m²)",min_value=0.,max_value=gr,value=min(gr,float(saved_c.get("right_effective_area_m2",0))),format="%.6f")
        st.caption(f"Geometric upper bounds only: L {gl:.6f}, R {gr:.6f} m². Effective area requires independent evidence; no automatic full-area credit.")
        c["effective_area_reference"]=st.text_area("Effective key failure-plane area / engagement basis",saved_c.get("effective_area_reference",""))
        if recon["review_required"]:
            c["geometry_reconciliation_reference"]=st.text_area("CAD vs section extent / datum reconciliation evidence (required for resistance)",saved_c.get("geometry_reconciliation_reference",""))
        c["capacity_reference"]=st.text_area("Project-approved joint basis / method / factors / contact evidence",saved_c.get("capacity_reference",""))
        c["contact_confirmed"]=st.checkbox("For resistance comparison: I verified continuous contact/no opening at the minimum compression, coverage of both shear directions and all included actions, group effects and project approval (including dry-joint departure where applicable).",value=False)
        submit=st.form_submit_button("Calculate and save typical-joint envelope",type="primary")
    if submit:
        try:
            save(project,c)
            st.rerun()
        except Exception as e:st.error(str(e))
