"""Report chapters 1–3: saved input register, existing load helper traces and
source-gated geometry plots. Never infer CSI model settings or approval from
project defaults, source filenames, case names or a historical report.
"""
from io import BytesIO
from math import isfinite, isclose, sqrt
import re

from docx.shared import Inches
from core.report_style import chapter, CONTENT_WIDTH, response_axes
from core.load_models import (sdl_totals, en_dynamic_factor_standard_maintenance,
    longitudinal_force_en1991, hunting_force_en1991, wind_load_en1991_dpt_auto)
from core.calculations import en_centrifugal_percentage
from core.section_geometry import (calculate_section_properties,
    normalize_coordinate_rows, section_loop_polygons)
from core.sls_stress_review import section_basis
from core.tendon_adoption import (adopted_tendon_area_basis, tendon_model_status,
    tendon_model_fingerprint)
from core.segmental_loss import validate_schedule, source_span
from core.fea_results import STAGE_LABELS, stage_integrity_gates


def _number(v, *, positive=False):
    if isinstance(v, bool):
        raise ValueError("Boolean is not a numeric input.")
    x=float(v)
    if not isfinite(x) or (positive and x<=0):
        raise ValueError("Missing or invalid numeric input.")
    return x


def _fmt(v, n=3):
    try:
        return f"{_number(v):,.{n}f}"
    except (ValueError, TypeError, OverflowError):
        return "Not set / invalid"


def _text(v):
    return str(v) if v is not None and str(v).strip() else "Not set"


def _props(table, doc, d, fields):
    table(doc,["Parameter","Stored value","Unit"],[
        (label,_fmt(d.get(k),nd),unit) for label,k,unit,nd in fields
    ],[3.45,2.0,1.1])


def _note(doc, text):
    return doc.add_paragraph(text,style="Caption")


def _warn(doc, text):
    p=doc.add_paragraph()
    p.add_run("REVIEW — ").bold=True
    p.add_run(text)


def _picture(doc, stream, caption):
    doc.add_picture(stream,width=Inches(CONTENT_WIDTH))
    doc.paragraphs[-1].paragraph_format.keep_with_next=True
    _note(doc,caption)


def _ready_stages(project):
    active=project.get("project",{}).get("bridge_object","")
    src=project.get("fea_results",{}).get("stage_imports",{})
    out={}
    for stage in STAGE_LABELS:
        v=src.get(stage,{})
        try:
            gates=stage_integrity_gates(v,active)
            if not gates or any(x["Status"]!="READY" for x in gates):
                continue
            if v.get("stage")!=stage or not v.get("records") or v.get("bridge_objects")!=[active]:
                continue
            out[stage]=v
        except (ValueError,TypeError,KeyError,OverflowError,AttributeError):
            continue
    return out


def _sdl(doc,lc,bridge,table,sheet):
    doc.add_heading("1.3.2 Superimposed dead load (SDL)",3)
    rows=lc.get("sdl_components",[])
    active=[]; display=[];bad=False
    if not isinstance(rows,list):
        rows=[];bad=True
    for row in rows:
        # Report row state, even archived rows. Do not silently normalize a
        # contradictory flag or coerce missing/negative values to zero.
        if not isinstance(row,dict):
            bad=True;continue
        enabled=row.get("Include",True)
        archived=row.get("Archived",False)
        if type(enabled) is not bool or type(archived) is not bool or (enabled and archived):
            bad=True
        try:
            a,b=(_number(row[k]) for k in ("Single Track (kN/m)","Double Track (kN/m)"))
            if min(a,b)<0:raise ValueError("negative SDL")
        except (TypeError,ValueError,KeyError,OverflowError):
            a=b=None;bad=True
        if enabled is True and archived is False and a is not None:
            active.append(row)
        display.append((_text(row.get("Component")),_fmt(a,2),_fmt(b,2),
                       "Included" if enabled is True and archived is False else "Archived / excluded",
                       _text(row.get("Source"))))
    if display:
        table(doc,["Component","Single (kN/m)","Double (kN/m)","State","Source"],display,[2.25,.85,.85,1.0,1.65])
    else:
        _warn(doc,"SDL component schedule is missing.")
    if bad or not active:
        _warn(doc,"SDL schedule has missing, invalid or inconsistent records; totals withheld.")
        return
    totals=sdl_totals(active)
    branch=bridge.get("number_of_tracks")
    if branch not in ("Single Track","Double Track"):
        _warn(doc,"Select the actual track basis; no selected SDL is assumed.")
        return
    key="single" if branch=="Single Track" else "double"
    proposed=totals[key+"_total"]
    # Show actual terms from included rows, not a fabricated multiplication.
    def expression(column):
        vals=[_number(t[column]) for t in active]
        if len(vals)<=12:
            return " + ".join(f"{v:.2f}" for v in vals)
        return f"Sum of {len(vals)} included rows above"
    sheet(doc,[
        ("Single track total","Σ wi (single)",expression("Single Track (kN/m)"),_fmt(totals["single_total"],2),"kN/m"),
        ("Double track total","Σ wi (double)",expression("Double Track (kN/m)"),_fmt(totals["double_total"],2),"kN/m")
    ])
    try:
        adopted=_number(lc["design_sdl_"+key+"_kn_m"])
        if adopted<0:raise ValueError()
    except (ValueError,TypeError,KeyError,OverflowError):
        _warn(doc,"Entered FEA SDL value is missing or invalid.");return
    sheet(doc,[
        ("Entered FEA SDL","Stored "+branch+" value",_fmt(adopted,2),_fmt(adopted,2),"kN/m"),
        ("Difference","Entered − schedule",f"{adopted:.2f} − {proposed:.2f}",_fmt(adopted-proposed,2),"kN/m")
    ])
    if not isclose(adopted,proposed,rel_tol=0,abs_tol=.005):
        _warn(doc,f"Entered {branch} FEA SDL differs from the component schedule. Confirm the actual modeled and sustained values; neither is silently substituted.")
    else:
        _note(doc,"Schedule agrees numerically with the entered FEA SDL; actual modeled load is not verified.")


