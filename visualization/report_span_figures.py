"""Engineering response diagrams. Display only; no resistance models here.

Scalar min/max envelopes, limits and source identifiers are separate. Missing
values remain gaps. A single-state curve or one-sided bound is not an envelope.
The same chart objects render in Streamlit and via Matplotlib Agg in Word.
"""
from collections import defaultdict
from html import escape, unescape
from io import BytesIO
import math
import re
import numpy as np
import plotly.graph_objects as go
from visualization.figure_system import apply_engineering_figure_layout, plotly_config_for_view_mode, apply_response_format
from core.report_style import ENVELOPE_BLUE as BLUE, ENVELOPE_FILL as CYAN, LIMIT_ORANGE as ORANGE

FILL="rgba(34,211,238,0.46)"
INK="#172033"
SECOND="#16868c"
THIRD="#7857a6"
WARN="#b91c1c"

def valid(v):
    return v is not None and math.isfinite(float(v))

def cut_order(k):
    return (k[0], 0 if k[2]=="Before" else 1,k[1])

def layout(fig,title,ylabel,*,subtitle="",extent=None,scope=None,xlabel="Distance along bridge (m)"):
    title=f"<b>{escape(title)}</b>"+(f"<br><span style='font-size:12px'>{escape(subtitle)}</span>" if subtitle else "")
    apply_engineering_figure_layout(fig,title=title,x_title=xlabel,y_title=ylabel,
        height=560,showlegend=True,subtle_grid=False,margin=dict(l=79,r=38,t=92,b=107))
    fig.update_layout(title=dict(x=.5,xanchor="center",y=.94,yanchor="top"),
        legend=dict(orientation="h",yanchor="top",y=-.18,x=.5,xanchor="center",
                    bgcolor="white",bordercolor="#d3dbe4",borderwidth=1),
        hovermode="closest")
    fig.update_xaxes(tickformat=".3~f",gridcolor="#e0e5eb",zeroline=False,automargin=True)
    fig.update_yaxes(tickformat=",~g",gridcolor="#e0e5eb",zeroline=True,
                     zerolinecolor="#303030",zerolinewidth=1.3,automargin=True)
    if extent is not None:
        fig.update_xaxes(range=list(extent))
        if scope is not None:
            for lo,hi in ((extent[0],scope[0]),(scope[1],extent[1])):
                if hi-lo>1e-8: fig.add_vrect(x0=lo,x1=hi,fillcolor="#e6e9ed",opacity=.6,line_width=0,layer="below")
    return apply_response_format(fig)

def line(fig,x,y,name,*,color=BLUE,dash="solid",marker="circle",custom=None,fill=None,mode="lines+markers",showlegend=True,visible=True):
    # Explicit None (not zero); Plotly and Agg do not join missing vertices.
    y=[float(v) if valid(v) else None for v in y]
    kw={}
    if custom is not None:
        kw=dict(customdata=custom,hovertemplate="x=%{x:.4f}<br>%{y:,.4f}<br>%{customdata}<extra>%{fullData.name}</extra>")
    fig.add_trace(go.Scatter(x=list(x),y=y,name=name,mode=mode,connectgaps=False,cliponaxis=False,
        line=dict(color=color,width=2.1,dash=dash),marker=dict(color=color,size=5,symbol=marker),
        fill=fill,fillcolor=FILL if fill else None,showlegend=showlegend,visible=visible,**kw))

