"""Read-only Section 6 span charts; never recalculate or invent resistance.

Top compression is positive and bottom compression negative in the combined
view, regardless of the confirmed CSI local M3 sign. Direction-specific views
use magnitudes. Original cut identities, including Before/After at the same
station, are preserved. Missing face and unresolved capacity are different.
"""
from __future__ import annotations

import math
from html import escape
import plotly.graph_objects as go
from core.flexure_figures import cut_order
from visualization.figure_system import apply_engineering_figure_layout, ENGINEERING_FIGURE_COLORS, apply_response_format

from visualization.report_span_figures import BLUE, ORANGE, WARN, envelope

DEMAND = BLUE
BOTTOM_DC = "#0891b2"
RESISTANCE = ORANGE
GOVERNING = ENGINEERING_FIGURE_COLORS["ink"]
MISSING = ENGINEERING_FIGURE_COLORS["muted"]
LIMIT = RESISTANCE

def _valid(value):
    return value is not None and math.isfinite(float(value))

def _key(r):
    return r["Station (m)"], r["Cut"], r["Side"]

def span_view(review, case=None, face="Both", source=None):
    """Case-correlated D/C; independent resistance in each direction at every cut."""
    if face not in ("Both", "Top", "Bottom"):
        raise ValueError("Invalid compression face.")
    cases=[s["Case"] for s in review["summaries"]] if case is None else [case]
    rows=[r for r in review["rows"] if r["Case"] in cases]
    if not rows:raise ValueError("Selected strength case has no reviewed cuts.")
    caps=[r for r in review.get("capacity_rows",review["rows"]) if r["Case"] in cases]
    keys=sorted({_key(r) for r in caps+rows},key=cut_order)
    faces=("Top","Bottom") if face=="Both" else (face,)
    selected=[r for r in rows if r["Compression face"] in faces]
    all_by={(r["Case"],r["Compression face"],_key(r)):r for r in rows}
    from collections import defaultdict
    dg=defaultdict(list);cg=defaultdict(list)
    for r in rows:dg[(r["Compression face"],_key(r))].append(r)
    for r in caps:cg[(r["Compression face"],_key(r))].append(r)
    by={k:max(rr,key=lambda r:math.inf if not _valid(r["D/C"]) else r["D/C"]) for k,rr in dg.items()}
    demand_by={k:max(rr,key=lambda r:r["Mu (kN·m)"]) for k,rr in dg.items()}
    capacity_by={k:min(rr,key=lambda r:float("-inf") if not _valid(r.get("Mr credit (kN·m)",r.get("Mr bound (kN·m)"))) else r.get("Mr credit (kN·m)",r["Mr bound (kN·m)"])) for k,rr in cg.items()}
    applicable={_key(r) for r in selected}
    valid=[r for r in selected if _valid(r["D/C"])]
    unresolved=[r for r in selected if not _valid(r["D/C"])]
    missing=[k for k in keys if k not in applicable]
    bounds=None
    if source is not None and face=="Both":
        from core.uls_flexure_review import _components
        groups=defaultdict(list)
        for r in source["records"]:
            if r["OutputCase"] in cases:
                groups[(r["OutputCase"],(float(r["Distance"]),int(r["SectCutNum"]),r["LocType"]))].append(r)
        sign=review["config"]["m3_sign"]
        lo=[];hi=[];lc=[];hc=[]
        for k in keys:
            lower=[];upper=[]
            for c in cases:
                a,b,_=_components(groups[(c,k)])
                if sign==-1:a,b=b,a
                l,h=sign*float(a["M3"]),sign*float(b["M3"])
                for f,v in (("Top",h),("Bottom",-l)):
                    q=all_by.get((c,f,k))
                    if v>=0 and (q is None or not math.isclose(q["Mu (kN·m)"],v,abs_tol=1e-8,rel_tol=1e-10)):
                        raise ValueError("Signed M3 envelope does not reconcile with current directional review.")
                lower.append((l,f"{c} · Cut {k[1]} {k[2]} · Excel row {a['SourceRow']}"))
                upper.append((h,f"{c} · Cut {k[1]} {k[2]} · Excel row {b['SourceRow']}"))
            l,lt=min(lower);h,ht=max(upper);lo.append(l);hi.append(h);lc.append(lt);hc.append(ht)
        bounds=(lo,hi,lc,hc)
    return dict(case=case or "All reviewed ULS cases",cases=cases,face=face,faces=faces,keys=keys,by=by,demand_by=demand_by,capacity_by=capacity_by,
                rows=selected,bounds=bounds,applicable=len(applicable),missing=missing,valid=valid,unresolved=unresolved,
                zero_credit=sum(capacity_by.get((f,k),{}).get("Mr credit (kN·m)")==0 for k in keys for f in faces),
                capacity_gaps=sum(not _valid(capacity_by.get((f,k),{}).get("Mr credit (kN·m)")) for k in keys for f in faces),
                exceeds=[r for r in valid if r["D/C"]>1.0],max_demand=max(selected,key=lambda r:r["Mu (kN·m)"],default=None),
                max_dc=max(valid,key=lambda r:r["D/C"],default=None),span_m=float(review["span_m"]),
                start_m=float(review["config"]["start_m"]),end_m=float(review["config"]["end_m"]))