def _rail_actions(doc,lc,rail,pr,table,sheet):
    doc.add_heading("1.3.3 Railway live load and dynamic factor",3)
    table(doc,["Stored parameter","Value"],[
        ("Live-load model",_text(lc.get("live_load_model"))),
        ("Vertical load classification factor",_fmt(lc.get("u20_scale_factor"),3)),
        ("Uniform load (kN/m)",_fmt(lc.get("u20_udl_kn_m"),2)),
        ("Axle description",_text(lc.get("u20_axle_label"))),
        ("Entered dynamic factor",_fmt(lc.get("dynamic_factor_design"),3))
    ],[2.8,3.8])
    try:
        l,r=(_number(lc[k],positive=True) for k in ("dynamic_L_left_m","dynamic_L_right_m"))
        adopted=_number(lc["dynamic_factor_design"],positive=True)
        d=en_dynamic_factor_standard_maintenance(l,r)
        if not isfinite(d["phi"]):raise ValueError()
        sheet(doc,[
            ("Determinant length Lφ","min(Lleft, Lright)",f"min({l:.3f}, {r:.3f})",_fmt(d["Lphi_m"],3),"m"),
            ("Calculated factor φ","2.16/(√Lφ − 0.20) + 0.73",f"2.16/(√{d['Lphi_m']:.3f} − 0.20) + 0.73",_fmt(d["phi"],4),"—"),
            ("Entered factor","Stored FEA input",_fmt(adopted,4),_fmt(adopted,4),"—")
        ])
        _note(doc,"Existing app standard-maintenance expression (EN 1991-2 reference). Confirm determinant length, applicable maintenance and dynamic allowance, and that CSI applies it once. The entered value is not replaced.")
        if adopted<d["phi"]-0.00005:
            _warn(doc,"Entered dynamic factor is below the app's calculated value; review before use.")
    except (TypeError,ValueError,KeyError,OverflowError):
        _warn(doc,"Dynamic-factor calculation withheld: invalid determinant length or entered factor.")
    doc.add_heading("1.3.4 Longitudinal and nosing actions",3)
    try:
        length,span,tra,br,tc,bc=(_number(v,positive=True) for v in (
            lc["lf_length_m"],pr["span_m"],lc["lf_traction_kn_m"],lc["lf_braking_kn_m"],lc["lf_traction_cap_kn"],lc["lf_braking_cap_kn"]))
        lf=longitudinal_force_en1991(length,span,tra,br,tc,bc)
        sheet(doc,[
            ("Traction","min(qLa L, cap)",f"min({tra:.3f} × {length:.3f}, {tc:.2f})",_fmt(lf["Qlak_kn"],2),"kN"),
            ("Braking","min(qLb L, cap)",f"min({br:.3f} × {length:.3f}, {bc:.2f})",_fmt(lf["Qlbk_kn"],2),"kN"),
            ("Governing LF","max(QLa, QLb)",f"max({lf['Qlak_kn']:.2f}, {lf['Qlbk_kn']:.2f})",_fmt(lf["LF_design_kn"],2),"kN"),
            ("Equivalent line load","LF / nominal span",f"{lf['LF_design_kn']:.2f} / {span:.3f}",_fmt(lf["LF_design_kn_m"],3),"kN/m")
        ])
        _note(doc,"Existing EN 1991-2 longitudinal action helper. The line-load conversion uses the stored nominal span, not the cut extent or a verified bearing length.")
    except (TypeError,ValueError,KeyError,OverflowError):
        _warn(doc,"Longitudinal action withheld: invalid input.")
    try:
        q,alpha=(_number(lc[k],positive=True) for k in ("hf_qsk_kn","hf_alpha"))
        override=lc.get("hf_reduce_alpha_below_one",False)
        if type(override) is not bool:raise ValueError()
        h=hunting_force_en1991(q,alpha,override)
        multiplied=alpha>=1 or override
        sheet(doc,[("Nosing action","Qsk × α" if multiplied else "Qsk",f"{q:.3f} × {alpha:.3f}" if multiplied else f"{q:.3f} (α = {alpha:.3f})",_fmt(h["HF_adopted_kn"],2),"kN")])
        _note(doc,h["decision_basis"]+". Existing helper; confirm load classification and placement.")
        if alpha<1 and override:_warn(doc,"Sub-unity nosing reduction is a stored user override; verify the project authorization.")
    except (ValueError,TypeError,KeyError,OverflowError):
        _warn(doc,"Nosing action withheld: invalid input.")
    doc.add_heading("1.3.5 Centrifugal action",3)
    condition=rail.get("cf_track_condition")
    if condition in ("Straight track","Straight track / no horizontal curve"):
        _note(doc,"Stored track condition is straight; the app reports zero CF. Verify the actual alignment.")
        if rail.get("cf_include_in_fea") is True:_warn(doc,"Stored straight-track setting conflicts with CF inclusion.")
    elif condition in ("Curved track / finite radius","Curved track","Straight / very large radius","Large-radius curve / near-straight"):
        try:
            v,rad,lf=(_number(rail[k],positive=True) for k in ("speed_kmh","radius_m","Lf_m"))
            if v>300:raise ValueError("speed beyond existing helper scope")
            c=en_centrifugal_percentage(v,rad,lf)
            sheet(doc,[
                ("Basic factor","V² / (127 R)",f"{v:.3f}² / (127 × {rad:.3f})",_fmt(c["C_basic"],5),"—"),
                ("Speed/length reduction","f(V, Lf)","Existing rail helper",_fmt(c["f"],5),"—"),
                ("Reduced CF / LL","100 × Cbasic × f",f"100 × {c['C_basic']:.6f} × {c['f']:.6f}",_fmt(c["C_percent"],3),"%")
            ])
            _note(doc,"Stored FEA setting: "+("include CF" if rail.get("cf_include_in_fea") is True else "factor only / not included" if rail.get("cf_include_in_fea") is False else "not confirmed")+". Actual direction, magnitude, loaded length and case factors require confirmation.")
        except (ValueError,TypeError,KeyError,OverflowError):
            _warn(doc,"CF calculation withheld: invalid radius, speed or loaded length.")
    else:_warn(doc,"Track condition not confirmed; CF calculation withheld.")