def envelope(fig,x,lo,hi,*,names=("Envelope Min","Envelope Max"),lo_custom=None,hi_custom=None):
    # Fill ONLY contiguous runs where both bounds exist. Plotly tonexty can
    # bridge nulls, so the independent visible series and polygons are separate.
    x=list(x);lo=list(lo);hi=list(hi)
    if len(x)!=len(lo) or len(lo)!=len(hi): raise ValueError("Mismatched envelope data")
    if any(valid(a) and valid(b) and a>b+1e-9 for a,b in zip(lo,hi)):raise ValueError("Inverted envelope")
    if all(valid(a) and valid(b) and a==b for a,b in zip(lo,hi)):
        line(fig,x,lo,"Single value / coincident bounds",custom=lo_custom)
        return
    start=None;shown=False
    for i in range(len(x)+1):
        pair=i<len(x) and x[i] is not None and valid(lo[i]) and valid(hi[i])
        if pair and start is None:start=i
        if not pair and start is not None:
            if i-start>=2:
                xs=x[start:i];ys=lo[start:i];zs=hi[start:i]
                fig.add_trace(go.Scatter(x=xs+xs[::-1],y=ys+zs[::-1],mode="lines",
                    fill="toself",fillcolor=FILL,line=dict(width=0,color="rgba(0,0,0,0)"),
                    name="Demand envelope",legendgroup="envelope_fill",showlegend=not shown,hoverinfo="skip"))
                shown=True
            start=None
    line(fig,x,lo,names[0],custom=lo_custom)
    line(fig,x,hi,names[1],custom=hi_custom,marker="diamond")

def limit(fig,extent,value,name,*,color=ORANGE,dash="dash"):
    if valid(value):line(fig,extent,[value,value],name,color=color,dash=dash,mode="lines")

def extrema(fig,x,y,name,*,kind="max",custom=None):
    points=[i for i,v in enumerate(y) if valid(v) and x[i] is not None]
    if not points:return
    i=(min if kind=="min" else max)(points,key=lambda j:y[j])
    fig.add_trace(go.Scatter(x=[x[i]],y=[y[i]],mode="markers",name=f"{name}: {y[i]:,.3f}",
        marker=dict(size=10,color=INK,line=dict(color="white",width=1)),
        customdata=[custom[i]] if custom is not None else None,cliponaxis=False,
        hovertemplate="x=%{x:.4f}<br>%{y:,.4f}<extra>%{fullData.name}</extra>"))

def _labels(rows):
    return [f"Cut {r['Cut']} {r['Side']} · {r['Case']}" for r in rows]

def stress_chart(review,stage,face,case=None):
    by=defaultdict(list)
    for r in review["rows"]:
        if r["Stage"]==stage and (case is None or r["Case"]==case):
            by[(r["Station (m)"],r["Cut"],r["Side"])].append(r)
    keys=sorted(by,key=cut_order);x=[k[0] for k in keys]
    lo_field,hi_field=f"{face} min (MPa)",f"{face} max (MPa)"
    lows=[min(by[k],key=lambda r:r[lo_field]) for k in keys]
    highs=[max(by[k],key=lambda r:r[hi_field]) for k in keys]
    lo=[r[lo_field] for r in lows];hi=[r[hi_field] for r in highs]
    fig=go.Figure()
    if keys:envelope(fig,x,lo,hi,lo_custom=_labels(lows),hi_custom=_labels(highs))
    extent=[0,review["span_m"]];cfg=review["config"]
    limits={(r["Compression limit (MPa)"],r["Tension limit (MPa)"]) for rr in by.values() for r in rr}
    if len(limits)==1:
        c,t=next(iter(limits));limit(fig,extent,-c if c is not None else None,"Compression limit")
        limit(fig,extent,t,"Tension limit")
    elif len(limits)>1:
        fig.add_annotation(x=.5,y=1.015,xref="paper",yref="paper",text="Case-specific limits differ — select a case",showarrow=False,font=dict(size=11,color=WARN))
    extrema(fig,x,lo,"Minimum stress",kind="min",custom=_labels(lows))
    if lo!=hi:extrema(fig,x,hi,"Maximum stress",custom=_labels(highs))
    label={"Stress":"Outer perimeter","Top":"Top fiber","Bottom":"Bottom fiber"}[face]
    return layout(fig,f"{label} normal stress — {'Transfer' if stage=='transfer' else 'Final service'}",
                  "Normal stress (MPa; tension +)",subtitle=case or "Envelope of reviewed cases",
                  extent=extent,scope=[cfg["start_m"],cfg["end_m"]])