def cut_table(view):
    out=[]
    for k in view["keys"]:
        for face in view["faces"]:
            tag=(face,k);r=view["by"].get(tag);c=view["capacity_by"].get(tag)
            q=(r or c or {"Station (m)":k[0],"Cut":k[1],"Side":k[2],"Compression face":face}).copy()
            if r is None:q.update({"Mu (kN·m)":None,"D/C":None,"Status":"NO DEMAND IN THIS DIRECTION — N/A"})
            q.update({"Mr credit (kN·m)":c.get("Mr credit (kN·m)") if c else None,
                      "Resistance status":c.get("Resistance status") if c else "UNRESOLVED",
                      "Capacity case":c["Case"] if c else None})
            out.append(q)
    return out

def _extent(fig, view):
    L=view["span_m"]
    fig.update_xaxes(range=[0,L],autorange=False,tickformat=".3~f",automargin=True)
    # Only the selected review interval is covered by the solver.
    for lo,hi in ((0.,view["start_m"]),(view["end_m"],L)):
        if hi-lo>1e-8:
            fig.add_vrect(x0=lo,x1=hi,fillcolor="rgba(100,116,139,0.10)",line_width=0,
                          layer="below")
    return fig

def _sign(view, face):
    return -1. if view["face"]=="Both" and face=="Bottom" else 1.

def _arr(view, face, field):
    mapping=view["demand_by"] if field=="Mu (kN·m)" else view["by"]
    return [mapping[(face,k)][field] if (face,k) in mapping else None for k in view["keys"]]

def _cd(view, face):
    return [[k[1],k[2],face,
             view["by"][(face,k)].get("Source mode","") if (face,k) in view["by"] else "",
             view["by"][(face,k)].get("M3 Excel row","") if (face,k) in view["by"] else ""]
             for k in view["keys"]]

def _layout(fig, view, title, ylabel):
    # Canvas provides semantic legend and caption; Plotly retains trace names
    # for hover and PNG export. Keep the chart title and axes self-contained.
    view_label="Both compression faces (signed)" if view["face"]=="Both" else f"{view['face']} compression"
    subtitle=f"AASHTO LRFD 2020 · {escape(str(view['case']))} · {view_label}"
    apply_engineering_figure_layout(fig,title=f"<b>{title}</b><br><span style='font-size:12px'>{subtitle}</span>",
        x_title="Imported station from left end (m)",y_title=ylabel,height=560,
        showlegend=True,subtle_grid=False,margin=dict(l=76,r=35,t=91,b=105))
    fig.update_layout(title=dict(x=.5,xanchor="center",y=.94,yanchor="top"),
                      legend=dict(orientation="h",yanchor="top",y=-.18,x=.5,xanchor="center",
                                  bgcolor="rgba(255,255,255,.95)",bordercolor="rgba(148,163,184,.45)",borderwidth=1),
                      hovermode="closest")
    fig.update_yaxes(automargin=True,tickformat=",~g",zeroline=True,zerolinecolor="#303030",zerolinewidth=1.3,gridcolor="#e0e5eb")
    fig.update_xaxes(gridcolor="#e0e5eb")
    _extent(fig,view)
    return apply_response_format(fig)

def _direction_label(view, prefix, face):
    return f"{prefix} · {face}" if view["face"]=="Both" else prefix