def _wind_and_eq(doc,lc,pr,table,sheet):
    doc.add_heading("1.3.6 Wind action",3)
    # Match app automatic route, which computes projected area using nominal
    # span; don't silently override a recorded manual-C route.
    table(doc,["Stored parameter","Value"],[
        ("Location / group",_text(lc.get("wind_province"))+" / "+_text(lc.get("wind_reference_group"))),
        ("Width / reference elevation (m)",_fmt(lc.get("wind_b_m"))+" / "+_fmt(lc.get("wind_ze_m"))),
        ("Reference depths, bare / with train (m)",_fmt(lc.get("wind_dtot_ws_m"))+" / "+_fmt(lc.get("wind_dtot_ws_wl_m")))
    ],[3,3.6])
    try:
        if lc.get("wind_use_manual_c") is not False:raise ValueError()
        rho,v0,cd,cs,b,db,dl,z,L=(_number(v,positive=True) for v in (
            lc["wind_air_density_kg_m3"],lc["wind_vb0_m_s"],lc["wind_cdir"],lc["wind_cseason"],lc["wind_b_m"],
            lc["wind_dtot_ws_m"],lc["wind_dtot_ws_wl_m"],lc["wind_ze_m"],pr["span_m"]))
        if z>50:raise ValueError()
        w=wind_load_en1991_dpt_auto(rho,v0,cd,cs,b,db,dl,z,L)
        sheet(doc,[
            ("Basic velocity","cdir cseason vb0",f"{cd:.3f} × {cs:.3f} × {v0:.3f}",_fmt(w["vb_m_s"],2),"m/s"),
            ("Velocity pressure","0.5 ρ vb²",f"0.5 × {rho:.3f} × {w['vb_m_s']:.3f}²",_fmt(w["q_pa"],2),"Pa"),
            ("Bare bridge load","q Cws d / 1000",f"{w['q_pa']:.3f} × {w['C_ws']:.5f} × {db:.3f} / 1000",_fmt(w["WSsuper_kn_m"],3),"kN/m"),
            ("With train load","q Cws+wl d / 1000",f"{w['q_pa']:.3f} × {w['C_ws_wl']:.5f} × {dl:.3f} / 1000",_fmt(w["WSsuper_WL_kn_m"],3),"kN/m")
        ])
        _note(doc,"Existing automatic bridge wind helper; reference "+w["C_source"]+". Verify site, exposure, train condition, coefficient applicability and actual model application. No design acceptance.")
    except (ValueError,TypeError,KeyError,OverflowError):
        _warn(doc,"Automatic wind calculation withheld: unsupported/manual route or invalid inputs.")
    doc.add_heading("1.3.7 Seismic and other actions",3)
    table(doc,["Stored parameter","Value"],[
        ("Seismic location / region",_text(lc.get("seismic_province_th"))+" / "+_text(lc.get("seismic_district_th"))+" / "+_text(lc.get("seismic_region"))),
        ("Soil class",_text(lc.get("seismic_soil_class"))),
        ("Ss / S1 (g)",_fmt(lc.get("seismic_Ss_g"))+" / "+_fmt(lc.get("seismic_S1_g"))),
        ("Period (s), I, R",_fmt(lc.get("seismic_T_s"))+" / "+_fmt(lc.get("seismic_I"))+" / "+_fmt(lc.get("seismic_R"))),
        ("Application",_text(lc.get("seismic_fea_adoption_mode")))
    ],[2.6,4])
    _note(doc,"Stored seismic inputs only; site spectrum, bridge design applicability, mass, coefficient and CSI case verification remain outstanding. Thermal, settlement and other project-specific actions require actual project records; no historical values are inserted. Prestress and time-dependent estimates are reviewed in Chapter 4.")


