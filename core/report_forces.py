"""Presentation-only raw Bridge Object Forces plots and scalar extrema.
No imported force is rescaled, combined, or used as evidence of design acceptance.
"""
from collections import defaultdict
from io import BytesIO
from math import isfinite, isclose

from docx.shared import Inches
from core.fea_results import (STAGE_LABELS, FORCE_COMPONENTS, stage_integrity_gates,
                              SOURCE_STATE_SINGLE, SOURCE_STATE_COMPONENT_ENVELOPE)
from core.report_style import chapter, CONTENT_WIDTH, response_axes, ENVELOPE_BLUE, ENVELOPE_FILL, report_mode

META={"P":("Axial force P","kN"),"V2":("Shear V2","kN"),
      "T":("Torsion T","kN·m"),"M3":("Bending M3","kN·m")}


def force_stage_data(payload,stage,bridge):
    """Check saved normalized records again, not the cached envelope ordinates."""
    if not bridge or not isinstance(payload,dict) or payload.get("stage")!=stage:
        raise ValueError("Missing or wrong stage payload.")
    if payload.get("bridge_objects")!=[bridge]:
        raise ValueError("Bridge object does not match active span.")
    gates=stage_integrity_gates(payload,bridge)
    if not gates or any(g["Status"]!="READY" for g in gates):
        raise ValueError("; ".join(g["Gate"] for g in gates if g["Status"]!="READY") or "No integrity checks.")
    rows=payload["records"]
    bycut=defaultdict(list); groups=defaultdict(dict); seen=set(); cases=defaultdict(set)
    for r in rows:
        cut=int(r["SectCutNum"]); x=float(r["Distance"]); source=int(r["SourceRow"])
        if cut<=0 or cut!=float(r["SectCutNum"]) or source<=0 or source!=float(r["SourceRow"]) or source in seen:
            raise ValueError("Invalid or repeated cut/source-row identifier.")
        seen.add(source)
        case=r["OutputCase"]; step=r["StepType"]
        if (r["BridgeObj"]!=bridge or not str(case).strip() or not str(r["CaseType"]).strip()
                or step not in ("","Min","Max") or r["LocType"] not in ("Before","After")
                or r["SourceState"]!=(SOURCE_STATE_SINGLE if step=="" else SOURCE_STATE_COMPONENT_ENVELOPE)):
            raise ValueError("Source row case, step type, object or semantics invalid.")
        if not all(isfinite(float(r[k])) for k in ("Distance",*FORCE_COMPONENTS)):
            raise ValueError("Nonfinite source values.")
        key=(x,cut,r["LocType"]); bycut[key].append(r); cases[case].add(step)
        group=groups[(case,cut)]
        if step in group:raise ValueError("Repeated case/step at a section cut.")
        group[step]=r
    if any(types not in ({""},{"Min","Max"}) for types in cases.values()):
        raise ValueError("Incomplete or mixed Min/Max case.")
    for (case,cut),group in groups.items():
        if set(group)!=cases[case]:raise ValueError("Incomplete case/step cut.")
        if set(group)=={"Min","Max"} and any(float(group["Min"][k])>float(group["Max"][k])+1e-9 for k in FORCE_COMPONENTS):
            raise ValueError("Reversed Min/Max scalar ordinates; verify export.")
    # Distinct cuts can occupy the same station. Do not collapse them.
    keys=sorted(bycut,key=lambda k:(k[0],0 if k[2]=="Before" else 1,k[1]))
    if not keys:raise ValueError("Empty force source.")
    summary=payload["summary"]
    if (not isclose(keys[0][0],float(summary["distance_min_m"]),abs_tol=1e-7,rel_tol=0)
        or not isclose(keys[-1][0],float(summary["distance_max_m"]),abs_tol=1e-7,rel_tol=0)
        or len(cases)!=int(summary["output_cases"])):
        raise ValueError("Stored source extent/case count differs from raw rows.")
    return _force_data(rows,keys,bridge)