def member_chart(result,kind,case=None,config=None):
    from core.shear_torsion_figures import ordered_rows
    groups={
        "dc":(("v_cap_dc","Concrete shear cap"),("dimension_dc","Combined dimensions")),
        "transverse":(("av_web_mm2_mm","Shear / web"),("at_mm2_mm","Torsion / wall"),("web_combined_mm2_mm","Combined / web")),
        "al":(("al_mm2","Additional longitudinal Al"),),
    }
    fields=groups[kind];rows=ordered_rows(result["rows"],[k for k,_ in fields],case)
    x=[r["x_m"] for r in rows];custom=[f"Cut {r['cut']} {r['side']}" for r in rows]
    extent=result["source"]["extent_m"];fig=go.Figure()
    for (field,name),color in zip(fields,(BLUE,SECOND,THIRD)):
        y=[r[field] for r in rows];line(fig,x,y,name,color=color,custom=custom)
        extrema(fig,x,y,"Max "+name,custom=custom)
    if kind=="dc":limit(fig,extent,1.0,"D/C limit = 1.0")
    elif kind=="al" and result["provided"]:limit(fig,extent,result["provided"]["al_available_mm2"],"Reviewed available Al")
    elif kind=="transverse" and result["provided"]:
        limit(fig,extent,result["provided"]["web_available_mm2_mm"],"Reviewed available / web")
        limit(fig,extent,result["provided"]["flange_available_mm2_mm"],"Reviewed available / flange",dash="dot")
    titles={"dc":("Shear and torsion — limited member D/C","Demand / limit"),
            "transverse":("Required transverse reinforcement","Required steel (mm²/mm)"),
            "al":("Required extra longitudinal reinforcement Al","Al (mm²)")}
    scope=[config["start_m"],config["end_m"]] if config else [min(x),max(x)]
    return layout(fig,titles[kind][0],titles[kind][1],subtitle=case or "Per-cut maxima across reviewed cases",
                  extent=extent,scope=scope)

def member_force_chart(project, result, config, component, case=None):
    """Signed force envelopes from the reviewed dedicated member ULS source.

    Unlike member rows (absolute component bounds), these traces preserve
    every actual Min/Max ordinate. The only force limit shown is the already
    calculated symmetric concrete shear cap, within the reviewed B-region.
    No standalone torsional resistance is established by this review.
    """
    from core.report_forces import force_stage_data, case_force_data
    from core.joint_envelope import source
    if component not in ("V2","T"):
        raise ValueError("Member force diagram requires V2 or T.")
    choice=config.get("source","dedicated")
    payload=source(project,choice)
    if payload["sha256"]!=result["source"]["sha256"] or payload.get("derived_fingerprint")!=result["source"].get("derived_fingerprint"):
        raise ValueError("Member force source changed; recalculate the review.")
    data=case_force_data(force_stage_data(payload,"uls",project["project"]["bridge_object"]),case)
    v=data["components"][component];x=[k[0] for k in data["keys"]]
    def labels(rows):
        return [f"{r['OutputCase']} / {r['StepType'] or 'Single'} · Cut {r['SectCutNum']} {r['LocType']} · Excel row {r['SourceRow']}" for r in rows]
    fig=go.Figure()
    envelope(fig,x,v["lo"],v["hi"],names=("Design Min","Design Max") if choice=="shared_secondary" else ("Envelope Min","Envelope Max"),lo_custom=labels(v["lo_rows"]),hi_custom=labels(v["hi_rows"]))
    if choice=="shared_secondary" and component=="V2":
        raw=project["fea_results"]["stage_imports"]["uls"]
        base=case_force_data(force_stage_data(raw,"uls",project["project"]["bridge_object"]),case)["components"]["V2"]
        line(fig,x,base["lo"],"FEA Min (no primary PT)",color="#687483",dash="dash",mode="lines")
        line(fig,x,base["hi"],"FEA Max (no primary PT)",color="#687483",dash="dot",mode="lines")
        primary={a["Cut"]:a["V2"] for a in payload["primary_actions"]}
        line(fig,x,[primary[k[1]] for k in data["keys"]],"Primary Vp × 1.0",color=THIRD,dash="dash")
    scope=[config["start_m"],config["end_m"]];extent=[x[0],x[-1]]
    if component=="V2":
        cap=result["phi"]*result["vn_cap_kn"]
        limit(fig,scope,cap,"+ φVn,max (concrete shear cap)")
        limit(fig,scope,-cap,"− φVn,max (concrete shear cap)")
    extrema(fig,x,v["lo"],"Min",kind="min",custom=labels(v["lo_rows"]))
    extrema(fig,x,v["hi"],"Max",custom=labels(v["hi_rows"]))
    title,axis=("ULS member shear — V2","Shear force (kN)") if component=="V2" else ("ULS member torsion — T","Torsion (kN·m)")
    return layout(fig,title,axis,subtitle=f"{data['bridge']} · {case or 'All reviewed ULS cases'} · "+("Section 5 + primary PT" if choice=="shared_secondary" else "dedicated concrete-only source"),
                  extent=extent,scope=scope)