def add_criteria(doc,project,table,sheet):
    pr=project.get("project",{});m=project.get("materials",{});lc=project.get("load_components",{})
    c=project.get("criteria",{});cb=project.get("code_basis",{})
    chapter(doc,1)
    doc.add_paragraph("DRAFT — incomplete design. The following is a saved-input register and reproducible app calculation review, not a verified model assignment or final calculation certificate.")
    if project.get("meta",{}).get("source_review_candidate"):
        _warn(doc,"This file is a source-review candidate. Retained baseline settings may differ from the actual project; confirm materials, load assumptions and support/model settings before use.")
    _note(doc,"Calculation sheets show formulas, substitutions and rounded results separately; calculations retain engine precision. Stored values may come from defaults or migration; an imported force table does not certify them.")
    doc.add_heading("1.1 Design criteria",2)
    table(doc,["Item","Stored value"],[
        ("Project design basis",_text(pr.get("design_code"))),
        ("Concrete standard / section",_text(cb.get("concrete_design_standard"))+" / "+_text(cb.get("concrete_design_section"))),
        ("Tendon system",_text(pr.get("tendon_system"))),
        ("Units",_text(pr.get("units")))
    ],[2.1,4.5])
    standards=[(_text(x.get("Code / Standard")),_text(x.get("Description"))) for x in c.get("standards",[]) if isinstance(x,dict)]
    if standards:table(doc,["Standard / reference","Recorded purpose"],standards,[2.7,3.9])
    doc.add_heading("1.2 Material properties",2)
    _props(table,doc,m,[
        ("Concrete cylinder strength f′c","fc_mpa","MPa",2),
        ("Concrete strength at stressing f′ci","fci_mpa","MPa",2),
        ("Concrete modulus Ec","Ec_mpa","MPa",1),
        ("Modulus of rupture fr","fr_mpa","MPa",2),
        ("Concrete unit weight","gamma_c_kn_m3","kN/m³",2),
        ("Rebar fy / primary grade","fy_mpa","MPa",1),
        ("Rebar fy / SD50","fy_sd50_mpa","MPa",1),
        ("Prestressing modulus Ep","Ep_mpa","MPa",1),
        ("Prestressing tensile strength fpu","fpu_mpa","MPa",1),
        ("Prestressing yield strength fpy","fpy_mpa","MPa",1),
        ("Stored nominal strand diameter","strand_diameter_mm","mm",2),
        ("Stored nominal strand area","strand_area_mm2","mm²",2),
        ("Relaxation at 70% fpu (1000 h input)","relaxation_70_pct","%",2),
        ("Relaxation at 80% fpu (1000 h input)","relaxation_80_pct","%",2)
    ])
    _note(doc,"Material inputs only. Nominal strand area is not used to override the imported tendon source area; confirmed actual sizes and applied jack order are reported in 2.4 if available.")
    try:
        from core.concrete_properties import reference_values, mode, reference_discrepancies
        ref=reference_values(m)
        _note(doc,f"Concrete property basis: {mode(project)}. AASHTO 2020 normal-weight reference: Ec={ref['Ec_mpa']:,.1f} MPa (5.4.2.4-1), fr={ref['fr_mpa']:.3f} MPa (5.4.2.6, λ=1), β1={ref['beta1']:.5f} (5.6.2.2).")
        if ref["nominal_density"]:
            _warn(doc,"Reference Ec uses nominal 0.145 kcf (K1=1) because stored DL unit weight is outside the equation range; no change to the stored DL unit weight.")
        if reference_discrepancies(m,ref):
            _note(doc,"Stored project values differ from the code reference; confirm the intended adopted material basis. Section 4 uses its separate stressing-age Eci.")
    except (ValueError,KeyError,TypeError,ArithmeticError):
        _warn(doc,"Concrete code-estimate reference unavailable; review the material basis.")

    try:
        fc,fci=_number(m["fc_mpa"],positive=True),_number(m["fci_mpa"],positive=True)
        if fci>fc:_warn(doc,"Stored stressing strength exceeds stored 28-day strength; verify material basis.")
    except (KeyError,ValueError,TypeError):_warn(doc,"Material strength input missing or invalid.")
    doc.add_heading("1.3 Design loads",2)
    doc.add_heading("1.3.1 Dead load (DL)",3)
    units=[(_text(x.get("Material")),_fmt(x.get("Unit Weight (kN/m³)"),2),_text(x.get("Source"))) for x in lc.get("dead_load_unit_weights",[]) if isinstance(x,dict)]
    if units:table(doc,["Material","Unit weight (kN/m³)","Recorded source"],units,[2.0,1.35,3.25])
    _note(doc,"Recorded unit-weight schedule; CSI model self-weight generation and factors must be separately verified. No assumed self-weight is added to force results.")
    _sdl(doc,lc,project.get("bridge_model",{}),table,sheet)
    _rail_actions(doc,lc,project.get("rail_loads",{}),pr,table,sheet)
    _wind_and_eq(doc,lc,pr,table,sheet)
    doc.add_heading("1.4 Load combinations",2)
    doc.add_paragraph("Recorded combination basis: "+_text(c.get("combination_basis")))
    doc.add_paragraph("The list shows output case names and response types from current source-integrity-checked Bridge Object Forces only; it does not verify code compliance.")
    ready=_ready_stages(project)
    rows=[]
    for stage,label in STAGE_LABELS.items():
        src=ready.get(stage)
        if not src:
            rows.append((label,"Not available","Source missing / not current"));continue
        by_state={}
        for case in sorted({str(x["OutputCase"]) for x in src["records"]}):
            state={str(x.get("StepType") or "") for x in src["records"] if str(x["OutputCase"])==case}
            typ="Min / Max response" if state=={"Min","Max"} else "Single response" if state=={""} else "Mixed — review"
            by_state.setdefault(typ,[]).append(case)
        # Compact multi-case register retains every exact ID and response type.
        # Chunk long lists so one unsplittable row cannot fill a page.
        for typ,cases in by_state.items():
            for i in range(0,len(cases),8):
                rows.append((label,", ".join(cases[i:i+8]),typ))
    _warn(doc,"Actual combination definitions, factors, signs and prestress accounting require confirmation against CSI tables.")
    table(doc,["Stage","Imported output cases","Response export"],rows,[1.3,3.2,2.1])


