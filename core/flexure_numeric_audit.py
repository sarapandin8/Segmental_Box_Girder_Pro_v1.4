"""Independent geometric/numerical audit of the EXISTING restricted P–M3 model.

Uses horizontal half-plane clipping and shoelace area/first moments, rather
than the production solver's integration of piecewise-linear web widths.
Does not validate the code equation, load combinations, geometry applicability
or any other engineering assumption.
"""
from math import fsum, isfinite, isclose


def _clip(poly, depth):
    """Clip a simple ring in compression-face-relative coordinates, z <= depth.

    For a concave polygon, boundary bridge segments on the cut line cancel
    in the signed shoelace integral. We do not use the clipped path as a
    geometric topology reconstruction.
    """
    out=[]
    for a,b in zip(poly[-1:]+poly[:-1],poly):
        inside_a=a[1]<=depth
        inside_b=b[1]<=depth
        if inside_a!=inside_b:
            t=(depth-a[1])/(b[1]-a[1])
            out.append((a[0]+t*(b[0]-a[0]),depth))
        if inside_b:out.append(b)
    return out


def _area_q(poly):
    if len(poly)<3:return 0.,0.
    edges=list(zip(poly,poly[1:]+poly[:1]))
    xs=[a[0]*b[1]-b[0]*a[1] for a,b in edges]
    area=fsum(xs)/2
    q=fsum((a[1]+b[1])*k for (a,b),k in zip(edges,xs))/6
    return (area,q) if area>=0 else (-area,-q)


class ClippedSection:
    """Independent clipping reference, with coordinates in mm."""
    def __init__(self,outer,holes,top):
        ymin=min(y for x,y in outer);ymax=max(y for x,y in outer)
        x0=(min(x for x,y in outer)+max(x for x,y in outer))/2
        def local(p):return [(x-x0,ymax-y if top else y-ymin) for x,y in p]
        self.rings=[local(p) for p in [outer,*holes]]
        self.depth=ymax-ymin
        self.area,self.centroid=self.integrate(self.depth)
        if self.area<=0:raise ValueError("Audit: nonpositive net section.")

    def integrate(self,a):
        a=min(max(0.,a),self.depth)
        parts=[_area_q(_clip(r,a)) for r in self.rings]
        area=fsum([parts[0][0],*[-p[0] for p in parts[1:]]])
        q=fsum([parts[0][1],*[-p[1] for p in parts[1:]]])
        if area<-1e-6:raise ValueError("Audit: negative net clipped area.")
        if area<=0:return 0.,0.
        return area,q/area

    def state(self,c,*,area,dp,le,fpe,fpy,fc,pu,phi,alpha,beta,k):
        """Evaluate the same assumed model at one given NA; no new code route."""
        a=beta*c;ac,zc=self.integrate(a)
        fps=min(fpy,fpe+k*(dp-c)/le)
        C=alpha*fc*ac/1000;T=area*fps/1000
        return dict(c=c,a=a,Ac=ac,zc=zc,fps=fps,C=C,T=T,
                    residual=C-T-pu/phi,
                    Mr=phi*(T*(dp-self.centroid)+C*(self.centroid-zc))/1000)


def new_summary():
    return {"endpoint_checks":0,"solved_endpoints":0,"unresolved_endpoints":0,
            "bound_checks":0,"max_area_mm2":0.,"max_centroid_mm":0.,
            "max_residual_kn":0.,"max_moment_knm":0.}


def audit_endpoint(ref,sol,summary,**args):
    """Withhold result if clipping-based numbers disagree within tolerances."""
    summary["endpoint_checks"]+=1
    if sol is None:
        summary["unresolved_endpoints"]+=1
        v0=ref.state(0.,**args)["residual"]
        v1=ref.state(args["dp"],**args)["residual"]
        if v0 < -1e-6 and v1 > 1e-6:
            raise ValueError("Flexure numerical audit: primary solver missed a bracketed root.")
        return None
    if not 0<sol["c"]<args["dp"]:raise ValueError("Flexure numerical audit: invalid neutral axis.")
    v=ref.state(sol["c"],**args)
    # Independent signed area, centroid, steel/concrete force, residual and
    # moment verification at the production equilibrium, not a second code model.
    for key,atol in (("a",1e-7),("Ac",.05),("zc",1e-5),("fps",1e-6),("C",1e-5),("T",1e-5),("Mr",1e-5)):
        if not isfinite(sol[key]) or not isclose(v[key],sol[key],rel_tol=1e-8,abs_tol=atol):
            raise ValueError("Flexure numerical audit: independent "+key+" mismatch.")
    if abs(v["residual"])>max(1e-5,1e-8*max(abs(v["C"]),abs(v["T"]),abs(args["pu"]/args["phi"]))):
        raise ValueError("Flexure numerical audit: equilibrium residual exceeds tolerance.")
    summary["solved_endpoints"]+=1
    for key,delta in (("max_area_mm2",abs(v["Ac"]-sol["Ac"])),("max_centroid_mm",abs(v["zc"]-sol["zc"])),
                      ("max_residual_kn",abs(v["residual"])),("max_moment_knm",abs(v["Mr"]-sol["Mr"]))):
        summary[key]=max(summary[key],delta)
    return v


def audit_bound(lo,hi,ref,dp,phi,mr,summary):
    if lo is None or hi is None:
        if mr is not None:raise ValueError("Flexure numerical audit: capacity without both endpoints.")
        return
    # Independent interval product endpoints. The model's C increases,
    # T decreases and concrete centroid increases with c.
    bt=(dp-ref.centroid)* (min(lo["T"],hi["T"]) if dp>=ref.centroid else max(lo["T"],hi["T"]))
    cmin,cmax=sorted((lo["C"],hi["C"]))
    zmin,zmax=sorted((ref.centroid-lo["zc"],ref.centroid-hi["zc"]))
    bc=min(cmin*zmin,cmin*zmax,cmax*zmin,cmax*zmax)
    expected=phi*(bt+bc)/1000
    if mr is None or not isclose(mr,expected,rel_tol=1e-8,abs_tol=1e-5):
        raise ValueError("Flexure numerical audit: independent interval bound mismatch.")
    if mr>min(lo["Mr"],hi["Mr"])+max(1e-5,1e-8*abs(mr)):
        raise ValueError("Flexure numerical audit: bound exceeds an endpoint.")
    summary["bound_checks"]+=1