def principal_chart(review,stage,case,extent=None,scope=None):
    rows=sorted((a for a in review["rows"] if (a["Stage"],a["Case"])==(stage,case)),
                key=lambda a:cut_order((a["Station (m)"],a["Cut"],a["Side"])))
    x=[a["Station (m)"] for a in rows];y=[a["principal_mpa"] for a in rows]
    extent=extent or [min(x),max(x)];fig=go.Figure();custom=_labels(rows)
    line(fig,x,y,"Principal tension upper bound",custom=custom)
    limit(fig,extent,rows[0]["limit_mpa"],"Tension limit")
    extrema(fig,x,y,"Maximum bound",custom=custom)
    return layout(fig,"Web principal tensile stress","Principal tensile stress (MPa)",
                  subtitle=f"{stage.title()} · {case} · upper bound only",extent=extent,scope=scope)

def deflection_chart(z,r):
    x=[a["x_m"] for a in z["rows"]];lo=[a["review_lo_mm"] for a in z["rows"]];hi=[a["review_hi_mm"] for a in z["rows"]]
    fig=go.Figure();extent=[r["config"]["start_m"],r["config"]["end_m"]]
    source=lambda k:[f"Excel response row {a[k]}" for a in z["rows"]]
    envelope(fig,x,lo,hi,names=("Lower displacement bound","Upper displacement bound"),lo_custom=source("lo_row"),hi_custom=source("hi_row"))
    if r["config"]["basis"]=="chord":
        for k in ("lo","hi"):
            raw=[a[k+"_mm"] for a in z["rows"]]
            if k=="hi" and raw==[a["lo_mm"] for a in z["rows"]]:continue
            line(fig,x,raw,"Raw "+k,color="#777777",dash="dot",mode="lines",visible="legendonly")
    if z["role"]=="live":
        limit(fig,extent,-r["limit_mm"],"Downward LL limit")
        if r["config"]["direction"]=="absolute":limit(fig,extent,r["limit_mm"],"Upward LL limit")
    else:
        for a in r.get("stage_comparisons",[]):
            if (a["role"],a["case"])==(z["role"],z["case"]) and a["limit_mm"] is not None:
                limit(fig,extent,a["limit_mm"]*(1 if a["direction"]=="up" else -1),a["direction"].title()+"ward stage limit")
    extrema(fig,x,lo,"Minimum displacement",kind="min",custom=source("lo_row"))
    extrema(fig,x,hi,"Maximum displacement",custom=source("hi_row"))
    from core.deflection_review import ROLES
    return layout(fig,"Vertical displacement — "+ROLES[z["role"]],"Vertical displacement (mm; up +)",
                  subtitle=z["case"]+" · "+r["config"]["basis"].replace("_"," "),extent=extent,
                  xlabel="Station from confirmed origin (m)")