def _tendon_profile_data(project):
    """Return only current adopted source rows. No inferred layout/fabricated
    interpolation, no consumption of working model mismatches.
    """
    tl=project.get("tendon_layout",{});model=tl.get("adopted_model") or {}
    basis=adopted_tendon_area_basis(project)
    status=tendon_model_status(tl.get("model"),tl)
    if not basis.get("ready") or status.get("status")!="LOCKED":
        raise ValueError("Current tendon source not locked / reconciled; import or re-adopt.")
    if not tl.get("adopted_model_fingerprint") or tl["adopted_model_fingerprint"]!=tendon_model_fingerprint(model):
        raise ValueError("Adopted model fingerprint missing or mismatched.")
    length=_number(model.get("span_m"),positive=True)
    names=set(); output=[]
    for t in model.get("tendons",[]):
        nm=str(t.get("tendon") or "").strip()
        if not nm or nm in names:raise ValueError("Missing or duplicate tendon ID.")
        names.add(nm)
        item=dict(name=nm,family=str(t.get("family") or nm),side=str(t.get("side") or ""),
                  area=_number(t["area_mm2"],positive=True),force=t.get("force_imported_kN"),
                  material=t.get("material"),jack=t.get("jack_from"))
        for key,value in (("vertical_profile","dp_top_m"),("horizontal_profile","horiz_off_m")):
            rows=t.get(key,[])
            x=[_number(v["x_m"]) for v in rows];y=[_number(v[value]) for v in rows]
            if len(x)<2 or any(v<=u for u,v in zip(x,x[1:])) or abs(x[0])>1e-5 or abs(x[-1]-length)>1e-5:
                raise ValueError(f"{nm}: incomplete or nonmonotonic {key}.")
            # A line is drawn only where all source segments are explicitly
            # linear; otherwise show imported points, not inferred curves.
            linear=all(str(v.get("seg_type","")).strip().lower() in ("linear","linear to end of tendon") for v in rows[1:])
            item[key]=(x,y,linear)
        output.append(item)
    if len(output)!=basis["count"]:raise ValueError("Tendon count mismatch.")
    return model,basis,length,output


