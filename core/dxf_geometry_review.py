"""DXF geometry review only: named drawing views, candidate recognition and provenance.
No reinforcing steel or joint capacity is inferred from graphical symbols.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json, math, re

VERSION = 1
MAX_BYTES = 25_000_000
MAX_ENTITIES = 100_000
KINDS = ("A","B","C","D")

def _hash(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def read_dxf(data):
    import ezdxf
    if not data or len(data)>MAX_BYTES:
        raise ValueError("DXF must be non-empty and no larger than 25 MB.")
    with TemporaryDirectory() as td:
        p=Path(td)/"source.dxf";p.write_bytes(data)
        try: doc=ezdxf.readfile(p)
        except Exception as exc: raise ValueError("DXF could not be decoded. Export a model-space DXF from CAD.") from exc
    if len(doc.modelspace())>MAX_ENTITIES:
        raise ValueError("Too many model-space entities for the review adapter.")
    return doc

def _meta(doc,data,name,scale):
    return {"filename":Path(name).name,"sha256":sha256(data).hexdigest(),
            "insunits":int(doc.header.get("$INSUNITS",0)),"mm_per_unit":scale,
            "unit_conflict":int(doc.header.get("$INSUNITS",0)) in (4,5,6) and {4:1,5:10,6:1000}[int(doc.header.get("$INSUNITS",0))]!=scale}

def _scale(scale):
    if scale not in (1,10,1000):raise ValueError("Select mm, cm or m drawing coordinates explicitly.")
    return scale

def _titles(doc):
    rows=[]
    for e in doc.modelspace().query("INSERT"):
        for a in e.attribs:
            if a.dxf.tag.upper()=="DRAWING_TITLE":
                rows.append((a.dxf.text.strip().upper(),float(e.dxf.insert.x),float(e.dxf.insert.y),e.dxf.handle))
    return rows

def _one_title(doc,pattern):
    rows=[r for r in _titles(doc) if re.fullmatch(pattern,r[0])]
    if len(rows)!=1:raise ValueError(f"Expected one named view matching {pattern}; found {len(rows)}. Export an isolated, titled view.")
    return rows[0]

def _outline(doc,title,scale):
    from ezdxf import bbox,path
    _,tx,ty,_=title
    out=[]
    for e in doc.modelspace().query("LWPOLYLINE"):
        if e.dxf.layer.lower()!="s-section l4":continue
        b=bbox.extents([e])
        if not b.has_data:continue
        w,h=b.size.x*scale,b.size.y*scale
        if w<3000 or h<500 or b.extmin.y<=ty or not b.extmin.x<tx<b.extmax.x:continue
        gap=(b.extmin.y-ty)*scale
        if gap>3500:continue
        out.append((gap,e,b))
    if not out:raise ValueError("No supported section outline near selected view title (S-Section L4).")
    # nearest base, then largest; same-title unrelated views are rejected upstream.
    _,e,b=min(out,key=lambda r:(r[0],-r[2].size.x))
    x0=b.center.x;y0=b.extmin.y
    bounds=(float(b.extmin.x),float(b.extmin.y),float(b.extmax.x),float(b.extmax.y))
    outline=[]
    for v in path.make_path(e).flattening(2/scale):
        outline.append([(float(v.x)-x0)*scale,(float(v.y)-y0)*scale])
    # locate inner polygon only inside the selected exterior bounding rectangle
    inner=[]
    for p in doc.modelspace().query("LWPOLYLINE"):
        if p is e or p.dxf.layer.lower()!="s-section l4":continue
        bb=bbox.extents([p])
        if bb.has_data and bounds[0]<bb.extmin.x<bb.extmax.x<bounds[2] and bounds[1]<bb.extmin.y<bb.extmax.y<bounds[3] and bb.size.x*scale>500 and bb.size.y*scale>500:
            inner.append((bb.size.x*bb.size.y,p))
    void=[]
    if inner:
        p=max(inner,key=lambda v:v[0])[1]
        void=[[(float(v.x)-x0)*scale,(float(v.y)-y0)*scale] for v in path.make_path(p).flattening(2/scale)]
    return bounds,x0,y0,outline,void,e.dxf.handle

def _contains(b,x,y,t=0):
    return b[0]-t<=x<=b[2]+t and b[1]-t<=y<=b[3]+t

def _rect(e,scale,trace):
    if e.dxftype()!="LWPOLYLINE" or len(e)!=4:return None
    if any(abs(v[4])>1e-10 for v in e.get_points("xyseb")):return None
    p=[(float(v.x),float(v.y)) for v in e.vertices_in_wcs()]
    edges=[((p[(i+1)%4][0]-p[i][0])*scale,(p[(i+1)%4][1]-p[i][1])*scale) for i in range(4)]
    lens=[math.hypot(*v) for v in edges]
    if min(lens)<5 or abs(lens[0]-lens[2])>0.2 or abs(lens[1]-lens[3])>0.2:return None
    if any(abs(sum(a*b for a,b in zip(edges[i],edges[(i+1)%4])))/(lens[i]*lens[(i+1)%4])>0.003 for i in range(4)):return None
    return {"x":sum(v[0] for v in p)/4,"y":sum(v[1] for v in p)/4,"w":max(lens),"h":min(lens),"pts":p,"trace":trace}

def _depth(doc,section_title,all_titles,scale):
    depths=[];_,tx,ty,_=section_title
    for e in doc.modelspace().query("LWPOLYLINE"):
        if e.dxf.layer.upper()!="B_FORM_35":continue
        p=[(float(v.x),float(v.y)) for v in e.vertices_in_wcs()]
        if len(p)<4:continue
        cx=sum(x for x,y in p)/len(p);cy=sum(y for x,y in p)/len(p)
        nearest=_nearest_title(all_titles,cx,cy,scale)
        if nearest!=section_title:continue
        for a,b,c,d in zip(p,p[1:],p[2:],p[3:]):
            dx=(b[0]-a[0])*scale; dy=(b[1]-a[1])*scale
            if 5<abs(dx)<150 and 5<abs(dy)<100 and abs((b[0]-c[0])*scale)<.15 and abs((d[0]-a[0])*scale)<.15 and abs((d[1]-c[1])*scale-dy)<.15:
                depths.append((abs(dx),e.dxf.handle))
    if not depths or max(v[0] for v in depths)-min(v[0] for v in depths)>.2:
        raise ValueError(f"Cannot resolve a consistent key projection from {section_title[0]}.")
    return sum(v[0] for v in depths)/len(depths), sorted(set(v[1] for v in depths))

def _nearest_title(titles,x,y,scale):
    candidates=[r for r in titles if 0<(y-r[2])*scale<1200 and abs(x-r[1])*scale<850]
    return min(candidates,key=lambda r:abs(x-r[1])+abs(y-r[2])*.15) if candidates else None

def detail_templates(doc,scale):
    titles=_titles(doc)
    detail={k:_one_title(doc,rf'DETAIL\s+"?{k}"?') for k in KINDS}
    sections={k:_one_title(doc,rf'SECTION\s+{k}\s*-\s*{k}') for k in KINDS}
    tagged={k:[] for k in KINDS}
    for e in doc.modelspace().query("LWPOLYLINE"):
        if e.dxf.layer.upper() not in ("BOX","B_FORM_35"):continue
        p=_rect(e,scale,e.dxf.handle)
        if p is None or not (30<=p["h"]<=250 and p["w"]>=p["h"]*2):continue
        t=_nearest_title(list(detail.values())+list(sections.values()),p["x"],p["y"],scale)
        for k,v in detail.items():
            if t==v:tagged[k].append(p)
    result={}
    for k,rs in tagged.items():
        pairs=[]
        for a in rs:
            for b in rs:
                if a["w"]>b["w"]+2 and a["h"]>b["h"]+2 and math.hypot(a["x"]-b["x"],a["y"]-b["y"])*scale< min(a["h"],a["w"])/3:
                    pairs.append((a,b))
        if not pairs:raise ValueError(f"Detail {k}: no recognizable outer/inner rectangular pair.")
        dims=[(a["w"],a["h"],b["w"],b["h"]) for a,b in pairs]
        if any(max(abs(a-b) for a,b in zip(v,dims[0]))>.3 for v in dims):
            raise ValueError(f"Detail {k}: inconsistent rectangle sizes; manual detail mapping required.")
        w,h,tw,th=dims[0];dep,trace=_depth(doc,sections[k],list(detail.values())+list(sections.values()),scale)
        result[k]={"base_width_mm":round(w,3),"base_height_mm":round(h,3),"tip_width_mm":round(tw,3),"tip_height_mm":round(th,3),"depth_mm":round(dep,3),"detail_handles":sorted(set(z["trace"] for pair in pairs for z in pair)),"depth_handles":trace}
    return result

def _nested_rectangles(doc,bounds,scale):
    from ezdxf import bbox
    total=0
    def walk(e,trace,level=0):
        nonlocal total
        total+=1
        if total>MAX_ENTITIES or level>10:raise ValueError("Nested DXF entity limit exceeded.")
        if e.dxftype()=="INSERT":
            for i,c in enumerate(e.virtual_entities()):
                yield from walk(c,f"{trace}/{e.dxf.name}[{i}]",level+1)
        elif e.dxf.layer.upper()=="BOX":
            p=_rect(e,scale,trace)
            if p and _contains(bounds,p["x"],p["y"]):yield p
    for e in doc.modelspace():
        if e.dxftype() not in ("LWPOLYLINE","INSERT"):continue
        if e.dxftype()=="INSERT":
            b=bbox.extents([e])
            if not b.has_data or b.extmin.x>bounds[2] or b.extmax.x<bounds[0] or b.extmin.y>bounds[3] or b.extmax.y<bounds[1]:continue
        yield from walk(e,str(e.dxf.handle))

def _drawing_type(doc):
    vals={m.group(1).upper() for e in doc.modelspace().query("TEXT") if (m:=re.fullmatch(r"\s*TYPE\s+(BG[\w.-]+)\s*",e.dxf.text,re.I))}
    return next(iter(vals)) if len(vals)==1 else None

def _fc_note(doc):
    texts=[e.dxf.text for e in doc.modelspace().query("TEXT")]
    texts.extend(e.plain_text() for e in doc.modelspace().query("MTEXT"))
    vals=set(float(v) for t in texts for v in re.findall(r"(?:BOX\s+GIRDER\s*=\s*|(?:f.?c|concrete strength)\s*=\s*)(\d+(?:\.\d+)?)\s*MPa",t,re.I))
    return next(iter(vals)) if len(vals)==1 else None

def shear_key_review(layout_bytes,layout_name,detail_bytes,detail_name,scale):
    scale=_scale(scale);layout=read_dxf(layout_bytes);detail= read_dxf(detail_bytes)
    templates=detail_templates(detail,scale)
    title=_one_title(layout,r"TYPICAL SHEAR KEY LAYOUT")
    b,x0,y0,outer,void,handle=_outline(layout,title,scale)
    height=(b[3]-b[1])*scale
    rects=list(_nested_rectangles(layout,b,scale))
    keys=[];ambiguous=[];seen=set()
    for p in rects:
        candidates=[k for k,v in templates.items() if abs(v["tip_width_mm"]-p["w"])<.4 and abs(v["tip_height_mm"]-p["h"])<.4]
        if not candidates:continue
        x=(p["x"]-x0)*scale;y=(p["y"]-y0)*scale
        if set(candidates)=={"B","D"}:
            candidates=["B" if y>.5*height else "D"]
        if len(candidates)!=1:
            ambiguous.append(p["trace"]);continue
        k=candidates[0]
        pos=(round(x,2),round(y,2))
        if pos in seen:ambiguous.append(p["trace"]);continue
        seen.add(pos)
        v=templates[k]
        matching=[q["trace"] for q in rects if abs(q["w"]-v["base_width_mm"])<.4 and abs(q["h"]-v["base_height_mm"])<.4 and math.hypot(q["x"]-p["x"],q["y"]-p["y"])*scale<v["base_height_mm"]/3]
        keys.append({"type":k,"side":"L" if x<0 else "R","x_mm":round(x,3),"y_mm":round(y,3),"tip_trace":p["trace"],"base_trace":matching,"tip_polygon":[[round((a-x0)*scale,3),round((b-y0)*scale,3)] for a,b in p["pts"]]})
    if not keys:raise ValueError("No matched shear-key tips found in the selected layout.")
    counts=Counter((k["type"],k["side"]) for k in keys)
    summary=[]
    for k,v in templates.items():
        l,r=counts[k,"L"],counts[k,"R"]
        summary.append({"type":k,"left":l,"right":r,"total":l+r,**v,"base_area_mm2":round((l+r)*v["base_width_mm"]*v["base_height_mm"],2)})
    # Check stated web count (if supplied) independently from recognition.
    dim_counts=[]
    for e in layout.modelspace().query("DIMENSION"):
        p=e.dxf.defpoint
        if not _contains(b,p.x,p.y,500/scale):continue
        match=re.search(r"(\d+)\s*NO\.?\s*[xX×]\s*([\d.]+)",e.dxf.text or "")
        if match:dim_counts.append({"side":"L" if p.x<x0 else "R","count":int(match[1]),"pitch_mm":float(match[2])*scale,"handle":e.dxf.handle})
    warnings=[]
    for n in dim_counts:
        if n["count"]!=counts["C",n["side"]]:warnings.append(f"Web {n['side']} count differs from dimension note.")
    if ambiguous:warnings.append("Duplicate or ambiguous candidate rectangles; resolve before confirmation.")
    if any(v["total"]==0 for v in summary):warnings.append("One or more defined key types missing from layout.")
    if any(v["left"]!=v["right"] for v in summary):warnings.append("Asymmetric key totals; this adapter requires explicit manual reconciliation.")
    return {"version":VERSION,"kind":"shear_keys","sources":[_meta(layout,layout_bytes,layout_name,scale),_meta(detail,detail_bytes,detail_name,scale)],"title":title[0],"outline_handle":handle,"outer":outer,"void":void,"width_mm":round((b[2]-b[0])*scale,3),"depth_mm":round(height,3),"drawing_fc_mpa":_fc_note(layout),"drawing_type":_drawing_type(layout),"keys":keys,"summary":summary,"dimension_counts":dim_counts,"warnings":warnings,"ambiguous":ambiguous}

def rebar_review(data,name,scale,symbol="st50"):
    scale=_scale(scale);doc=read_dxf(data)
    title=_one_title(doc,r"TYPICAL CROSS SECTION")
    bounds,x0,y0,outer,void,handle=_outline(doc,title,scale)
    rows={}
    raw=0
    for e in doc.modelspace().query("INSERT"):
        if e.dxf.name.casefold()!=symbol.casefold():continue
        p=e.dxf.insert
        if not _contains(bounds,p.x,p.y,10/scale):continue
        raw+=1
        xy=(round((p.x-x0)*scale,3),round((p.y-y0)*scale,3))
        rows.setdefault(xy,[]).append(e.dxf.handle)
    if not rows:raise ValueError("No selected bar-symbol inserts found inside the typical cross-section bounds.")
    w=(bounds[2]-bounds[0])*scale;h=(bounds[3]-bounds[1])*scale
    points=[]
    for (x,y),handles in sorted(rows.items()):
        zone="Transition / review"
        if void:
            vminx=min(v[0] for v in void);vmaxx=max(v[0] for v in void)
            vminy=min(v[1] for v in void);vmaxy=max(v[1] for v in void)
            if y>=vmaxy and abs(x)>max(abs(vminx),abs(vmaxx)):zone="Cantilever candidate"
            elif y>=vmaxy:zone="Top slab candidate"
            elif y<=vminy:zone="Bottom slab candidate"
            elif vminy+100<y<vmaxy-100:
                cuts=[a[0]+(b[0]-a[0])*(y-a[1])/(b[1]-a[1]) for a,b in zip(void,void[1:]+void[:1]) if (a[1]<=y<b[1] or b[1]<=y<a[1])]
                if len(cuts)>=2 and (x<=min(cuts) or x>=max(cuts)):zone="Web candidate"
        points.append({"x_mm":x,"y_mm":y,"zone":zone,"source_handles":handles,"bar_dia_mm":None})
    callouts=[]
    for e in doc.modelspace().query("TEXT MTEXT"):
        p=e.dxf.insert
        if not _contains(bounds,p.x,p.y,400/scale):continue
        s=e.dxf.text if e.dxftype()=="TEXT" else e.plain_text()
        if re.search(r"\b(?:DB|RB)\s*\d+",s,re.I):callouts.append({"text":s,"handle":e.dxf.handle})
    return {"version":VERSION,"kind":"reinforcement","sources":[_meta(doc,data,name,scale)],"title":title[0],"outline_handle":handle,"outer":outer,"void":void,"width_mm":round(w,3),"depth_mm":round(h,3),"drawing_fc_mpa":_fc_note(doc),"drawing_type":_drawing_type(doc),"symbol":symbol,"raw_symbols":raw,"points":points,"callouts":callouts,"warnings":["Symbol positions and zone suggestions only; bar size, orientation, continuity, stirrup legs and spacing are not adopted."]}

def context(project):
    p=project.get("project",{});s=project.get("section",{});m=project.get("materials",{})
    return {"name":str(p.get("name","")),"bridge_object":str(p.get("bridge_object","")),"fc_mpa":m.get("fc_mpa"),"section_source":_hash({"coordinate_rows":s.get("coordinate_rows"),"A_m2":s.get("A_m2"),"D_m":s.get("D_m")})}

def adoption_blockers(project,review,source_role,confirmed,reference):
    out=[]
    if not confirmed or not str(reference).strip():out.append("Confirm visual comparison, scale and drawing revision/reference.")
    if source_role!="actual":out.append("Reference/sample file is never adopted into the actual project.")
    if review.get("kind")=="reinforcement":
        out.append("Bar schedule and continuity are not verified; no reinforcement adoption in this release.")
    elif review.get("kind")=="shear_keys":
        if review.get("warnings"):out.extend(review["warnings"])
        fc=review.get("drawing_fc_mpa");actual=context(project)["fc_mpa"]
        if fc is None or actual is None or not math.isclose(float(fc),float(actual),abs_tol=.05):out.append(f"Drawing fc ({fc}) and project fc ({actual}) must match. Review 1.2 Materials; no automatic change.")
        if not context(project)["name"] or not context(project)["bridge_object"]:out.append("Project identity missing.")
        dt=review.get("drawing_type")
        if dt and dt.upper()!=context(project)["name"].strip().upper():out.append(f"Drawing type {dt} does not match active project name. Verify project identity; save as reference if not the actual drawing.")
    else:out.append("Unsupported review kind.")
    return out

def save_review(project,review,source_role,confirmed,reference):
    if source_role not in ("reference","actual"):raise ValueError("Select actual or reference source explicitly.")
    if not confirmed or not str(reference).strip():raise ValueError("Confirm the drawing scope, scale and revision/reference before saving.")
    blockers=adoption_blockers(project,review,source_role,confirmed,reference)
    if source_role=="actual" and review["kind"]=="shear_keys" and blockers:raise ValueError(" ".join(blockers))
    record={"review":review,"role":source_role,"reference":str(reference).strip(),"context":context(project),"adopted_geometry":not blockers,"fingerprint":_hash(review)}
    project.setdefault("dxf_geometry_reviews",{})[review["kind"]]=record
    return record

def current_record(project,kind):
    r=project.get("dxf_geometry_reviews",{}).get(kind)
    if not r:return None,"NOT IMPORTED"
    try:
        if r["review"]["version"]!=VERSION or r["fingerprint"]!=_hash(r["review"]):return None,"INVALID SAVED RECORD"
        if r["role"]=="reference":return r,"REFERENCE ONLY"
        if r["context"]!=context(project):return None,"STALE — PROJECT / SECTION / MATERIAL CHANGED"
        if r["adopted_geometry"] and not adoption_blockers(project,r["review"],r["role"],True,r["reference"]):return r,"GEOMETRY REVIEWED — CAPACITY PENDING"
        return r,"ACTUAL DRAWING — UNADOPTED"
    except (KeyError,ValueError,TypeError,OverflowError):return None,"INVALID SAVED RECORD"
