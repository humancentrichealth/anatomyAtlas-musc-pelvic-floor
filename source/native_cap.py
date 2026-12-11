# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Reproduce native cardinal tetrahedral cavity caps and compare to exact renal mesh."""
from collections import defaultdict
from functools import lru_cache
from itertools import combinations
from math import atan2,floor,hypot
from struct import unpack_from
import json
import native_pipeline as n
RIGHTS={"copyright":n.RIGHTS,"license":n.LICENSE,"licenseUrl":n.LICENSE_IRI}


CORNERS=((0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1))
TETS=((0,1,2,6),(0,2,3,6),(0,3,7,6),(0,7,4,6),(0,4,5,6),(0,5,1,6))

def cap_vertices(polygon):
    output=[]
    for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        if a[2]>=0:
            output.append(a[:2])
        if a[2]*b[2]<0:
            t=a[2]/(a[2]-b[2])
            output.append(tuple(x+(y-x)*t for x,y in zip(a[:2],b[:2])))
    return output

def inside(polygon,p):
    x,y=p
    count=sum((a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]
              for a,b in zip(polygon,polygon[1:]+polygon[:1]))
    return bool(count%2)

def dist_to_boundary(polygon,point):
    best=float("inf")
    for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        vx,vy=b[0]-a[0],b[1]-a[1]
        denom=vx*vx+vy*vy
        t=0 if denom==0 else max(0,min(1,((point[0]-a[0])*vx+(point[1]-a[1])*vy)/denom))
        best=min(best,hypot(point[0]-(a[0]+t*vx),point[1]-(a[1]+t*vy)))
    return best

def raster(leaf,raw,descriptor,solid=False):
    declared=json.loads(descriptor.read_bytes())
    abcd=declared["plane_abcd"]
    pivot=next(i for i,val in enumerate(abcd[:3]) if abs(val)==1)
    axes=(pivot,*[i for i in range(3) if i!=pivot])
    dx=-abcd[3]/abcd[pivot]
    native_dims,native_step,level,at,_=n.decode_field(raw)
    dims=tuple(native_dims[i] for i in axes)
    step=tuple(native_step[i] for i in axes)
    raw_origin=unpack_from("<3f",raw.read_bytes(),12)
    origin=tuple(raw_origin[i] for i in axes)
    @lru_cache(maxsize=None)
    def values(index):
        return at(tuple(index[axes.index(i)] for i in range(3)))
    slab=floor((dx-origin[0])/step[0])
    col_frac=(dx-(origin[0]+slab*step[0]))/step[0]
    assert 0<col_frac<1
    nodes=[]
    sets=[]
    opens=[]
    spans={}
    def root(i):
        while sets[i]!=i:
            sets[i]=sets[sets[i]]
            i=sets[i]
        return i
    def link(a,b):
        a,b=root(a),root(b)
        if a!=b:
            sets[b]=a
            opens[a]=opens[a] or opens[b]
    def boundary(edge_endpoints):
        return any(all(node[axis]==end for edge in edge_endpoints for node in edge) for axis in (1,2)
                   for end in (0,dims[axis]-1))
    negative_tissue=0
    tissue_triangles=[]
    for y in range(dims[1]-1):
        for z in range(dims[2]-1):
            corners=[(slab+dx,y+dy,z+dz) for dx,dy,dz in CORNERS]
            for tet in TETS:
                sample=[]
                for a,b in combinations(sorted(corners[i] for i in tet),2):
                    if a[0]==b[0]:
                        continue
                    py=origin[1]+(a[1]+(b[1]-a[1])*col_frac)*step[1]
                    pz=origin[2]+(a[2]+(b[2]-a[2])*col_frac)*step[2]
                    v=values(a)+(values(b)-values(a))*col_frac
                    sample.append((py,pz,v,(a,b)))
                if len(sample)<3:
                    continue
                ymid=sum(s[0] for s in sample)/len(sample)
                zmid=sum(s[1] for s in sample)/len(sample)
                sample.sort(key=lambda s:atan2(s[1]-zmid,s[0]-ymid))
                if any(s[2]<0 for s in sample):
                    wall=cap_vertices([(s[0],s[1],-s[2],s[3]) for s in sample])
                    negative_tissue+=len(wall)-2
                    if solid:
                        tissue_triangles.extend((wall[0],wall[i],wall[i+1]) for i in range(1,len(wall)-1))
                if not any(s[2]>0 for s in sample):
                    continue
                i=len(nodes)
                nodes.append(sample)
                sets.append(i)
                opens.append(False)
                for a,b in zip(sample,sample[1:]+sample[:1]):
                    if a[2]<=0 and b[2]<=0:
                        continue
                    ei,ej=tuple(sorted((a[3],b[3])))
                    prev=spans.get((ei,ej))
                    spans[ei,ej]=i
                    if prev is not None:
                        link(i,prev)
                    if boundary((ei,ej)) or (a[2]>0 and boundary((a[3],a[3]))):
                        opens[root(i)]=True
    components=defaultdict(list)
    for i,patch in enumerate(nodes):
        head=root(i)
        if opens[head]:
            continue
        pol=cap_vertices(patch)
        if len(pol)>=3:
            components[head].extend((pol[0],pol[j],pol[j+1]) for j in range(1,len(pol)-1))
    geom=n.cut_contours(n.mesh_surface(leaf),abcd,True,True)
    assert geom["openVertices"]==0 and (geom["cavities"] or solid),geom
    polygons=[c["polygonOnPlaneM"] for c in geom["cavities"]]
    @lru_cache(maxsize=None)
    def in_outline(i,p):
        return inside(polygons[i],p)
    triangles=[tri for g in components.values() for tri in g]
    wall=native_negative=negative_tissue
    assert declared["lumen_triangles"]==len(triangles),(declared["lumen_triangles"],len(triangles))
    assert declared["cut_wall_triangles"]==wall,(declared["cut_wall_triangles"],wall)
    qualified_tissue=sum(any(all(inside(c["polygonOnPlaneM"],p) for p in triangle) for c in geom["allContours"]) for triangle in tissue_triangles) if solid else None
    strict=[t for t in triangles if any(all(in_outline(i,p) for p in t) for i in range(len(polygons)))]
    component_overrides=[]
    for group in components.values():
        ninside=sum(any(in_outline(j,tuple(sum(p[i] for p in t)/3 for i in (0,1))) for j in range(len(polygons))) for t in group)
        component_overrides.append({"nativeTriangles":len(group),"centroidInsideRealFluid":ninside})
    return {**RIGHTS,"field":n.pin(raw),"leaf":n.pin(leaf),"descriptor":n.pin(descriptor),"planeABCD":abcd,
        "wallTriangles":wall,"qualifiedIntactTissueTriangles":qualified_tissue,"rawLumenTriangles":len(triangles),"trianglesWithAllVerticesInRealLumen":len(strict),
        "excludedBoundaryTriangles":len(triangles)-len(strict),"closedNativeComponents":component_overrides,
        "offTargetComponents":sum(1 for q in component_overrides if q["centroidInsideRealFluid"]==0),
        "exactNativeAreasMm2":[c["areaMm2"] for c in geom["cavities"]]}