def _tendon_figure(rows,length):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib import colormaps
    fig=Figure(figsize=(7.0,3.65),layout="constrained",dpi=200);FigureCanvasAgg(fig)
    ax1,ax2=fig.subplots(2,1,sharex=True)
    families=list(dict.fromkeys(t["family"] for t in rows))
    cmap=colormaps["tab10"] if len(families)<=10 else colormaps["tab20"]
    colors={f:cmap(i%int(cmap.N)) for i,f in enumerate(families)}
    for ax,key,label in ((ax1,"vertical_profile","dp from top (m)"),(ax2,"horizontal_profile","Source offset (m)")):
        seen=set()
        for item in rows:
            x,y,linear=item[key];f=item["family"]
            ax.plot(x,y,marker="o",markersize=2.4,linewidth=.85,color=colors[f],
                    linestyle=(":" if item["side"].upper()=="R" else "-") if linear else "None",
                    label=f if f not in seen else "_nolegend_")
            seen.add(f)
        response_axes(ax,label);ax.set_xlim(0,length)
    ax1.set_title("Side elevation",fontsize=10)
    ax1.invert_yaxis()
    ax2.set_title("Plan view (source horizontal offset sign)",fontsize=10)
    ax2.axhline(0,color="#525252",ls="--",lw=.65)
    if len(families)<=16:
        ax1.legend(loc="best",ncol=min(len(families),8),fontsize=7,frameon=True,facecolor="white",framealpha=.95)
    out=BytesIO();fig.savefig(out,format="png",dpi=200);out.seek(0);fig.clear();return out


def add_model(doc,project,table,sheet):
    pr=project.get("project",{});bridge=project.get("bridge_model",{})
    chapter(doc,2)
    doc.add_heading("2.1 Bridge description",2)
    table(doc,["Parameter","Stored value"],[
        ("Project",_text(pr.get("name"))),
        ("Description",_text(pr.get("description"))),
        ("Active bridge object",_text(pr.get("bridge_object"))),
        ("Structure type",_text(bridge.get("bridge_type"))),
        ("Nominal span (m)",_fmt(pr.get("span_m"))),
        ("Track basis",_text(bridge.get("number_of_tracks"))),
        ("Nominal width / depth (m)",_fmt(pr.get("width_m"))+" / "+_fmt(pr.get("depth_m"))),
        ("PT system",_text(pr.get("tendon_system")))
    ],[2.25,4.35])
    ready=_ready_stages(project)
    if ready:
        table(doc,["Imported stage","Section-cut origin (m)","Section-cut end (m)"],[
            (STAGE_LABELS[k],_fmt(v["summary"]["distance_min_m"],4),_fmt(v["summary"]["distance_max_m"],4)) for k,v in ready.items()
        ],[2.6,2,2])
    _note(doc,"Nominal span and imported section-cut extent are distinct references; neither establishes actual bearing-center stations.")
    doc.add_heading("2.2 Analysis model (FEA program)",2)
    table(doc,["Model field","Stored description"],[(label,_text(bridge.get(key))) for label,key in (
        ("FEA software","analysis_program"),("Model type","model_type"),("Superstructure elements","superstructure_element"),
        ("Tendon representation","tendon_element"),("Substructure elements","substructure_element"),("Foundation model","foundation_model")
    )],[2.5,4.1])
    if "external" in str(pr.get("tendon_system","")).lower() and "internal" in str(bridge.get("tendon_element","")).lower():
        _warn(doc,"Stored internal-tendon representation conflicts with external PT designation. Confirm the actual CSI model and tendon modeling option; do not infer bonding from this register.")
    _note(doc,"Stored model descriptions only. No confirmed model image attached to this report; no synthetic finite-element mesh is presented as an actual CSI model.")
    doc.add_heading("2.3 Support conditions",2)
    supports=[r for r in bridge.get("support_conditions",[]) if isinstance(r,dict)]
    if supports:
        table(doc,["Stored support label","DZ","DX","DY","Rotation"],[
            tuple(_text(r.get(k)) for k in ("Support","Vertical (DZ)","Longitudinal (DX)","Transverse (DY)","Rotation")) for r in supports
        ],[1.7,1.1,1.5,1.2,1.1])
        # Detect legacy station labels without reinterpreting them as bearings.
        try:
            nominal=_number(pr.get("span_m"),positive=True)
            label_stations=[float(match.group(1)) for row in supports
                for match in re.finditer(r"\bx\s*=\s*(-?\d+(?:\.\d+)?)\s*m\b",str(row.get("Support","")),flags=re.I)]
            if len(label_stations)>=2 and not isclose(max(label_stations)-min(label_stations),nominal,rel_tol=0,abs_tol=.001):
                _warn(doc,f"Stored support-label extent {max(label_stations)-min(label_stations):.3f} m differs from nominal span {nominal:.3f} m. Verify actual bearing positions; no automatic correction.")
        except (ValueError,TypeError):pass
    else:_warn(doc,"Support schedule not available.")
    _note(doc,"This schedule does not establish actual constraint assignment, bearing offsets or station mapping. Deflection criteria require separately reviewed actual bearing stations.")
    doc.add_heading("2.4 Tendon layout",2)
    try:
        model,basis,L,rows=_tendon_profile_data(project)
    except (ValueError,TypeError,KeyError,OverflowError,AttributeError) as err:
        _warn(doc,"No current adopted profile reproduced: "+str(err));return
    _,errs=source_span(project,model)
    for err in errs:_warn(doc,err)
    _note(doc,f"Locked tendon source; fingerprint {tendon_model_fingerprint(model)}. Imported profile span {L:.4f} m. {basis['count']} tendons, total imported Aps {_fmt(basis['total_area_mm2'],1)} mm². Actual sizes and stressing schedule separately confirmed below.")
    _picture(doc,_tendon_figure(rows,L),"Figure 2.1. Adopted tendon elevation and plan based on imported coordinates; positive horizontal offset convention stored as "+_text(project.get("tendon_layout",{}).get("positive_horiz_offset_direction"))+". Linear segments joined; other segments plotted as points. Right-side traces dotted where side metadata exists. Not an actual FEA model image.")
    table(doc,["Tendon","Imported Aps (mm²)","Imported force (kN)","Jack from"],[
        (item["name"],_fmt(item["area"],1),_fmt(item["force"],2),_text(item["jack"])) for item in rows
    ],[1.5,1.8,1.8,1.5])
    # Only report count/diameter/order where validated, never use inferred count.
    try:
        schedule=project.get("tendon_layout",{}).get("actual_strand_schedule") or {}
        sj,errors=validate_schedule(model,schedule,project)
    except (ValueError,TypeError,KeyError,OverflowError,AttributeError):
        sj=[];errors=["Source schedule not readable."]
    if not errors and sj:
        table(doc,["Tendon","Strands","Diameter (mm)","Area/strand (mm²)","Jack stage"],
            [(r["Tendon"],r["Count"],_fmt(r["Diameter (mm)"],2),_fmt(r["Strand area (mm²)"],2),r["Sequence"]) for r in sj],[1.4,.8,1.35,1.65,1.4])
        _note(doc,"Equal jack-stage numbers represent simultaneously stressed tendons per confirmed schedule.")
    else:
        _warn(doc,"Actual strand sizes and jack sequence are not confirmed/reconciled. Source area and imported force are shown; no assumed strand count or stressing order.")
    trace=project.get("tendon_layout",{}).get("adopted_source_trace",[])
    if trace:
        table(doc,["Source table","Workbook / sheet","SHA prefix"],[
            (_text(r.get("Source table")),_text(r.get("Filename"))+" / "+_text(r.get("Worksheet")),_text(r.get("File SHA-256 (12)"))) for r in trace if isinstance(r,dict)
        ],[1.15,4.15,1.3])
        _note(doc,"Saved source metadata; original workbook availability and external file provenance are not independently certified by the report.")


