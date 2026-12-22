"""Streamlit presentation of isolated drawing-geometry review sources."""
import csv
from io import StringIO
from hashlib import sha256
from collections import Counter
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from core.dxf_geometry_review import (
    current_record, save_review, rebar_review, shear_key_review, adoption_blockers,
)

COLORS={"A":"#c78b32","B":"#3479b9","C":"#17876c","D":"#8057ba"}
def _table(rows):
    st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)

def _figure(r):
    f=go.Figure()
    for name,key in [("Section outline","outer"),("Void outline","void")]:
        p=r[key]
        if p:
            p=p+[p[0]]
            f.add_trace(go.Scatter(x=[a[0] for a in p],y=[a[1] for a in p],mode="lines",name=name,line=dict(color="#344d62",width=1.8),hoverinfo="skip"))
    if r["kind"]=="shear_keys":
        for k,col in COLORS.items():
            for i,v in enumerate([v for v in r["keys"] if v["type"]==k]):
                p=v["tip_polygon"]+[v["tip_polygon"][0]]
                f.add_trace(go.Scatter(x=[a[0] for a in p],y=[a[1] for a in p],mode="lines",fill="toself",fillcolor=col,line=dict(color=col,width=1),name=f"Type {k}",legendgroup=k,showlegend=i==0,hovertemplate=f"Type {k} {v['side']}<br>{v['tip_trace']}<extra></extra>"))
    else:
        colors=["#3378b8","#845ab8","#1b8d6c","#c47c2e","#76808a"]
        for i,(zone,_) in enumerate(sorted(Counter(v["zone"] for v in r["points"]).items())):
            rows=[v for v in r["points"] if v["zone"]==zone]
            f.add_trace(go.Scatter(x=[v["x_mm"] for v in rows],y=[v["y_mm"] for v in rows],mode="markers",name=zone,marker=dict(color=colors[i%len(colors)],size=6),text=[", ".join(v["source_handles"]) for v in rows],hovertemplate="x=%{x:.1f} mm<br>y=%{y:.1f} mm<br>%{text}<extra></extra>"))
    f.update_layout(height=440,xaxis_title="Transverse coordinate (mm)",yaxis_title="Elevation from outline minimum (mm)",yaxis=dict(scaleanchor="x",scaleratio=1),legend=dict(orientation="h"),margin=dict(l=25,r=15,t=15,b=25))
    return f

def _csv(r):
    rows=r["keys"] if r["kind"]=="shear_keys" else r["points"]
    fields=[k for k in rows[0] if k not in ("tip_polygon",)]
    b=StringIO();w=csv.DictWriter(b,fieldnames=fields,extrasaction="ignore");w.writeheader();w.writerows(rows)
    return b.getvalue().encode("utf-8-sig")

def render_result(r,key):
    a,b,c=st.columns(3)
    if r["kind"]=="shear_keys":
        a.metric("Recognized keys",len(r["keys"]))
        b.metric("Web keys",sum(v["total"] for v in r["summary"] if v["type"]=="C"))
        c.metric("Web base footprint",f"{sum(v['base_area_mm2'] for v in r['summary'] if v['type']=='C')/1e6:.4f} m²")
        _table([{k:v for k,v in row.items() if k not in ("detail_handles","depth_handles")} for row in r["summary"]])
        if r["dimension_counts"]:_table(r["dimension_counts"])
        st.caption(f"{sum(not v['base_trace'] for v in r['keys'])} tip polygons have no matching complete base polyline in the layout. Base dimensions come from Detail views; confirm all positions and proportions visually.")
        st.caption("Geometric footprint only, not shear-resisting area or a calculated resistance.")
    else:
        a.metric("Inserted symbols",r["raw_symbols"]);b.metric("Distinct positions",len(r["points"]));c.metric("Coincident duplicates",r["raw_symbols"]-len(r["points"]))
        _table([{"Suggested zone":k,"Count":v} for k,v in Counter(p["zone"] for p in r["points"]).items()])
        if r["callouts"]:
            with st.expander("Detected annotation candidates (not matched to bars)"):
                _table(r["callouts"])
    st.caption(f"Drawing view: {r['title']} · type {r.get('drawing_type') or 'not resolved'} · overall bounding width {r['width_mm']:.1f} mm · height {r['depth_mm']:.1f} mm · drawing concrete strength: {r['drawing_fc_mpa'] if r['drawing_fc_mpa'] is not None else 'not resolved'} MPa")
    st.plotly_chart(_figure(r),use_container_width=True,key=key+"_fig")
    with st.expander("Source trace and CAD entities"):
        _table(r["sources"])
        if r["kind"]=="shear_keys":
            _table([{k:v for k,v in q.items() if k!="tip_polygon"} for q in r["keys"]])
        else:_table(r["points"])
    for s in r["sources"]:
        if s["unit_conflict"]:st.warning("DXF unit metadata disagrees with the selected coordinate scale. Verify a known dimension before confirming.")
    for w in r["warnings"]:st.warning(w)
    st.download_button("Download recognized positions and source trace (CSV)",_csv(r),file_name=r["kind"]+"_geometry_review.csv",mime="text/csv",key=key+"_csv")

