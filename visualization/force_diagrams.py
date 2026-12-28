"""BG40 R10 case overlays and standalone scalar envelopes; native source signs.

Both Plotly and Word consume the same plotted traces and summary fields.
No load case is fabricated, combined, resampled or sign-flipped. M3 is displayed on a reversed vertical axis.
"""
from html import escape,unescape
from io import BytesIO
import re
from textwrap import wrap
import plotly.graph_objects as go

from core.report_forces import case_force_data
from visualization.report_span_figures import BLUE, FILL, envelope, line, layout
from core.fea_results import FORCE_COMPONENTS
from visualization.figure_system import apply_response_format

COMPONENTS = {"P":("Axial Force","kN"),"V2":("Shear Force","kN"),
              "T":("Torsion","kN·m"),"M3":("Bending Moment","kN·m")}
# Preserve the eight user reference colors by actual common OutputCase names.
# Unknown names retain exact text and receive a distinct palette slot.
KNOWN = {"DEAD":"#d64541","SDL":"#e79c3c","LL+IM":"#209653","LLIM":"#209653",
         "PSPRIMARY":"#813fa3","LF":"#44596b","HF":"#858585",
         "TU":"#219e90","WS":"#3075a4","NETSTATIC":"#171717"}
OTHER=("#006fab","#a65628","#d55e00","#cc79a7","#597750","#886600",
       "#1b9e77","#527ec4","#9568ae","#7f4d4d","#2b6777","#975400")
def _normalized(name):return re.sub(r"[^A-Z0-9+]","",name.upper())

def case_style(names):
    styles={};others=0
    for name in sorted(names,key=str.casefold):
        norm=_normalized(name)
        color=KNOWN.get(norm)
        if norm.startswith("NETSTATIC"):color="#171717"
        if norm.startswith("PS") and not color:color="#813fa3"
        if not color:
            color=OTHER[others%len(OTHER)];others+=1
        styles[name]=(color,"dash" if norm=="NETSTATIC" or norm.startswith("NETSTATIC") else "solid")
    return styles

def ordered_cases(names):
    order={k:i for i,k in enumerate(KNOWN)}
    return sorted(names,key=lambda n:(order.get(_normalized(n),100),n.casefold()))