def _section_figure(geom,poly):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.patches import Polygon
    fig=Figure(figsize=(7,2.75),layout="constrained",dpi=220);FigureCanvasAgg(fig)
    ax=fig.subplots()
    for loop in poly["outer"]:
        ax.add_patch(Polygon([(x/1000,y/1000) for x,y in loop],closed=True,facecolor="#dce5ec",edgecolor="#19496e",lw=1.1))
    for loop in poly["hole"]:
        ax.add_patch(Polygon([(x/1000,y/1000) for x,y in loop],closed=True,facecolor="white",edgecolor="#19496e",lw=1.0))
    cx,cy=geom["cx_mm"]/1000,geom["cy_mm"]/1000
    ax.axvline(cx,color="#9e6263",lw=.8,ls="--")
    ax.axhline(cy,color="#9e6263",lw=.8,ls="--")
    ax.plot([cx],[cy],marker="+",color="#a72536",markersize=9,mew=1.4)
    ax.annotate(f"CG ({cx:.3f}, {cy:.3f}) m",(cx,cy),xytext=(7,7),textcoords="offset points",fontsize=8,color="#a72536")
    ax.autoscale_view();ax.margins(.05,.15);ax.set_aspect("equal")
    ax.set_xlabel("Source transverse coordinate (m)",fontsize=8);ax.set_ylabel("Source elevation (m)",fontsize=8)
    ax.tick_params(labelsize=8,length=3);ax.grid(color="#dce0e4",lw=.5)
    out=BytesIO();fig.savefig(out,format="png",dpi=220);out.seek(0);fig.clear();return out


