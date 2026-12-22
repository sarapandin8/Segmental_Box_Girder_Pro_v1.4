"""Traceable Chapter 7 plot series. Preserve exact cut/side and case identity."""
from collections import defaultdict
from io import BytesIO
from core.report_style import ENVELOPE_BLUE, LIMIT_ORANGE, response_axes


def cut_key(r):
    return (r["x_m"],r["cut"],r["side"])


def ordered_rows(rows,fields,case=None):
    """Case=None means per-cut max across cases, not a simultaneous state."""
    by=defaultdict(list)
    for r in rows:
        if case is None or r["case"]==case:
            by[cut_key(r)].append(r)
    keys=sorted(by,key=lambda k:(k[0],0 if k[2]=="Before" else 1,k[1]))
    return [{"x_m":x,"cut":cid,"side":side,**{f:max(r[f] for r in by[(x,cid,side)]) for f in fields}} for x,cid,side in keys]


def joint_bound_figure(result):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    f=Figure(figsize=(7,2.6),layout="constrained",dpi=210);FigureCanvasAgg(f);ax=f.subplots()
    rows=ordered_rows(result["numeric_audit"]["rows"],["bound_kn"])
    ax.plot([r["x_m"] for r in rows],[r["bound_kn"] for r in rows],color=ENVELOPE_BLUE,
            label="Per-cut maximum across cases (diagnostic)",marker="o",ms=2,lw=.9)
    ax.axhline(result["demand_kn"],color=LIMIT_ORANGE,label="Adopted global demand bound",ls="--",lw=1)
    if result["resistance"]:
        cap=min(result["resistance"][k] for k in ("left_kn","right_kn"))
        ax.axhline(cap,color="#536e58",label="Lower web comparison resistance",ls=":",lw=1)
    ax.set_ylim(bottom=0)
    ax.set_title("Typical joint — required web force",fontsize=10)
    response_axes(ax,"Force per web (kN)")
    ax.legend(fontsize=7,loc="best")
    out=BytesIO();f.savefig(out,format="png");out.seek(0);f.clear();return out
