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
    from visualization.report_span_figures import joint_chart, png
    return png(joint_chart(result))