def _force_data(rows,keys,bridge):
    """Build scalar bounds on an already-validated common cut map."""
    bycut=defaultdict(list)
    grouped=defaultdict(list)
    for r in rows:
        bycut[(float(r["Distance"]),int(r["SectCutNum"]),r["LocType"])].append(r)
        grouped[r["OutputCase"]].append(r)
    def bound(rs,k,upper):
        return min(rs,key=lambda r:((-1 if upper else 1)*float(r[k]),int(r["SourceRow"])))
    data={}
    for k in FORCE_COMPONENTS:
        lo=[bound(bycut[key],k,False) for key in keys]
        hi=[bound(bycut[key],k,True) for key in keys]
        data[k]={"lo":[float(r[k]) for r in lo],"hi":[float(r[k]) for r in hi],
                 "lo_rows":lo,"hi_rows":hi,"minimum":bound(rows,k,False),"maximum":bound(rows,k,True)}
    return {"keys":keys,"components":data,"cases":len(grouped),"rows":len(rows),
            "bridge":bridge,"case_names":sorted(grouped),"case_records":dict(grouped),
            "records":rows,"single":len(grouped)==1 and all(r["StepType"]=="" for r in rows)}


def case_force_data(d,case):
    if case is None:return d
    if case not in d["case_records"]:raise ValueError("OutputCase is not present in the validated source.")
    return _force_data(d["case_records"][case],d["keys"],d["bridge"])


def force_view_payload(payload,d):
    """Read-only source-view snapshot. Rebuild displayed tables from raw rows."""
    from core.fea_results import _case_summary, source_semantics_summary
    import pandas as pd
    frame=pd.DataFrame(d["records"])
    def trace(r):
        return {k:r[k] for k in ("OutputCase","StepType","SourceState","SourceRow")}
    env=[]
    candidates=defaultdict(int)
    for r in d["records"]:candidates[int(r["SectCutNum"])]+=1
    for idx,(x,cut,side) in enumerate(d["keys"]):
        row={"BridgeObj":d["bridge"],"SectCutNum":cut,"Distance":x,"LocType":side,"CandidateRows":candidates[cut]}
        for k,v in d["components"].items():
            for field,short in (("min","lo"),("max","hi")):
                row[f"{k}_{field}"]=v[short][idx]
                row[f"{k}_{field}_source"]=trace(v[short+"_rows"][idx])
        env.append(row)
    return {**payload,"records":d["records"],"envelopes":env,
            "summary":{**payload["summary"],"rows":d["rows"],"output_cases":d["cases"],
                       "rows_per_cut_min":min(candidates.values()),"rows_per_cut_max":max(candidates.values())},
            "case_summary":_case_summary(frame),"source_semantics":source_semantics_summary(frame)}


def _figure(d):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.ticker import MaxNLocator, ScalarFormatter
    f=Figure(figsize=(7.0,4.7),layout="constrained",dpi=210)
    FigureCanvasAgg(f)
    axes=f.subplots(2,2,sharex=True)
    x=[k[0] for k in d["keys"]]
    for ax,k in zip(axes.flat,FORCE_COMPONENTS):
        title,unit=META[k]; v=d["components"][k]
        response_axes(ax,unit)
        ax.set_title(title+(" · positive down" if k=="M3" else ""),fontsize=10,loc="left",fontweight="bold")
        ax.axhline(0,color="#303030",linewidth=1.0)
        if not d["single"]:
            ax.fill_between(x,v["lo"],v["hi"],color=ENVELOPE_FILL,alpha=.65)
            ax.plot(x,v["hi"],color=ENVELOPE_BLUE,lw=1.05,marker=".",ms=2.4,label="Upper")
            ax.plot(x,v["lo"],color=ENVELOPE_BLUE,lw=1.05,ls="-",marker=".",ms=2.4,label="Lower")
        else:ax.plot(x,v["lo"],color=ENVELOPE_BLUE,lw=1.1,marker=".",ms=3)
        fmt=ScalarFormatter(useOffset=False);fmt.set_scientific(False);ax.yaxis.set_major_formatter(fmt)
        ax.yaxis.set_major_locator(MaxNLocator(5,steps=[1,2,2.5,5,10]))
        ax.xaxis.set_major_locator(MaxNLocator(6,steps=[1,2,2.5,5,10]))
        if x[0]!=x[-1]:ax.set_xlim(x[0],x[-1])
        if ax in axes[0]:ax.set_xlabel("")
        if k=="M3":ax.invert_yaxis()
        if k=="P" and not d["single"]:ax.legend(fontsize=7,loc="best")
    s=BytesIO();f.savefig(s,format="png",dpi=210);f.clear();s.seek(0);return s