def case_batches(names):
    """Reference overlay has 8–9 legend entries; split longer lists, never omit."""
    names=ordered_cases(names)
    out=[];batch=[];cost=0
    for n in names:
        # Keep long exact names readable in the fixed-width right legend.
        w=max(1,(len(n)+23)//24)
        if batch and (len(batch)>=9 or cost+w>10):
            out.append(batch);batch=[];cost=0
        batch.append(n);cost+=w
    if batch:out.append(batch)
    return out

def _trace_labels(rs):
    return [f"{r['OutputCase']} / {r['StepType'] or 'Single'} · Cut {r['SectCutNum']} {r['LocType']} · Excel row {r['SourceRow']}" for r in rs]

def _labels(d,c,scope):
    name,unit=COMPONENTS[c];x0=d["keys"][0][0];x1=d["keys"][-1][0]
    return (f"{name} ({c}) across imported span",f"{name} ({unit})",
            f"Bridge Object: {d['bridge']} | {scope} | Stations {x0:.3f}–{x1:.3f} m")

def _range(d):
    a,b=d["keys"][0][0],d["keys"][-1][0]
    return [a,b] if a<b else [a-.5,a+.5]

def _style(fig,d,c,title,subtitle,summary,kind):
    name,axis,_=_labels(d,c,"")
    layout(fig,title,axis,subtitle=subtitle,extent=_range(d),
           xlabel="Distance along bridge (m) — imported station")
    fig.update_layout(height=560,margin=dict(l=86,r=260 if kind=="cases" else 40,t=100,b=86),
                      title=dict(x=.5,y=.97,xanchor="center",yanchor="top"),
                      legend=dict(title="Load Cases" if kind=="cases" else None,
                                  orientation="v" if kind=="cases" else "h",
                                  x=1.015 if kind=="cases" else 1.0,xanchor="left" if kind=="cases" else "right",
                                  y=1.0 if kind=="cases" else -.19,yanchor="top",
                                  font=dict(size=11),bgcolor="rgba(255,255,255,.95)",
                                  bordercolor="#c9d2df",borderwidth=1,tracegroupgap=2,
                                  groupclick="togglegroup"),
                      meta={"title":title,"subtitle":subtitle,"summary":summary,"kind":kind,"component":c})
    fig.add_annotation(xref="paper",yref="paper",x=0,y=1.035,showarrow=False,
                       xanchor="left",yanchor="bottom",align="left",text=escape(summary),
                       font=dict(size=12,color="#172033"),bgcolor="#f8fafc",bordercolor="#d2d9e1",borderwidth=1,borderpad=5)
    fig.update_xaxes(gridcolor="#e2e5e9",showline=True,mirror=True,linecolor="#8e99a5",ticks="outside")
    fig.update_yaxes(gridcolor="#e2e5e9",showline=True,mirror=True,linecolor="#8e99a5",ticks="outside",
                     zeroline=True,zerolinecolor="#202020",zerolinewidth=1.6,tickformat=",~g")
    # Include a visible zero reference without changing any data values.
    fig.add_hline(y=0,line_color="#202020",line_width=1.25,layer="below")
    if c=="M3":fig.update_yaxes(title_text=axis+" — positive down")
    return apply_response_format(fig,positive_down=(c=="M3"))

def uls_envelope_figure(d,c,case=None):
    b=case_force_data(d,case);v=b["components"][c];x=[a[0] for a in b["keys"]]
    name,unit=COMPONENTS[c];scope=case or f"All imported ULS cases ({b['cases']})"
    fig=go.Figure()
    # One true state: single curve; multiple case ordinates coinciding at every
    # cut: no artificial shaded area. Polygons never extend beyond actual cuts.
    if b["single"]:
        line(fig,x,v["lo"],"Single-state force",custom=_trace_labels(v["lo_rows"]))
    else:
        envelope(fig,x,v["lo"],v["hi"],names=("Envelope Min","Envelope Max"),
                 lo_custom=_trace_labels(v["lo_rows"]),hi_custom=_trace_labels(v["hi_rows"]))
    # Mark both scalar extrema in the source, not inferred from the cached envelope.
    for label,r in (("Min",v["minimum"]),("Max",v["maximum"])):
        fig.add_trace(go.Scatter(x=[r["Distance"]],y=[r[c]],mode="markers",
            name=f"{label} value",showlegend=False,cliponaxis=False,
            customdata=_trace_labels([r]),hovertemplate="%{customdata}<br>%{y:,.3f}<extra></extra>",
            marker=dict(size=8,color="#152b50",line=dict(color="white",width=1))))
    typ="Diagram" if b["single"] else "Envelope"
    title=f"Bridge {name} {typ} ({c})"
    summary=f"Max: {float(v['maximum'][c]):,.2f} {unit}  |  Min: {float(v['minimum'][c]):,.2f} {unit}"
    _,_,subtitle=_labels(b,c,"ULS · "+scope)
    return _style(fig,b,c,title,subtitle,summary,"envelope")

def load_case_figure(d,c,names,*,source_label="Imported load cases"):
    names=ordered_cases(names);styles=case_style(d["case_names"])
    if not names or any(n not in d["case_records"] for n in names):
        raise ValueError("Select imported OutputCases.")
    fig=go.Figure()
    x=[a[0] for a in d["keys"]]
    for name in names:
        b=case_force_data(d,name);v=b["components"][c];color,dash=styles[name]
        group="case:"+name
        if b["single"]:
            line(fig,x,v["lo"],escape(name),color=color,dash="dash" if c=="P" and not _normalized(name).startswith("PS") else dash,
                 custom=_trace_labels(v["lo_rows"]),mode="lines")
            fig.data[-1].legendgroup=group
        else:
            # Each multi-valued source is labeled and shown as its actual two
            # bounds, not an invented coincident state or one-sided magnitude.
            line(fig,x,v["hi"],escape(name)+" (Max/Min)",color=color,custom=_trace_labels(v["hi_rows"]),mode="lines")
            fig.data[-1].legendgroup=group
            line(fig,x,v["lo"],escape(name)+" Min",color=color,dash="dash",custom=_trace_labels(v["lo_rows"]),
                 mode="lines",showlegend=False)
            fig.data[-1].legendgroup=group
        # Preserve exact peak PS ordinate in the underlying tooltip; visible
        # value in summary below for all sources, not a BG40 constant.
    rs=[r for n in names for r in d["case_records"][n]]
    hi=max(rs,key=lambda r:r[c]);lo=min(rs,key=lambda r:r[c])
    name,unit=COMPONENTS[c]
    summary=f"Max: {hi[c]:,.2f} {unit}  |  Min: {lo[c]:,.2f} {unit}  ·  Native source signs"
    _,_,subtitle=_labels(d,c,f"{source_label} · {len(names)} case(s)")
    return _style(fig,d,c,f"{name} Diagram ({c}) by Load Case",subtitle,summary,"cases")

def word_png(fig):
    """Full-width high-res Word figure with matching Plotly trace data."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.ticker import MaxNLocator,FuncFormatter,MultipleLocator
    meta=fig.layout.meta;cases=meta["kind"]=="cases"
    f=Figure(figsize=(7.2,3.65),dpi=240)
    FigureCanvasAgg(f)
    ax=f.add_axes([.12,.15 if cases else .23,.59 if cases else .83,.61 if cases else .53])
    def clean(t):return unescape(str(t or ""))
    for t in fig.data:
        if t.visible in (False,"legendonly"):continue
        x=list(t.x);y=list(t.y);name=clean(t.name)
        if cases and t.showlegend is not False:
            name="\n".join(wrap(name,25,break_long_words=True,break_on_hyphens=False))
        label=name if t.showlegend is not False else "_nolegend_"
        if t.fill=="toself":
            ax.fill(x,y,color="#22d3ee",alpha=.46,linewidth=0,label=label,zorder=1)
            continue
        marker={"diamond":"D","circle":"o"}.get(t.marker.symbol,"o")
        ls={"dash":"--","dot":":","dashdot":"-."}.get(t.line.dash,"-") if "lines" in (t.mode or "") else "None"
        color=t.line.color or t.marker.color or BLUE
        ax.plot(x,y,color=color,linewidth=1.45 if cases else 1.25,linestyle=ls,
                marker=marker if "markers" in (t.mode or "") else None,
                markersize=4 if t.mode=="markers" else 2.5,
                label=label,zorder=4 if t.mode=="markers" else 3,clip_on=False)
    ax.axhline(0,color="#202020",lw=1.0,zorder=2)
    ax.grid(True,ls=":",lw=.55,color="#d1d5da");ax.set_axisbelow(True)
    for sp in ax.spines.values():sp.set_color("#8e99a5");sp.set_linewidth(.65)
    ax.set_xlim(*fig.layout.xaxis.range)
    if fig.layout.yaxis.range:ax.set_ylim(*fig.layout.yaxis.range)
    elif fig.layout.yaxis.autorange=="reversed":ax.invert_yaxis()
    ax.set_xlabel(clean(fig.layout.xaxis.title.text),fontsize=8.5)
    ax.set_ylabel(clean(fig.layout.yaxis.title.text),fontsize=8.5)
    ax.tick_params(labelsize=7.8)
    if isinstance(fig.layout.xaxis.dtick,(int,float)) and fig.layout.xaxis.dtick>0:
        ax.xaxis.set_major_locator(MultipleLocator(fig.layout.xaxis.dtick))
    else:ax.xaxis.set_major_locator(MaxNLocator(9,steps=[1,2,2.5,5,10]))
    ax.yaxis.set_major_locator(MaxNLocator(6,steps=[1,2,2.5,5,10]))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v,p:f"{v:,.4g}" if abs(v)<1 else f"{v:,.2f}".rstrip("0").rstrip(".")))
    f.text(.5,.968,clean(meta["title"]),ha="center",va="top",fontsize=11,fontweight="bold")
    f.text(.5,.915,"\n".join(wrap(clean(meta["subtitle"]),105)),ha="center",va="top",fontsize=8)
    f.text(.12,.795,clean(meta["summary"]),va="bottom",fontsize=8,
           bbox=dict(facecolor="#f8fafc",edgecolor="#d2d9e1",boxstyle="square,pad=.28"))
    handles,labels=ax.get_legend_handles_labels()
    if handles:
        if cases:
            ax.legend(handles,labels,loc="upper left",bbox_to_anchor=(1.025,1.015),
                      fontsize=7,title="Load Cases",title_fontsize=7.5,frameon=True,labelspacing=.48)
        else:
            ax.legend(handles,labels,loc="upper right",bbox_to_anchor=(1,-.26),
                      ncol=min(3,len(handles)),fontsize=7,frameon=False)
    b=BytesIO();f.savefig(b,format="png",dpi=240);f.clear();b.seek(0);return b
