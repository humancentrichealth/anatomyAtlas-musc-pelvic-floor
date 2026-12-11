# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Read exact pelvic surfaces, reproduce sections, and verify signed preparations."""
from collections import defaultdict,deque
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
from math import dist
import json

from author import ASSET,CAVITIES,FAT,PLANES,ROOT,SLUG,vec,conduit,FOSSA_ROWS
from crossings import surface_pair_screen
from semantics import RIGHTS
import native_pipeline as n
from native_cap import raster

CANON=ROOT/"canonical-occupied"
FINAL="native-j"
GEOM=ROOT/FINAL/"geometry/export"
PRIMARY=ROOT/FINAL/"whole/export"/(SLUG+".10d")
EXACT=ROOT/"native-exact-occupied-primary-controls"
SIDES=("left","right")
D14=tuple(tuple(k*d for d in step) for step in product((0,1),repeat=3) if any(step) for k in (-1,1))
SOURCES={
   **{key:ROOT/"native-a"/key/"export" for key in ("urogenital","anorectal")},
   **{"dissection-"+side:ROOT/"native-d"/("dissection-"+side)/"export" for side in SIDES},
   **{"intact-"+side:ROOT/FINAL/("intact-"+side)/"export" for side in SIDES},
   "dissection-right":ROOT/"native-g/dissection-right-refine/export",
}

def unpack_surface(path):
    q,tris,lower,upper=n.mesh_sections(path)
    points=[tuple(a+(b-a)*v/65535 for a,b,v in zip(lower,upper,position)) for position in q]
    return points,tris

def sources(case):
    folder=SOURCES[case]
    leaf=next(folder.glob("*.10d"))
    return leaf,leaf.with_suffix(".sdfb"),next((folder/"sections").glob("*.json"))

def field_route(path,positions,expected_positive=True):
    size,spacing,level,at,cell=n.decode_field(path)
    origin=unpack_from("<3f",path.read_bytes(),12)
    raw=[cell(tuple(1000*x for x in p)) for p in positions]
    anchors=[{"pointM":p,"cell":q,"distanceM":at(q)} for p,q in zip(positions,raw)]
    if not expected_positive:
        assert all(row["distanceM"]<0 for row in anchors),anchors
        return {"effectiveDimensions":size,"source":n.pin(path),"negativeAnchors":anchors}
    assert all(row["distanceM"]>0 for row in anchors),anchors
    seed=raw[1]
    todo=deque([seed])
    seen={seed}
    prior={seed:None}
    exterior=None
    while todo and exterior is None:
        q=todo.popleft()
        if any(x in (0,s-1) for x,s in zip(q,size)):
            exterior=q
            break
        for d in D14:
            p=tuple(a+b for a,b in zip(q,d))
            if p not in seen and all(0<=x<s for x,s in zip(p,size)) and at(p)>0:
                prior[p]=q
                seen.add(p)
                todo.append(p)
    assert all(p in seen for p in raw),(path,len(seen),exterior,anchors)
    routes=[]
    for p in raw+[exterior] if exterior else raw:
        route=[]
        while p is not None:
            xyz=tuple(o+q*d for q,o,d in zip(p,origin,spacing))
            route.append({"cell":p,"pointM":xyz,"distanceM":at(p)})
            p=prior[p]
        routes.append(list(reversed(route)))
    return {"source":n.pin(path),"effectiveDimensions":size,"refinementLevels":level,
            "positiveAnchors":anchors,"anchorPathsD14":routes,"positiveNodesSeen":len(seen),
            "exteriorReached":exterior is not None}

def exact(path,plane):
    return n.cut_contours(n.mesh_surface(path),plane,True,True)

def descriptors(leaf):
    EXACT.mkdir(exist_ok=True)
    deck=EXACT/"source.vibe"
    rows=[n.HEADER.replace("# ","// "), 'requires [capability("capability.invoke")];']
    files=[]
    for i,(name,plane) in enumerate(PLANES.items()):
        var=f"cut_{i}"
        rows.append(f'let {var}=capability.invoke("hypermedia.manifold.configure_interactive_cutaway",{{source:"primary.10d",plane_abcd:{vec(plane)}}});')
        files.append(f'{{key:"{name}.json",resource:{var}.descriptor}}')
    rows.append("let mut asset={files:[ "+",".join(files)+"]};")
    if not deck.exists():
        n.write_text(deck,"\n".join(rows)+"\n")
    out=EXACT/"native.hmc"
    if not out.exists():
        n.native(EXACT,["produce","--profile","files","--quality-profile","production16","--source",deck,
             "--input","primary.10d","10d",leaf,"--out",out,"--export-dir",EXACT/"export"],EXACT/"produce.log")
    return EXACT/"export"

