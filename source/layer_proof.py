# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Measure native muscle, aponeurosis, fossa extent and sphincter landmarks."""
from math import dist
from collections import defaultdict
import native_pipeline as n
from author import ASSET, ROOT, SPHINCTERS, floor_profiles
from physical import CANON, GEOM, PRIMARY, exact, unpack_surface, sources
from semantics import RIGHTS

def closest(point,surface):
    return n.point_surface_distance(point,surface)

def trace_at(profile,x,z):
    ring=min(profile,key=lambda r:abs(r[0][2]-z))
    above=[t for t in ring if t[1]>=0]
    return min(above,key=lambda p:abs(p[0]-x))

def measure():
    parts=GEOM/"parts"
    diaphragm=parts/"pelvic-diaphragm.10d"
    floor=n.mesh_surface(diaphragm)
    profiles=floor_profiles()
    targets={
        "puborectalis":[(12,-24),(18,-21),(19,-14),(12,-7)],
        "pubococcygeus":[(19,27),(24,15),(27,6),(29,-8)],
        "iliococcygeus":[(37,-2),(40,-11),(42,-20),(42,-31)],
        "coccygeus":[(38,-35),(34,-39),(28,-44),(19,-49)],
    }
    landmarks=[]
    for side,sgn in (("left",1),("right",-1)):
        for muscle,coords in targets.items():
            points=[trace_at(profiles,sgn*x*.001,z*.001) for x,z in coords]
            offsets=[1000*closest(p,floor) for p in points]
            landmarks.append({"role":muscle,"side":side,"qualifier":"Representative fiber direction on the sculpted native superficial relief.",
                "registeredNativeLeaf":n.pin(diaphragm),"guideCoordinatesM":points,"distanceToNativeFloorMm":offsets})
    arch_rows=[]
    for s in ("left","right"):
        arch=parts/(s+"_arch.10d")
        muscle=parts/(s+"_obturator.10d")
        a=unpack_surface(arch)[0]
        locations=[]
        for ap in (-.036,-.027,-.015,0,.017,.032,.045):
            ring=sorted(a,key=lambda q:abs(q[2]-ap))[:64]
            center=tuple(sum(v[i] for v in ring)/len(ring) for i in range(3))
            locations.append({"centerM":center,"floorClearanceMm":1000*closest(center,floor),
                "obturatorClearanceMm":1000*closest(center,n.mesh_surface(muscle))})
        arch_rows.append({"side":s,"arch":n.pin(arch),"obturator":n.pin(muscle),"directedPosteriorToAnteriorSamples":locations,
             "scope":"Registered adult teaching span from posterolateral ischial region toward the pubis; preparative component relief separates fascia and muscle surfaces."})
    layers=[]
    for s in ("left","right"):
        p=[parts/(s+"_"+name+".10d") for name in ("superficial_pouch_muscle","membrane","deep_pouch_muscle")]
        witnesses=[]
        for q in p:
            verts,_=unpack_surface(q)
            near=[v for v in verts if abs(v[2]-.045)<=.007]
            witnesses.append({"source":n.pin(q),"nearAnteriorYExtentM":[min(v[1] for v in near),max(v[1] for v in near)],
                              "regionM":[.038,.052]})
        assert witnesses[0]["nearAnteriorYExtentM"][1]<witnesses[1]["nearAnteriorYExtentM"][0]
        assert witnesses[1]["nearAnteriorYExtentM"][1]<witnesses[2]["nearAnteriorYExtentM"][0]
        layers.append({"side":s,"inferiorToSuperior":witnesses})
    sleeves=[]
    for key,(center,y0,y1,*_) in SPHINCTERS.items():
        path=parts/(key+"_sphincter_wall.10d")
        q=(0,1,0,-(y0+y1)*.0005)
        shape=exact(path,q)
        assert shape["openVertices"]==0 and len(shape["cavities"])==1
        cap=shape["cavities"][0]
        portal=n.topology_probe(path)
        assert len(portal["components"])==1 and not portal["negativeComponents"]
        qv,ft,_,_=n.mesh_sections(path)
        conn={tuple(sorted((qv[a],qv[b]))) for f in ft for a,b in zip(f,f[1:]+f[:1])}
        euler=len(set(qv))-len(conn)+len(ft)
        assert euler==0,(path,euler)
        sleeves.append({"label":"external "+key+" sphincter","nativePart":n.pin(path),"transversePlane":q,"centerM":cap["centroidM"],
           "throughSleeveEuler":euler,"sleeveApertureMm2":cap["areaMm2"],"nativeOuterContourMm2":max(shape["allContourAreasMm2"]),
           "scope":"Open sleeve bounds modeled independently from the local levator hiatus acquisition."})
    body=parts/"perineal_body.10d"
    bodycut=exact(body,(1,0,0,0))
    assert bodycut["wallAndCavityContourCount"]==1 and not bodycut["openVertices"]
    fat_plans=[]
    for s in ("left","right"):
        fat,_,_=sources("intact-"+s)
        data=[]
        for y in (-.066,-.059,-.053,-.047,-.041,-.035,-.030):
            shape=exact(fat,(0,1,0,-y))
            c,=shape["allContours"]
            data.append({"YMetres":y,"centroidM":c["centroidM"],"areaMm2":c["areaMm2"],
                         "anteriorLateralRecessExtentM":max(p[1] for p in c["polygonOnPlaneM"])})
        fat_plans.append({"side":s,"intactSource":n.pin(fat),"inferiorToSuperiorTaper":data})
    result={**RIGHTS,"pass":True,"canonicalSource":n.pin(PRIMARY),"fiberLandmarkRoutes":landmarks,
       "obturatorInternusAndTendinousArch":arch_rows,"perinealPouchLayerWitnesses":layers,
       "nativeExternalSphincterSleeves":sleeves,"midsagittalPerinealBody":{
         "source":n.pin(body),"plane":[1,0,0,0],"areaMm2":bodycut["allContourAreasMm2"][0]},
       "occupiedFossaWedge":fat_plans,
       "nativeRigScope":"Prescribed synthetic bounds seed the native continence rig; no physiological effort, recruitment or pressure is inferred."}
    print(n.write_json(CANON/"layer-and-sphincter-proof.json",result,overwrite=True),flush=True)

if __name__=="__main__":
    measure()
