"""CSI reference chart, independent of app acceptance."""
from plotly.graph_objects import Figure
from visualization.report_span_figures import layout, envelope, line, ORANGE, THIRD, SECOND

def comparison_chart(result, *, invert=True):
    rows=result["rows"]; x=[r["x"] for r in rows]
    labels=[f"Cut {r['Cut']} {r['Location']} · CSI station {r['Station']:.5f} m" for r in rows]
    f=Figure()
    envelope(f,x,[r["DemandMin"] for r in rows],[r["DemandMax"] for r in rows],
             names=("CSI demand min","CSI demand max"),lo_custom=labels,hi_custom=labels)
    line(f,x,[r["ResistPos"] for r in rows],"CSI + resistance",color=ORANGE,custom=labels)
    line(f,x,[-r["ResistNeg"] for r in rows],"CSI − resistance",color=ORANGE,custom=labels)
    line(f,x,[r["AppDemandMax"] for r in rows],"App raw M3 max",color=SECOND,dash="dash",custom=labels)
    line(f,x,[r["AppDemandMin"] for r in rows],"App raw M3 min",color=SECOND,dash="dash",custom=labels)
    for label,field,sign in (("App + review bound","AppMrPos",1),("App − review bound","AppMrNeg",-1)):
        vals=[None if r[field] is None else sign*r[field] for r in rows]
        if any(v is not None for v in vals):
            line(f,x,vals,label,color=THIRD,dash="dot",custom=labels)
    layout(f,"ULS flexure — CSI benchmark vs app","Signed M3 (kN·m)",subtitle=f"{result['bridge']} · CSI AASHTO 2014 / app AASHTO 2020 restricted review",
           extent=[min(x),max(x)])
    if invert:f.update_yaxes(autorange="reversed", title="Signed M3 (kN·m) · positive down")
    return f