def topology():
    actual=GEOM/"anatomy/pelvis.10d"
    if PRIMARY.exists():
        assert n.section_bytes(actual,1)==n.section_bytes(PRIMARY,1)
    vertices,faces=unpack_surface(actual)
    proper=surface_pair_screen(vertices,faces,6)
    t=n.topology_probe(actual)
    edges=("openEdges","nonmanifoldEdges","windingDefects")
    assert t["negativeComponents"]==4 and not t["degenerateTriangles"]
    assert not any(c[k] for c in t["components"] for k in edges)
    assert proper["crossingPairs"]==0,proper
    t["pass"]=True
    return n.write_json(CANON/"canonical-native-topology.json",{**RIGHTS,"pass":True,
        "source":n.pin(actual),"topology":t,"properIntersectionScreen":proper},overwrite=True)

def anchors(case):
    if case in ("urogenital","anorectal"):
        rings=conduit(case)
        return [tuple(sum(p[k] for p in r)/len(r) for k in range(3)) for r in (rings[2],rings[5],rings[8])]
    return [(x*.001*(1 if case.endswith("left") else -1),y*.001,z*.001)
            for y,x,z,_,_ in (FOSSA_ROWS[2],FOSSA_ROWS[4],FOSSA_ROWS[7])]

def candidate(case):
    leaf,field,desc=sources(case)
    fat=case.startswith("intact-")
    proof=raster(leaf,field,desc,solid=fat)
    route=field_route(field,anchors(case),expected_positive=not fat)
    if fat:
        assert proof["qualifiedIntactTissueTriangles"]>=200 and not proof["rawLumenTriangles"],proof
    else:
        assert not route["exteriorReached"],route
        assert proof["wallTriangles"]>=200 and proof["trianglesWithAllVerticesInRealLumen"]>=350 and not proof["offTargetComponents"],proof
    return case,{"exactNativeSection":proof,"distinctSignedPhase":route,"labelScope":"intact retained adipose" if fat else "scoped real transverse interface"}

def mesh_volume(path):
    return triangles_volume(n.mesh_surface(path))

def triangles_volume(surface):
    return sum(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0])
               for a,b,c in surface)/6

def primary_shells(path):
    points,faces=unpack_surface(path)
    connected=defaultdict(list)
    for i,face in enumerate(faces):
        for j in face:
            connected[points[j]].append(i)
    left=set(range(len(faces)))
    results=[]
    while left:
        seed=left.pop()
        queue=[seed]
        component=[seed]
        while queue:
            i=queue.pop()
            for j in faces[i]:
                for k in connected[points[j]]:
                    if k in left:
                        left.remove(k)
                        queue.append(k)
                        component.append(k)
        indices=sorted(component)
        surface=[tuple(points[j] for j in faces[i]) for i in indices]
        vertices=sorted({p for face in surface for p in face})
        results.append((indices,surface,vertices,triangles_volume(surface)*1e9))
    return results