def auto_chart(r):
    x=[];y=[]
    for row in r["rows"]:
        x.extend([row["start_m"],row["end_m"],None]);y.extend([row["principal_mpa"]]*2+[None])
    fig=go.Figure();extent=[0,r["span_m"]]
    line(fig,x,y,"Interval upper bound",mode="lines")
    limit(fig,extent,r["limit_mpa"],"Entered / derived limit")
    extrema(fig,x,y,"Maximum interval")
    return layout(fig,"Automatic transfer — principal tensile stress","Principal tension upper bound (MPa)",extent=extent)

def joint_chart(r,case=None):
    from core.shear_torsion_figures import ordered_rows
    v=ordered_rows(r["numeric_audit"]["rows"],["bound_kn"],case)
    x=[a["x_m"] for a in v];y=[a["bound_kn"] for a in v]
    extent=r["extrema"]["extent_m"];fig=go.Figure()
    line(fig,x,y,"Local diagnostic bound",custom=[f"Cut {a['cut']} {a['side']}" for a in v])
    limit(fig,extent,r["demand_kn"],"Adopted global demand bound",color="#7857a6")
    if r["resistance"]:limit(fig,extent,min(r["resistance"][k] for k in ("left_kn","right_kn")),"Lower web comparison resistance")
    extrema(fig,x,y,"Maximum local bound")
    return layout(fig,"Typical dry joint — required web force","Required force / web (kN)",
                  subtitle=case or "Per-cut maxima across cases",extent=extent)

def contact_chart(cr):
    rows=sorted(cr["per_cut"],key=lambda r:cut_order((r["x_m"],r["cut"],r["side"])))
    x=[a["x_m"] for a in rows];lo=[a["min_mpa"] for a in rows];hi=[a["max_mpa"] for a in rows]
    fig=go.Figure();extent=[cr["start_m"],cr["end_m"]];custom=[f"Cut {r['cut']} {r['side']}" for r in rows]
    envelope(fig,x,lo,hi,names=("Minimum compression bound","Maximum compression bound"),lo_custom=custom,hi_custom=custom)
    limit(fig,extent,cr["required_min_mpa"],"Required minimum compression")
    limit(fig,extent,cr["allowed_max_mpa"],"Approved maximum compression")
    extrema(fig,x,lo,"Minimum compression",kind="min");extrema(fig,x,hi,"Maximum compression")
    return layout(fig,"Typical joint — "+cr["stage"].title()+" gross-section screen","Compression (MPa; + compression)",extent=extent)

def show(fig,key,caption="",*,report_context=False):
    """Shared canvas, no modern proprietary software window imitation."""
    import streamlit as st
    cfg=plotly_config_for_view_mode("report" if report_context else "interactive")
    cfg={**cfg,"toImageButtonOptions":{**cfg["toImageButtonOptions"],"filename":key,"width":1440,"height":560,"scale":1}}
    with st.container(border=True):
        st.markdown('<div class="canvas-head"><div class="small-muted">Engineering response diagrams</div>'
                    '<div class="canvas-pill">'+("Report preview" if report_context else "Interactive review")+'</div></div>',unsafe_allow_html=True)
        st.plotly_chart(fig,use_container_width=True,config=cfg,key=key)
        if caption:st.caption(caption)