def add_section(doc,project,table,sheet):
    sec=project.get("section",{});pr=project.get("project",{})
    chapter(doc,3)
    doc.add_heading("3.1 Box-girder cross-section",2)
    _props(table,doc,sec,[("Overall width B","B_m","m",3),("Overall depth D","D_m","m",3),
        ("Top slab thickness (stored)","t_top_m","m",3),("Bottom slab thickness (stored)","t_bot_m","m",3),
        ("Web thickness (stored)","t_web_m","m",3),("Web inclination (stored)","web_inclination_deg","deg",2)])
    _note(doc,"Width/depth are reconciled below where polygon data exist. Slab/web thickness and inclination are separate stored inputs; no automatic net effective web or local capacity is established.")
    for label,stored,nominal in (("Width","B_m","width_m"),("Depth","D_m","depth_m")):
        try:
            if not isclose(_number(sec[stored]),_number(pr[nominal]),rel_tol=0,abs_tol=.001):
                _warn(doc,label+" differs between project summary and section input; verify actual geometry.")
        except (ValueError,TypeError,KeyError):pass
    doc.add_heading("3.2 Section properties",2)
    try:
        # Use the same current geometry reconciliation required by stress
        # review; old cached computed properties are not used.
        section_basis(project)
        coords=normalize_coordinate_rows(sec.get("coordinate_rows",[]),coordinate_unit="mm")
        g=calculate_section_properties(coords)
        poly=section_loop_polygons(coords)
    except (ValueError,TypeError,KeyError,OverflowError,AttributeError) as err:
        _warn(doc,"No reconciled section diagram or derivation: "+str(err))
        return
    _note(doc,"Saved coordinate source: "+_text(sec.get("coordinate_source"))+". Current polygon re-evaluation reconciles adopted gross area, inertia, centroid, section moduli and overall dimensions. This is a numeric reconciliation, not verification of as-built fabrication or longitudinal applicability.")
    _picture(doc,_section_figure(g,poly),"Figure 3.1. Current concrete outline, void(s) and centroid from saved coordinates; true section aspect ratio. No reinforcement or tendons presumed.")
    loops=g["loops"]
    table(doc,["Polygon","Points","Area (m²)","cx (m)","cy (m)"],[
        (p.name,p.n_points,_fmt((1 if p.loop_type=="outer" else -1)*p.area_mm2/1e6,5),_fmt(p.cx_mm/1000,4),_fmt(p.cy_mm/1000,4)) for p in loops
    ],[2.6,.65,1.15,1.1,1.1])
    # Display the same signed loop calculation, in SI. Origin moments are
    # computed by the original polygon engine and converted to m^4.
    weights=[(1 if p.loop_type=="outer" else -1)*p.area_mm2/1e6 for p in loops]
    A=g["A_m2"];cx,cy=g["cx_mm"]/1000,g["cy_mm"]/1000
    Qx=sum(a*p.cx_mm/1000 for a,p in zip(weights,loops))
    Qy=sum(a*p.cy_mm/1000 for a,p in zip(weights,loops))
    Ixo=sum((1 if p.loop_type=="outer" else -1)*p.ixx_o_mm4/1e12 for p in loops)
    Iyo=sum((1 if p.loop_type=="outer" else -1)*p.iyy_o_mm4/1e12 for p in loops)
    Ixyo=sum((1 if p.loop_type=="outer" else -1)*p.ixy_o_mm4/1e12 for p in loops)
    terms=" + ".join(f"({v:.6f})" for v in weights) if len(weights)<=6 else "Sum of signed polygon areas above"
    sheet(doc,[
        ("Net concrete area","Σ signed Ai",terms,_fmt(A,5),"m²"),
        ("Centroid x","Σ Ai xi / A",f"{Qx:.6f} / {A:.6f}",_fmt(cx,4),"m"),
        ("Centroid y","Σ Ai yi / A",f"{Qy:.6f} / {A:.6f}",_fmt(cy,4),"m"),
        ("Horizontal I33","Ixx,origin − A cy²",f"{Ixo:.6f} − {A:.6f} × {cy:.6f}²",_fmt(g["I33_m4"],5),"m⁴"),
        ("Vertical I22","Iyy,origin − A cx²",f"{Iyo:.6f} − {A:.6f} × {cx:.6f}²",_fmt(g["I22_m4"],5),"m⁴"),
        ("Product Ixy","Ixy,origin − A cx cy",f"{Ixyo:.6f} − {A:.6f} × {cx:.6f} × {cy:.6f}",_fmt(g["Ixy_m4"],5),"m⁴"),
        ("Top modulus","I33 / yt",f"{g['I33_m4']:.6f} / {g['yt_from_top_m']:.6f}",_fmt(g["S_top_m3"],5),"m³"),
        ("Bottom modulus","I33 / yb",f"{g['I33_m4']:.6f} / {g['ycg_from_bottom_m']:.6f}",_fmt(g["S_bottom_m3"],5),"m³")
    ])
    _note(doc,"Signed loop integrals refer to the saved coordinate origin; centroidal section moduli follow the existing polygon property calculation.")
    for w in g.get("warnings",[]):_note(doc,"Coordinate QA: "+str(w))
    table(doc,["Separately stored property","Value","Basis"],[
        ("Torsion constant J (m⁴)",_fmt(sec.get("J_m4"),5),_text(sec.get("J_method"))),
        ("Shear area AS2 (m²)",_fmt(sec.get("AS2_m2"),5),"Stored value only")
    ],[2.6,1.5,2.5])
    _note(doc,"J, AS2 and effective shear-flow dimensions are not established by the gross polygon integral. Confirm the adopted torsion and shear properties before design.")