def exact_constituent(path,primary,side,negative=False):
    points,faces=unpack_surface(path)
    expected=abs(mesh_volume(path)*1e9)
    sgn=1 if side=="left" else -1
    valid=[r for r in primary if r[2][len(r[2])//2][0]*sgn>0 and (r[3]<0)==negative]
    indices,surface,verts,volume=min(valid,key=lambda r:abs(abs(r[3])-expected))
    assert abs(abs(volume)-expected)<3 and len(indices)==len(faces),(side,path,volume,expected,len(indices),len(faces))
    spatial=defaultdict(list)
    cell=lambda p:tuple(round(x/1e-5) for x in p)
    for v in verts:
        spatial[cell(v)].append(v)
    shifts=list(product((-1,0,1),repeat=3))
    distances=[]
    for q in set(points):
        coord=cell(q)
        nearest=min(dist(v,q) for d in shifts for v in spatial.get(tuple(a+b for a,b in zip(coord,d)),()))
        distances.append(nearest)
    assert max(distances)<.000004,(side,path,max(distances))
    return {"primaryNativeMeshFaceIndicesZeroBased":indices,"physicalIndexedFaceCount":len(indices),
           "signedNativeVolumeMm3":volume,"sameFrameReference":n.pin(path),"maxVertexSeparationM":max(distances)}

def side_interface(side, report, primary):
    intact,removed=report["intact-"+side],report["dissection-"+side]
    fat,_,_=sources("intact-"+side)
    cavity,_,_=sources("dissection-"+side)
    outline=cavity.parent/"proof"/(side+"-removed-fat-boundary.10d")
    mantle=GEOM/"parts"/(side+"_fossa_outer.10d")
    fascia=GEOM/"parts"/(side+"_fossa_fascia.10d")
    adipose=GEOM/"parts"/(side+"_fossa_adipose.10d")
    assert n.section_bytes(fat,1)==n.section_bytes(adipose,1),(fat,adipose)
    plane=intact["exactNativeSection"]["planeABCD"]
    assert plane==removed["exactNativeSection"]["planeABCD"]
    original,selected,assembly=exact(fat,plane),exact(cavity,plane),exact(PRIMARY,plane)
    mount=exact(mantle,plane)
    tissue_area,=original["allContourAreasMm2"]
    removed_area,=removed["exactNativeSection"]["exactNativeAreasMm2"]
    enclosing_area=max(mount["allContourAreasMm2"])
    assert .94<tissue_area/removed_area<1.0
    assert min(abs(q-enclosing_area) for q in assembly["allContourAreasMm2"])<.1
    volume=mesh_volume(fat)*1e9
    expected=mesh_volume(mantle)*1e9-mesh_volume(cavity)*1e9
    assert .94<volume/expected<1.0,(volume,expected)
    assert n.section_bytes(cavity,1)==n.section_bytes(fascia,1)
    primary_fat=exact_constituent(adipose,primary,side)
    # Inward fascia is the same exact native triangulation as the dissection.
    core=exact_constituent(outline,primary,side,negative=True)
    return {**RIGHTS,"pass":True,"side":side,"target":CAVITIES[2],
      "compartmentOccupancy":"tissue-occupied-dissection-interface","intactPrimary":n.pin(PRIMARY),
      "intactTissueSource":n.pin(fat),"removedSource":n.pin(cavity),"registeredPrimaryFascialPart":n.pin(fascia),
      "nativeRemovalBoundary":n.pin(outline),"identicalRegisteredIntactAdiposeMESH":n.pin(adipose),
      "actualCanonicalPositiveFat":primary_fat,"actualCanonicalInwardFascia":core,"sameCoordinatePlane":plane,
      "intactFatAreaMm2":tissue_area,"removedInterfaceAreaMm2":removed_area,"primaryRegionalOutlineMm2":enclosing_area,
      "intactFatVolumeMm3":volume,"nativeFascialCompartmentVolumeMm3":expected,
      "fatCompartmentAreaFraction":tissue_area/removed_area,"fatCompartmentVolumeFraction":volume/expected,
      "radialDepth":[.76,.90],"radialDepthScope":"Intrinsic inferior perineal fascia to subcutis chart, with deep anterior extension documented as a separate spatial relation.",
      "materialField":"The complete native MESH has a dedicated positive intra-fascial fat constituent per side. Each has exact geometry in its independently sealed, tissue-labeled MAT4 sectional leaf. The full-region optical render uses a shared soft-tissue material.",
      "cropScope":"Finite physiologic tissue interface. Native secondary window ends are teaching section bounds. A measured thin fascia separation preserves distinct oriented native components and is accounted for in the area and volume balance."}

def build_proofs():
    CANON.mkdir(exist_ok=True)
    proof=topology()
    with ThreadPoolExecutor(max_workers=3) as pool:
        report=dict(pool.map(candidate,SOURCES))
    clipped=exact(PRIMARY,PLANES["axial-pelvic-floor-urogenital-anorectal-hiatuses"])
    assert len(clipped["cavities"])==2,clipped
    axial_by_z=sorted(clipped["cavities"],key=lambda x:x["centroidM"][2])
    for case,physical in zip(("anorectal","urogenital"),axial_by_z):
        local_area,=report[case]["exactNativeSection"]["exactNativeAreasMm2"]
        assert abs(local_area-physical["areaMm2"])<.12,(case,local_area,physical["areaMm2"])
        report[case]["sameFramePrimarySection"]={"source":n.pin(PRIMARY),"areaMm2":physical["areaMm2"],
             "centerM":physical["centroidM"],"absoluteAreaDifferenceMm2":abs(local_area-physical["areaMm2"])}
    raw=PRIMARY.with_suffix(".sdfb")
    _,_,_,at,cell=n.decode_field(raw)
    samples=[]
    for name in ("urogenital","anorectal"):
        samples.append([at(cell(tuple(p*1000 for p in xyz))) for xyz in anchors(name)])
    barrier=at(cell((0,-12,0)))
    assert barrier<0 and all(v>0 for line in samples for v in line),(samples,barrier)
    # Surrounding tissue clearance and exact transverse contour separation are
    # established in the native assembled source; secondary fields test connectivity.
    route={"nativeWholeSignedMetres":samples,"registeredSeptalPointM":[0,-.012,0],
       "registeredSeptumSignedMetres":barrier,
       "betweenContourGapMm":1000*(min(q[1] for q in axial_by_z[1]["polygonOnPlaneM"])-max(q[1] for q in axial_by_z[0]["polygonOnPlaneM"]))}
    assert route["betweenContourGapMm"]>0
    primary=primary_shells(PRIMARY)
    interfaces={side:side_interface(side,report,primary) for side in SIDES}
    for side,witness in interfaces.items():
        n.write_json(CANON/(side+"-registered-occupied-interface.json"),witness)
    n.write_json(CANON/"registered-cavity-proof.json",{**RIGHTS,"pass":True,"targets":report,
        "registeredInterfaces":interfaces,"wholeDistinctCompartments":route,"nativeTopologyEvidence":proof})
    descriptors(PRIMARY)
    print({k:(v["exactNativeSection"]["trianglesWithAllVerticesInRealLumen"],v["exactNativeSection"]["qualifiedIntactTissueTriangles"])
           for k,v in report.items()},flush=True)

if __name__=="__main__":
    build_proofs()