def png(fig):
    """Deterministic compact Word export from the same line/filled polygon data.

    Matplotlib Agg, no browser or Kaleido runtime. No new scalar calculations.
    """
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.ticker import FuncFormatter, MaxNLocator, MultipleLocator
    from matplotlib.colors import to_rgba
    f=Figure(figsize=(7.2,3.3),layout="constrained",dpi=220);FigureCanvasAgg(f);ax=f.subplots()
    def col(c,default=BLUE):
        if not c:return default
        if c.startswith("rgba("):
            a=[float(v) for v in c[5:-1].split(",")];return (a[0]/255,a[1]/255,a[2]/255,a[3])
        return c
    def nums(s):return np.array([float(v) if valid(v) else np.nan for v in s],dtype=float)
    def clean(t):return unescape(re.sub("<[^>]+>","",str(t or "").replace("<br>","\n")))
    for t in fig.data:
        if t.visible in (False,"legendonly"):continue
        x,y=nums(t.x),nums(t.y)
        label=clean(t.name) if t.showlegend is not False else "_nolegend_"
        if t.fill=="toself":
            ax.fill(x,y,facecolor=col(t.fillcolor,CYAN),edgecolor="none",label=label,zorder=1)
        else:
            marker={"diamond":"D","circle-open":"o","x":"x","square":"s","square-open":"s"}.get(t.marker.symbol,"o")
            linestyle={"dash":"--","dot":":","dashdot":"-."}.get(t.line.dash,"-") if "lines" in (t.mode or "") else "None"
            color=col(t.line.color or t.marker.color)
            ax.plot(x,y,color=color,linestyle=linestyle,lw=1.15,marker=marker if "markers" in (t.mode or "") else None,
                    markersize=4 if t.mode=="markers" else 2.2,markerfacecolor="none" if t.marker.symbol in ("circle-open","square-open") else color,
                    label=label,zorder=4 if t.mode=="markers" else 3,clip_on=False)
    for s in fig.layout.shapes:
        if s.type=="rect":ax.axvspan(s.x0,s.x1,color="#e6e9ed",alpha=.6,zorder=0)
        elif s.type=="line" and s.y0==s.y1:ax.axhline(s.y0,color=col(s.line.color,"#303030"),lw=.8,ls="--" if s.line.dash=="dash" else "-")
    ax.axhline(0,color="#202020",lw=1.0,zorder=2)
    import textwrap
    title="\n".join(textwrap.fill(a,width=95) for a in clean(fig.layout.title.text).splitlines())
    ax.set_title(title,fontsize=9.0,fontweight="bold",pad=8)
    ax.set_xlabel(clean(fig.layout.xaxis.title.text),fontsize=8.5)
    ax.set_ylabel(clean(fig.layout.yaxis.title.text),fontsize=8.5)
    ax.set_axisbelow(True);ax.grid(True,color="#d8dde2",lw=.55,ls=":")
    for sp in ax.spines.values():sp.set_color("#74818e");sp.set_linewidth(.65)
    ax.tick_params(labelsize=7.8)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v,p:f"{v:,.4g}" if abs(v)<1 else f"{v:,.2f}".rstrip("0").rstrip(".")))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=6,steps=[1,2,2.5,5,10]))
    if isinstance(fig.layout.xaxis.dtick,(int,float)) and fig.layout.xaxis.dtick>0 and fig.layout.xaxis.type!="log":
        ax.xaxis.set_major_locator(MultipleLocator(fig.layout.xaxis.dtick))
    if fig.layout.xaxis.type=="log":ax.set_xscale("log")
    if fig.layout.xaxis.range:ax.set_xlim(*fig.layout.xaxis.range)
    if fig.layout.yaxis.range:ax.set_ylim(*fig.layout.yaxis.range)
    elif fig.layout.yaxis.autorange=="reversed":ax.invert_yaxis()
    for a in fig.layout.annotations:
        if a.xref=="paper" and a.yref=="paper":
            ax.text(a.x,min(.98,a.y),clean(a.text),transform=ax.transAxes,ha="center",va="top",fontsize=7,color=WARN)
        elif a.showarrow and a.xref in (None,"x") and a.yref in (None,"y"):
            ax.annotate(clean(a.text),(a.x,a.y),xytext=((a.ax or 0)*.6,-(a.ay or -20)*.6),
                        textcoords="offset points",ha="center",fontsize=7,
                        color=col(a.font.color,INK),arrowprops=dict(arrowstyle="-",lw=.6,color=col(a.arrowcolor,INK)),
                        bbox=dict(facecolor="white",edgecolor="none",alpha=.9,pad=1))
    handles,labels=ax.get_legend_handles_labels()
    if handles:ax.legend(handles,labels,loc="upper center",bbox_to_anchor=(.5,-.24),ncol=min(3,len(handles)),fontsize=7,frameon=False)
    b=BytesIO();f.savefig(b,format="png",dpi=220);b.seek(0);f.clear();return b
