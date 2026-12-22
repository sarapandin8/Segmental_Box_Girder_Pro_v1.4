"""Source-traceable section illustrations for the restricted flexure review."""
from io import BytesIO
from core.report_style import response_axes, ENVELOPE_BLUE, LIMIT_ORANGE


def cut_order(k):
    return (k[0],0 if k[2]=="Before" else 1,k[1])


def case_span_series(review,case,face):
    """No interpolation across absent face or unresolved capacity."""
    rows=[r for r in review["rows"] if r["Case"]==case]
    keys=sorted({(r["Station (m)"],r["Cut"],r["Side"]) for r in rows},key=cut_order)
    by={(r["Station (m)"],r["Cut"],r["Side"]):r for r in rows if r["Compression face"]==face}
    return dict(keys=keys,mu=[by[k]["Mu (kN·m)"] if k in by else None for k in keys],
                mr=[by[k]["Mr bound (kN·m)"] if k in by else None for k in keys],
                dc=[by[k]["D/C"] if k in by else None for k in keys],
                unresolved=sum(k in by and by[k]["D/C"] is None for k in keys))


def moment_figure(review,case):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    f=Figure(figsize=(7.,3.4),layout="constrained",dpi=200);FigureCanvasAgg(f)
    for ax,face in zip(f.subplots(1,2,sharey=True,sharex=True),("Top","Bottom")):
        d=case_span_series(review,case,face)
        x=[k[0] for k in d["keys"]]
        for name,field,color,style in (("Mu","mu",LIMIT_ORANGE,"--"),("Mr lower bound","mr",ENVELOPE_BLUE,"-")):
            ax.plot(x,[float("nan") if v is None else v for v in d[field]],style+"o",
                    lw=1,ms=2.3,color=color,label=name)
        if not any(v is not None for v in d["mu"]):
            ax.text(.5,.5,"No demand in this direction",transform=ax.transAxes,ha="center",fontsize=8)
        ax.set_xlim(review["config"]["start_m"],review["config"]["end_m"])
        ax.set_title(f"{face} compression"+(f" — {d['unresolved']} unresolved" if d["unresolved"] else ""),fontsize=9)
        response_axes(ax,"Moment magnitude (kN·m)" if face=="Top" else "")
        ax.legend(fontsize=7,loc="best")
    b=BytesIO();f.savefig(b,format="png");b.seek(0);f.clear();return b


def section_figure(review,row):
    """Actual section outline/voids, c/a and equivalent tendon depth only.

    Shows actual endpoint block sizes, not one fictitious simultaneous state
    or an actual tendon cage/pressure distribution.
    """
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.patches import Polygon, Rectangle
    poly=review["section_outline"]
    outer=poly["outer"][0];holes=poly["hole"]
    ymin=min(y for x,y in outer);ymax=max(y for x,y in outer)
    xmin=min(x for x,y in outer);xmax=max(x for x,y in outer)
    top=row["Compression face"]=="Top"
    def local(v):return [(x/1000,(ymax-y)/1000 if top else (y-ymin)/1000) for x,y in v]
    outer=local(outer);holes=[local(v) for v in holes]
    ends=[("Pu min",row["low"])]
    if row["Pu min (kN)"]!=row["Pu max (kN)"]:ends.append(("Pu max",row["high"]))
    f=Figure(figsize=(7.,3.6),layout="constrained",dpi=200);FigureCanvasAgg(f)
    axes=f.subplots(len(ends),1,squeeze=False).ravel()
    for ax,(label,v) in zip(axes,ends):
        ax.add_patch(Polygon(outer,closed=True,facecolor="#e7edf2",edgecolor="#26465d",lw=1))
        # Fill only concrete within the compression block by clipping the
        # actual outline with a rectangular half-plane; voids stay white.
        if v is not None:
            patch=Polygon(outer,closed=True,facecolor="#e7aa63",alpha=.68,edgecolor="none")
            clip=Rectangle((xmin/1000-1,0),(xmax-xmin)/1000+2,v["a"]/1000,transform=ax.transData)
            ax.add_patch(patch);patch.set_clip_path(clip)
        for h in holes:ax.add_patch(Polygon(h,closed=True,facecolor="white",edgecolor="#26465d",lw=.8))
        if v is not None:
            ax.axhline(v["a"]/1000,color="#b8691a",lw=.9,label=f"a = {v['a']:.1f} mm")
            ax.axhline(v["c"]/1000,color="#b8691a",ls="--",lw=.9,label=f"c = {v['c']:.1f} mm")
        ax.axhline(row["d0 (mm)"]/1000,color="#626262",ls=":",lw=.9,label=f"d0 = {row['d0 (mm)']:.1f} mm")
        ax.axhline(row["dp (mm)"]/1000,color=ENVELOPE_BLUE,ls="-.",lw=.9,label=f"dp = {row['dp (mm)']:.1f} mm")
        ax.set(xlim=(xmin/1000-.15,xmax/1000+.15),ylim=((ymax-ymin)/1000+.12,-.12),aspect="equal",ylabel="Depth (m)")
        ax.set_title(f"{label}: {row['Compression face'].lower()} compression"+(" — unresolved" if v is None else ""),loc="left",fontsize=9)
        ax.legend(fontsize=7,loc="upper left",bbox_to_anchor=(1.01,1),frameon=False)
        ax.tick_params(labelsize=7);ax.set_xlabel("Section horizontal coordinate (m)",fontsize=8)
    b=BytesIO();f.savefig(b,format="png");b.seek(0);f.clear();return b