def add_forces(doc,project,table,readiness,handoff_status_text):
    """Source-only stage displays; design gates remain separate."""
    chapter(doc,5)
    doc.add_heading("5.1 Analysis results and source trace",2)
    doc.add_paragraph("Imported CSiBridge Bridge Object Forces, native signs and units (M3 axis positive downward; numerical signs unchanged). Source-integrity review does not confirm load combination coefficients, Include Tendon Forces setting, actual model or final prestress adoption. No design demand is approved by this chapter.")
    doc.add_paragraph("Prestress handoff status: "+handoff_status_text)
    src=project.get("fea_results",{}).get("stage_imports",{})
    bridge=project.get("project",{}).get("bridge_object","")
    data={}; rows=[]
    for stage,label in STAGE_LABELS.items():
        p=src.get(stage,{})
        try:
            data[stage]=force_stage_data(p,stage,bridge)
            status="Source integrity ready"
        except (ValueError,TypeError,KeyError,ArithmeticError,AttributeError) as exc:
            status="WITHHELD — "+str(exc)
        rows.append((label,p.get("filename","Not imported") if isinstance(p,dict) else "Invalid",
                     str(p.get("sha256",""))[:12] or "—" if isinstance(p,dict) else "—",status))
    table(doc,["Stage","Workbook","SHA-256 prefix","Report source status"],rows,[1.2,2.2,1.0,2.2])
    doc.add_paragraph("Unverified analysis outputs only. Each stage is shown independently on its imported station map; no cross-stage subtraction or resampling. A shaded range is a component-wise envelope over all imported cases at each cut, not one simultaneous load vector.")
    if data:
        doc.add_heading("Recorded program metadata",3)
        table(doc,["Stage","Program / version","Recorded bridge code"],[
            (STAGE_LABELS[stage],str(src[stage].get("program_control",{}).get("ProgramName") or "Not set")
             +" / "+str(src[stage].get("program_control",{}).get("Version") or "Not set"),
             str(src[stage].get("program_control",{}).get("BridgeCode") or "Not set")) for stage in data
        ],[1.4,2.75,2.45])
        doc.add_paragraph("Program metadata is descriptive; it does not establish the code or coefficients used to define each exported load combination.",style="Caption")
    doc.add_heading("Calculation readiness",3)
    if readiness:table(doc,["Section","Current scope"],readiness,[2.2,4.4])
    _add_load_case_diagrams(doc,project)
    for i,(stage,label) in enumerate(STAGE_LABELS.items(),2):
        h=doc.add_heading(f"5.{i} {label} force diagrams",2)
        if stage in data:
            # Dedicate one readable page per valid stage; the four diagrams
            # and governing source rows stay together in normal-sized reports.
            h.paragraph_format.page_break_before=report_mode(doc)!="compact"
        if stage not in data:
            doc.add_paragraph("No source-integrity-ready force diagrams or extrema for this stage.")
            continue
        d=data[stage]
        doc.add_paragraph(f"{d['rows']} source rows, {d['cases']} output case(s), {len(d['keys'])} section cuts; station range {d['keys'][0][0]:.4f}–{d['keys'][-1][0]:.4f} m. "+("One single-state case." if d["single"] else "Independent scalar extrema across the imported cases.")).paragraph_format.keep_with_next=True
        if stage=="uls":
            from visualization.force_diagrams import uls_envelope_figure,word_png
            from core.load_case_diagrams import selected_uls_case
            scope=selected_uls_case(project,d)
            # Always include overall ULS so a selected output case cannot hide
            # controlling extrema from the report. Selected case is additional.
            for n,k in enumerate(FORCE_COMPONENTS,1):
                _add_force_picture(doc,word_png(uls_envelope_figure(d,k)),
                    f"Figure 5-{i-1}.{n}. ULS {k} — all imported cases; signed scalar bounds, native source signs.")
            if scope is not None:
                doc.add_heading("Selected ULS OutputCase — "+scope,3)
                for n,k in enumerate(FORCE_COMPONENTS,1):
                    _add_force_picture(doc,word_png(uls_envelope_figure(d,k,scope)),
                        f"Figure 5-{i-1}S.{n}. ULS {k} — {scope}; selected source case only.")
        else:
            _add_force_picture(doc,_figure(d),
                f"Figure 5-{i-1}. {label}: signed P, V2, T and M3. Before/After cuts retained; joining segments guide the eye only; no response inferred between cuts.")
        extrema=[]
        for k,v in d["components"].items():
            for name,r in (("Min",v["minimum"]),("Max",v["maximum"])):
                extrema.append((k+" "+name,f"{float(r[k]):,.2f}",META[k][1],
                    f"{float(r['Distance']):.4f} / {r['SectCutNum']} / {r['LocType']}",
                    f"{r['OutputCase']} / {r['StepType'] or 'Single'} / row {r['SourceRow']}"))
        table(doc,["Component","Value","Unit","Station (m) / cut / side","Case / step / Excel row"],extrema,[.85,.9,.68,1.65,2.5])


