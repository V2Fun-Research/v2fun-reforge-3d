"""Static opaque GLB. Sample first hits at art pixel centers, bilinear mip 0 in linear light.

python probe_surface.py ASSET.glb ART.png probes.json --out report.json
Boxes are [left, top, right, bottom), in the coordinates of the supplied artwork.
Compare to a de-lit target chosen by the artist. The lit art values are contextual only.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from audit_surface_uv import read, frame, fetch


def unit(v):
    n = np.linalg.norm(v)
    if not np.isfinite(n) or n < 1e-10:
        raise ValueError("Invalid camera axes")
    return v/n


def geometry(g, acc, camera):
    if g.get("animations") or g.get("skins") or g.get("extensionsRequired"):
        raise ValueError("Requires unanimated, unskinned core glTF")
    eye = np.array(camera["eye_m"], float)
    ahead = unit(camera["target_m"] - eye)
    right = unit(np.cross(ahead, camera["up"]))
    basis = np.array([right, np.cross(ahead, right), ahead]).T
    focal = camera["focal_px"]
    if not np.isfinite(focal) or focal <= 0:
        raise ValueError("Invalid focal length")
    queue = [(i, np.eye(4)) for i in g["scenes"][g.get("scene", 0)]["nodes"]]
    visited = set()
    while queue:
        i, parent = queue.pop()
        if i in visited:
            raise ValueError("Repeated node or cycle")
        visited.add(i)
        node = g["nodes"][i]
        matrix = parent @ frame(node)
        queue.extend((j, matrix) for j in node.get("children", []))
        if "mesh" not in node:
            continue
        if node.get("extensions") or "skin" in node:
            raise ValueError("Unsupported node extensions or skin")
        for prim in g["meshes"][node["mesh"]]["primitives"]:
            mat = g["materials"][prim["material"]] if "material" in prim else {}
            if prim.get("extensions") or prim.get("targets") or prim.get("mode", 4) != 4:
                raise ValueError("Requires static triangle primitives")
            if mat.get("alphaMode", "OPAQUE") != "OPAQUE" or mat.get("extensions"):
                raise ValueError("Requires core opaque metallic/roughness materials")
            attributes = prim["attributes"]
            xyz = acc(attributes["POSITION"]) @ matrix[:3, :3].T + matrix[:3, 3]
            xyz = xyz[:, [0, 2, 1]] * [1, -1, 1]
            cam = (xyz-eye) @ basis
            if not np.isfinite(cam).all() or np.any(cam[:, 2] <= 1e-7):
                raise ValueError("Unsupported camera-plane clipping, reframe asset")
            cam[:, :2] = cam[:, :2] * focal/cam[:, 2:] + np.asarray(camera["size"])/2
            idx = acc(prim["indices"]) if "indices" in prim else np.arange(len(cam))
            ids = idx.reshape(-1, 3)
            yield node.get("name", ""), i, mat, attributes, ids, cam[ids], np.sign(np.linalg.det(matrix[:3,:3]))


def first_hits(scene, box):
    left, top, right, bottom = box
    y, x = np.mgrid[top:bottom, left:right] + .5
    depth = np.full(x.shape, np.inf)
    owner = np.full(x.shape, -1)
    triangle = owner.copy()
    bary = np.zeros((*x.shape, 3))
    for k, (_, _, mat, _, _, xyz, parity) in enumerate(scene):
        lo, hi = xyz.min(axis=1), xyz.max(axis=1)
        candidates = np.flatnonzero((lo[:,0] < right) & (hi[:,0] > left) &
                                    (lo[:,1] < bottom) & (hi[:,1] > top))
        for j in candidates:
            a,b,c = xyz[j]
            u,v = b-a,c-a
            det = u[0]*v[1]-u[1]*v[0]
            if abs(det)<1e-10 or (not mat.get("doubleSided") and det*parity > 0):
                continue
            s = np.s_[max(0, int(lo[j,1])-top):int(hi[j,1])+1-top,
                      max(0, int(lo[j,0])-left):int(hi[j,0])+1-left]
            dx,dy = x[s]-a[0],y[s]-a[1]
            p = (dx*v[1]-dy*v[0])/det
            q = (dy*u[0]-dx*u[1])/det
            weights = np.stack([1-p-q,p,q], axis=-1)/xyz[j,:,2]
            inv = weights.sum(axis=2)
            good = (weights.min(axis=2) >= -1e-10) & (inv > 1/depth[s])
            if good.any():
                depth[s][good] = 1/inv[good]
                bary[s][good] = weights[good]/inv[good,None]
                owner[s][good] = k
                triangle[s][good] = j
    return owner, triangle, bary


def color(g, acc, picture, mat, attrs, ids, weights):
    pbr = mat.get("pbrMetallicRoughness", {})
    rgb = np.ones(weights.shape)*pbr.get("baseColorFactor", [1]*4)[:3]
    def interp(attr):
        if attr not in attrs:
            raise ValueError("Missing attribute "+attr)
        return (acc(attrs[attr])[ids]*weights[:,:,None]).sum(axis=1)
    if "COLOR_0" in attrs:
        rgb *= interp("COLOR_0")[:,:3]
    info = pbr.get("baseColorTexture")
    if info is not None:
        tex = g["textures"][info["index"]]
        sampler = g["samplers"][tex["sampler"]] if "sampler" in tex else {}
        if info.get("extensions") or tex.get("extensions") or sampler.get("magFilter",9729)!=9729:
            raise ValueError("Requires core bilinear texture without transforms")
        uv = interp("TEXCOORD_"+str(info.get("texCoord",0)))
        rgb *= fetch(picture(tex["source"]), uv, [sampler.get(k,10497) for k in ("wrapS","wrapT")], True)
    if not np.isfinite(rgb).all() or rgb.min() < 0 or rgb.max()>1.00001:
        raise ValueError("Invalid linear base color")
    return 255*np.where(rgb <= .0031308, 12.92*rgb, 1.055*rgb**(1/2.4)-.055)


def response(g, acc, picture, mat, attrs, ids, weights):
    def sample(info,fallback):
        if not info:return np.tile(np.asarray(fallback,float),(len(weights),1))
        tex=g["textures"][info["index"]]
        wrap=g["samplers"][tex["sampler"]] if "sampler" in tex else {}
        if info.get("extensions") or tex.get("extensions") or wrap.get("magFilter",9729)!=9729:
            raise ValueError("Unsupported non-bilinear or transformed response")
        source=attrs["TEXCOORD_"+str(info.get("texCoord",0))]
        uv=(acc(source)[ids]*weights[:,:,None]).sum(axis=1)
        return fetch(picture(tex["source"]),uv,[wrap.get(k,10497) for k in ("wrapS","wrapT")],False)
    nt=mat.get("normalTexture",{})
    n=sample(nt,[.5,.5,1.])*2.-1.
    # Angular perturbation relative to the geometric tangent normal, independent of UV orientation.
    theta=np.degrees(np.arctan2(np.linalg.norm(n[:,:2]*nt.get("scale",1),axis=1),n[:,2]))
    pr=mat.get("pbrMetallicRoughness",{})
    orm=sample(pr.get("metallicRoughnessTexture"),[1,1,1])
    return np.stack((theta,orm[:,1]*pr.get("roughnessFactor",1),orm[:,2]*pr.get("metallicFactor",1)),1)


def stats(pixels):
    if len(pixels)==0:
        return None, None
    y = pixels @ [.2126,.7152,.0722]
    return np.median(pixels,axis=0).round(3).tolist(),round(float(np.diff(np.percentile(y,[10,90]))[0]),3)


def run(asset, art, plan):
    cfg = json.loads(Path(plan).read_text(encoding="utf-8-sig"))
    camera = cfg["camera"]
    if cfg.get("frame")!="blender_z_up" or not cfg["probes"]:
        raise ValueError("Need a Blender Z-up camera and at least one probe")
    with Image.open(art) as image:
        if list(image.size)!=camera["size"]:
            raise ValueError("Art dimensions differ from camera")
        art_rgb = np.asarray(image.convert("RGB"))
    g,acc,picture,sha = read(Path(asset))
    scene = list(geometry(g,acc,camera))
    results=[]
    for p in cfg["probes"]:
        name=p["node"]
        left,top,right,bottom=p["box"]
        if (not name or not p["region"] or not all(type(n) is int for n in p["box"]) or
            not (0<=left<right<=camera["size"][0] and 0<=top<bottom<=camera["size"][1])):
            raise ValueError("Invalid probe region, object or pixel box")
        if len({i for node,i,*_ in scene if node==name})>1:
            raise ValueError("Ambiguous node name "+name)
        owner,tri,weights = first_hits(scene,p["box"])
        mask=np.zeros(owner.shape,bool)
        colors=np.zeros(weights.shape)
        surface=np.zeros(weights.shape)
        hits={}
        for k in np.unique(owner):
            sel=owner==k
            node=scene[k][0] if k>=0 else "<background>"
            hits[node]=hits.get(node,0)+int(sel.sum())
            if k>=0 and node==name:
                _,_,mat,attrs,idx,*_=scene[k]
                colors[sel]=color(g,acc,picture,mat,attrs,idx[tri[sel]],weights[sel])
                surface[sel]=response(g,acc,picture,mat,attrs,idx[tri[sel]],weights[sel])
                mask |= sel
        coverage=float(mask.mean())
        median,span=stats(colors[mask])
        art_median,art_span=stats(art_rgb[top:bottom,left:right][mask])
        minimum=p.get("min_coverage",.8)
        if not 0<minimum<=1:
            raise ValueError("min_coverage must be in (0,1]")
        failures=[] if coverage>=minimum else ["coverage"]
        error=None
        if "target_rgb" in p:
            target=np.array(p["target_rgb"],float)
            limit=p.get("max_error",12)
            if target.shape!=(3,) or not np.all((target>=0)&(target<=255)) or not 0<=limit<=255:
                raise ValueError("Invalid RGB target or tolerance")
            if median is not None:
                error=float(np.max(abs(target-median)))
                if error>limit:
                    failures.append("color")
        if "span_range" in p:
            low,high=p["span_range"]
            if not 0<=low<=high<=255:
                raise ValueError("Invalid span limits")
            if span is not None and not low<=span<=high:
                failures.append("span")
        bands={}
        if mask.any():
            for k,label in enumerate(["normal_angle_deg","roughness","metallic"]):
                bands[label]=np.round(np.percentile(surface[mask][:,k],[10,50,90]),5).tolist()
            if "normal_spread_min_deg" in p:
                v=p["normal_spread_min_deg"]
                if not 0<v<180:raise ValueError("Expected a positive angular spread threshold")
                t=bands["normal_angle_deg"]
                if t[2]-t[0]<v:failures.append("flat normal")
        results.append(dict(p, response_p10_p50_p90=bands, passed=not failures,failures=failures,hits=hits,
                       coverage=coverage,median_rgb=median,span=span,art_median_rgb=art_median,
                       art_span=art_span,error=error))
    return dict(passed=all(r["passed"] for r in results),sha256=sha,
                art_sha256=hashlib.sha256(Path(art).read_bytes()).hexdigest(),camera=camera,
                method="Opaque nearest visible node, perspective interpolation, linear bilinear mip0, sRGB 0-255 Y' P90-P10",
                probes=results)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ("asset","art","plan"):
        parser.add_argument(k,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    args=parser.parse_args()
    if args.out.suffix.lower()!=".json" or args.out.resolve() in {p.resolve() for p in (args.plan,args.art,args.asset)}:
        parser.error("Use a distinct output JSON")
    report=run(args.asset,args.art,args.plan)
    args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    raise SystemExit(0 if report["passed"] else 1)