def _trace_marker(fig, view, r, field, name, color, symbol, *, signed=False):
    val=r[field]*(_sign(view,r["Compression face"]) if signed else 1.)
    fig.add_trace(go.Scatter(x=[r["Station (m)"]],y=[val],mode="markers",name=name,
        marker=dict(size=10,symbol=symbol,color=color,line=dict(color="white",width=1)),
        cliponaxis=False,customdata=[[r["Cut"],r["Side"],r["Compression face"],r["Case"]]],
        hovertemplate="x=%{x:.3f} m · cut %{customdata[0]} %{customdata[1]}<br>%{customdata[2]} compression · %{customdata[3]}<br>%{y:,.3f}<extra>"+name+"</extra>"))
    # Visible concise label, while the full exact cut trace remains in hover.
    x=r["Station (m)"]
    ax=45 if x<.14*view["span_m"] else -45 if x>.86*view["span_m"] else 0
    ay=-24
    if field=="Mu (kN·m)":
        # Keep labels off the x axis when the demand is small relative to
        # capacity (frequent for the bottom compression view near bearings).
        scale=max((abs(q.get(f) or 0.) for q in view["rows"]
                   for f in ("Mu (kN·m)","Mr bound (kN·m)")),default=0.)
        if val>=0 and val>0.10*scale:ay=24
    if field=="Mr bound (kN·m)" and val<0:ay=24
    if signed and view["face"]=="Both":
        # Axis is positive-down. Put labels toward the interior, not past
        # extrema, and separate coincident demand/capacity station labels.
        ay=-25 if val>=0 else 25
        if .15*view["span_m"] <= x <= .85*view["span_m"]:
            ax=-70 if field=="Mu (kN·m)" else 70
    txt=f"Mu {r[field]:,.0f}" if field=="Mu (kN·m)" else f"D/C {r['D/C']:.3f}"
    fig.add_annotation(x=x,y=val,text=txt,showarrow=True,arrowhead=0,ax=ax,ay=ay,
                       font=dict(size=11,color=color),bgcolor="rgba(255,255,255,.88)",
                       borderpad=2,arrowcolor=color,arrowwidth=.8)
    return val