def _add_force_picture(doc,image,caption):
    doc.add_picture(image,width=Inches(CONTENT_WIDTH))
    doc.paragraphs[-1].paragraph_format.keep_with_next=True
    p=doc.add_paragraph(caption,style="Caption")
    p.paragraph_format.keep_with_next=False


def _add_load_case_diagrams(doc,project):
    from core.load_case_diagrams import load_case_source,validated_load_case_data,selected_basic_cases
    from visualization.force_diagrams import load_case_figure,case_batches,word_png
    h=doc.add_heading("5.1.1 Force diagrams by load case",3)
    p=load_case_source(project)
    if not p:
        doc.add_paragraph("No individual load-case workbook imported. Basic load effects cannot be reconstructed from ULS/SLS envelopes.")
        return
    try:
        d=validated_load_case_data(project)
    except (ValueError,TypeError,KeyError,ArithmeticError,AttributeError) as exc:
        doc.add_paragraph("WITHHELD — "+str(exc));return
    names=selected_basic_cases(project,d)
    if not names:
        doc.add_paragraph("No load cases selected for report output.");return
    if report_mode(doc)!="compact":h.paragraph_format.page_break_before=True
    doc.add_paragraph(f"Source: {p.get('filename','—')} | SHA-256 {p.get('sha256_12','—')} | "
                      f"Bridge Object {d['bridge']} | {len(names)} of {d['cases']} imported OutputCases selected. "
                      "Native signed CSiBridge results. Multi-valued cases: solid Max and dashed Min; "
                      "a named Net Static combination is included only if actually imported and selected. "
                      "No load factors or combined effects inferred. Before/After cuts retained.")
    if len(names)!=d["cases"]:
        doc.add_paragraph("Not selected for diagrams: "+", ".join(n for n in d["case_names"] if n not in names))
    for i,batch in enumerate(case_batches(names),1):
        if len(case_batches(names))>1:doc.add_heading(f"Load case group {i}",3)
        for c in ("P","V2","M3","T"):
            _add_force_picture(doc,word_png(load_case_figure(d,c,batch)),
                f"Figure 5-LC{i}.{c}. {META[c][0]} — imported load cases; {len(batch)} selected OutputCases.")


def add_case_extrema_appendix(doc,project,table):
    """Detailed-only case extrema. Reuse exact stage integrity gate; do not
    aggregate across dissimilar cases or imply a concurrent P/V/T/M vector."""
    heading=doc.add_heading("Appendix A — Imported force extrema by output case",2)
    heading.paragraph_format.page_break_before=True
    doc.add_paragraph("Each component is independently bounded within its own output case, not a concurrent force vector. Values use native source signs and units; cut identifiers, side and Excel source rows are retained. No resistance or design acceptance is established.")
    src=project.get("fea_results",{}).get("stage_imports",{})
    bridge=project.get("project",{}).get("bridge_object","")
    for stage,label in STAGE_LABELS.items():
        doc.add_heading(label,3)
        p=src.get(stage,{})
        try:
            force_stage_data(p,stage,bridge)
        except (ValueError,TypeError,KeyError,ArithmeticError,AttributeError) as exc:
            doc.add_paragraph("WITHHELD — "+str(exc))
            continue
        grouped=defaultdict(list)
        for r in p["records"]:grouped[r["OutputCase"]].append(r)
        for case,rs in sorted(grouped.items()):
            doc.add_paragraph(f"{case} — {len(rs)} imported rows",style="Heading 3")
            extrema=[]
            for k in FORCE_COMPONENTS:
                for tag,sign in (("Min",1),("Max",-1)):
                    r=min(rs,key=lambda row:(sign*float(row[k]),int(row["SourceRow"])))
                    extrema.append((k+" "+tag,f"{float(r[k]):,.2f}",META[k][1],
                        f"{float(r['Distance']):.4f} / {r['SectCutNum']} / {r['LocType']}",
                        f"{r['StepType'] or 'Single'} / row {r['SourceRow']}"))
            t=table(doc,["Component","Value","Unit","Station (m) / cut / side","Step / Excel row"],extrema,[.85,.9,.68,2.05,2.1])
            # A case table is short; retain its heading and all eight rows on
            # one page to prevent orphaned values with no case identification.
            for row in t.rows[:-1]:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        paragraph.paragraph_format.keep_with_next=True