def render_dxf_review(project,kind,epoch):
    key=f"dxf_{kind}_{epoch}"
    shear=kind=="shear_keys"
    st.markdown("### Segmental joint — shear key geometry" if shear else "### Reinforcement — drawing recognition")
    st.warning("GEOMETRY REVIEW ONLY — no current-project shear/torsion or joint resistance, no change to reinforcement inputs, concrete strength, prestress or FEA.")
    st.caption("Supported adapter: named typical cross-section / shear-key layout, S-Section L4 outline, BOX key geometry, named A/B/C/D detail and section views. Other CAD conventions require a separate mapping adapter; no silent guessing.")
    saved,status=current_record(project,kind)
    st.write("Saved drawing status: **"+status+"**")
    if not saved and project.get("dxf_geometry_reviews",{}).get(kind):
        st.info("Saved evidence is stale/invalid; reimport and reconfirm it for the current project. It is excluded from the current report.")
    if saved:
        st.caption(f"Saved reference: {saved['reference']} · source role {saved['role']} · project at save {saved['context']['name']} / {saved['context']['bridge_object']}")
        with st.expander("Saved drawing geometry",expanded=False):render_result(saved["review"],key+"_saved")
    st.markdown("**Read a new drawing**")
    f=st.file_uploader("Layout DXF" if shear else "Reinforcement DXF",type=["dxf"],key=key+"_layout")
    detail=st.file_uploader("Shear key details DXF",type=["dxf"],key=key+"_detail") if shear else None
    scale=st.selectbox("Drawing coordinate unit — confirm against a known dimension",["Choose unit","Metres","Millimetres","Centimetres"],key=key+"_scale")
    symbol=st.text_input("CAD bar-symbol block name","st50",key=key+"_symbol") if not shear else ""
    units={"Metres":1000,"Millimetres":1,"Centimetres":10}
    inputs=[f.getvalue() if f is not None else None,detail.getvalue() if detail is not None else None]
    signature=(tuple(sha256(v).hexdigest() if v else None for v in inputs),scale,symbol,f.name if f else None,detail.name if detail else None)
    if st.button("Read and review DXF",key=key+"_read",disabled=not f or (shear and not detail) or scale not in units):
        st.session_state.pop(key+"_pending",None)
        try:
            r=shear_key_review(inputs[0],f.name,inputs[1],detail.name,units[scale]) if shear else rebar_review(inputs[0],f.name,units[scale],symbol)
            st.session_state[key+"_pending"]=(signature,r)
        except Exception as exc:st.error(f"DXF review could not be completed: {exc}")
    pending=st.session_state.get(key+"_pending")
    if not pending or pending[0]!=signature:
        if pending:st.info("Upload/unit/symbol changed; read again before saving.")
        return
    r=pending[1]
    review_key=key+"_"+sha256(repr(signature).encode()).hexdigest()[:12]
    render_result(r,key+"_new")
    st.markdown("**Source review and save**")
    st.caption(f"Active project: {project['project']['name']} / {project['project']['bridge_object']} · fc = {project['materials']['fc_mpa']} MPa. Drawing fc is never applied automatically.")
    role=st.radio("Drawing scope",["reference","actual"],format_func=lambda v:"Example / reference only" if v=="reference" else "Actual drawing for active project/span",key=review_key+"_role")
    ref=st.text_input("Drawing number / revision / applicability",key=review_key+"_"+role+"_reference")
    confirm=st.checkbox("I checked the selected view, scale, recognized geometry and project applicability against the original CAD drawing. Matching male/female faces are counted once; no capacity or reinforcement schedule is approved.",key=review_key+"_"+role+"_confirm")
    blockers=adoption_blockers(project,r,role,confirm,ref)
    if role=="actual":
        for x in blockers:st.info(x)
    if st.button("Save reviewed drawing evidence to Project JSON",key=key+"_save"):
        try:
            save_review(project,r,role,confirm,ref)
            st.success("Drawing review saved. Use the sidebar Project JSON download to retain it. Capacity remains pending.")
        except (ValueError,TypeError,KeyError) as exc:st.error(str(exc))
    if shear:
        st.markdown("**Joint resistance — next stage**")
        st.caption("AASHTO LRFD 2020 Art. 5.12.5.4.2: review multiple web keys and match-cast joint details. Use 7.7 for conservative independent-extrema typical-joint demand; the actual joint category, applicable approved strength method, compression/contact and construction-stage checks remain required. Top/bottom alignment keys are not credited for global vertical shear in this review.")