def moment_chart(view):
    fig=go.Figure()
    x=[k[0] for k in view["keys"]]
    if view.get("bounds") is not None:
        lo,hi,lc,hc=view["bounds"]
        envelope(fig,x,lo,hi,names=("Mu envelope min","Mu envelope max"),lo_custom=lc,hi_custom=hc)
    for face in view["faces"]:
        sg=_sign(view,face)
        if view.get("bounds") is None:
            raw=_arr(view,face,"Mu (kN·m)")
            if any(_valid(v) for v in raw):
                fig.add_trace(go.Scatter(x=x,y=[sg*v if _valid(v) else None for v in raw],name=_direction_label(view,"Mu",face),
                    mode="lines+markers",connectgaps=False,line=dict(color=DEMAND,width=2.4),marker=dict(size=5),customdata=_cd(view,face)))
        cap=[view["capacity_by"].get((face,k),{}) for k in view["keys"]]
        raw=[r.get("Mr credit (kN·m)",r.get("Mr bound (kN·m)")) for r in cap]
        label="Positive resistance" if face=="Top" else "Negative resistance"
        if any(_valid(v) for v in raw):
            fig.add_trace(go.Scatter(x=x,y=[sg*v if _valid(v) else None for v in raw],name=label,
                mode="lines+markers",connectgaps=False,line=dict(color=RESISTANCE,width=2.4,dash="solid"),
                marker=dict(size=5,color=RESISTANCE,symbol="circle" if face=="Top" else "diamond"),
                customdata=[[k[1],k[2],q.get("Case",""),q.get("Resistance status",""),q.get("φ trial","")] for k,q in zip(view["keys"],cap)],
                hovertemplate="x=%{x:.3f} m · cut %{customdata[0]} %{customdata[1]}<br>%{customdata[2]}<br>%{y:,.1f} kN·m<br>%{customdata[3]} · φ=%{customdata[4]}<extra>%{fullData.name}</extra>"))
        zeros=[(k,q) for k,q,v in zip(view["keys"],cap,raw) if v==0]
        if zeros:
            fig.add_trace(go.Scatter(x=[k[0] for k,q in zeros],y=[0.]*len(zeros),mode="markers",name=f"Zero PT credit · {face}",
                marker=dict(color=RESISTANCE,symbol="square-open",size=7,line=dict(width=1.5)),
                customdata=[[k[1],k[2],q.get("Resistance status","")] for k,q in zeros],
                hovertemplate="Cut %{customdata[0]} %{customdata[1]}<br>%{customdata[2]}<br>Not actual zero section strength<extra></extra>"))
    # A grey baseline marker is a visual N/A symbol, not a resistance value.
    # Do not use it on the D/C chart where it could be misread as D/C = 0.
    if view["missing"]:
        keys=view["missing"]
        fig.add_trace(go.Scatter(x=[k[0] for k in keys],y=[0.]*len(keys),mode="markers",
            name="No demand · N/A",marker=dict(color=MISSING,symbol="circle-open",size=7,line=dict(width=1.4)),
            cliponaxis=False,customdata=[[k[1],k[2]] for k in keys],
            hovertemplate="x=%{x:.3f} m · cut %{customdata[0]} %{customdata[1]}<br>No demand in this direction; D/C N/A; capacity reviewed separately<extra></extra>"))
    if view["max_demand"]:
        _trace_marker(fig,view,view["max_demand"],"Mu (kN·m)","Gov. demand",DEMAND,"diamond",signed=True)
    if view["max_dc"]:
        _trace_marker(fig,view,view["max_dc"],"Mr bound (kN·m)","Max evaluated D/C",GOVERNING,"circle",signed=True)
    if view["unresolved"]:
        rr=view["unresolved"]
        fig.add_trace(go.Scatter(x=[r["Station (m)"] for r in rr],
            y=[_sign(view,r["Compression face"])*r["Mu (kN·m)"] for r in rr],
            mode="markers",name="Unresolved resistance",marker=dict(color=WARN,symbol="x",size=10),
            cliponaxis=False,customdata=[[r["Cut"],r["Side"],r["Compression face"]] for r in rr],
            hovertemplate="x=%{x:.3f} m · cut %{customdata[0]} %{customdata[1]}<br>%{customdata[2]} · no positive capacity in scope<extra></extra>"))
    ylabel="Signed moment (kN·m; positive down)" if view["face"]=="Both" else "Moment magnitude (kN·m)"
    _layout(fig,view,"ULS flexure — demand and PT-only resistance (φ = 0.90 trial)",ylabel)
    if view["face"]=="Both":
        apply_response_format(fig,positive_down=True)
        fig.update_xaxes(range=[0,view["span_m"]],autorange=False)
    else:fig.update_yaxes(rangemode="tozero")
    fig.add_hline(y=0,line_color="#202020",line_width=1.2,layer="below")
    return fig

def utilization_chart(view):
    fig=go.Figure();x=[k[0] for k in view["keys"]]
    for face in view["faces"]:
        raw=_arr(view,face,"D/C")
        if not any(_valid(v) for v in raw):continue
        color=BOTTOM_DC if face=="Bottom" and view["face"]=="Both" else DEMAND
        fig.add_trace(go.Scatter(x=x,y=[v if _valid(v) else None for v in raw],
            mode="lines+markers",name=_direction_label(view,"D/C",face),connectgaps=False,
            line=dict(color=color,width=2.4),marker=dict(color=color,size=5,symbol="circle" if face=="Top" else "diamond"),
            cliponaxis=False,customdata=_cd(view,face),
            hovertemplate="x=%{x:.3f} m · cut %{customdata[0]} %{customdata[1]}<br>%{customdata[2]} compression<br>D/C = %{y:.3f}<extra></extra>"))
    if view["valid"]:
        fig.add_trace(go.Scatter(x=[0,view["span_m"]],y=[1.,1.],mode="lines",name="Limit = 1.0",
            line=dict(color=LIMIT,width=2,dash="dash"),hoverinfo="skip"))
        _trace_marker(fig,view,view["max_dc"],"D/C","Max evaluated D/C",GOVERNING,"circle")
    else:
        fig.add_annotation(x=.5,y=.5,xref="paper",yref="paper",showarrow=False,text="No evaluated D/C for this selection",
                           font=dict(color=MISSING,size=15))
    _layout(fig,view,"ULS flexure — utilization","Reviewed P–M3 D/C")
    upper=max(1.15, max((r["D/C"] for r in view["valid"]),default=0.)*1.15)
    fig.update_yaxes(range=[0,upper],tickformat=".2~f")
    return fig

