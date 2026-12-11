# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Native pelvic anatomy via metric, same-frame Synth loft sections."""
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from math import cos, exp, pi, sin
from pathlib import Path
from sys import argv

import native_pipeline as n

ROOT = Path(__file__).resolve().parent
SLUG = "female-bilateral-levator-ani-puborectalis-pubococcygeus-iliococcygeus-coccygeus-obturator-internus-perineal-membrane-ischioanal-fossae-and-sphincters-skl2"
ASSET = "urn:qualia:anatomy:medical-atlas:muscular:adult-reference:" + SLUG + ":r3"
JOB = "MUSC-PELVIC-FLOOR"
PRODUCER = "w80-p5-musc-pelvic-floor-perineum"
WALL = ASSET + "#pelvic-muscle-and-fascial-tissue"
FAT = ASSET + "#ischioanal-adipose-tissue"
CAVITIES = tuple(ASSET + "#" + suffix for suffix in (
    "urogenital-levator-hiatus-conduit-lumen", "anorectal-puborectalis-hiatus-conduit-lumen",
    "bilateral-ischioanal-fossa-perineal-recess-cavity"))
PLANES = {
    "coronal-levator-ani-obturator-ischioanal-fossae": (0,0,1,.025),
    "axial-pelvic-floor-urogenital-anorectal-hiatuses": (0,1,0,.012),
    "midsagittal-puborectalis-perineal-body": (1,0,0,0),
}
PREVIOUS = ROOT.parents[1] / "anatomy-wave60/musc-pelvic-floor-r2/author.py"
spec = spec_from_file_location("floor_r2", PREVIOUS)
lineage = module_from_spec(spec)
spec.loader.exec_module(lineage)
JOINTS = [
    ("sacrococcygeal-anchor", None, .044, (0,0,0,0)),
    ("levator-ani", 0, .074, (.16,.11,-.07,.07)),
    ("puborectalis", 1, .053, (.12,.10,-.07,.07)),
    ("pubococcygeus", 1, .068, (.12,.10,-.07,.07)),
    ("iliococcygeus", 1, .055, (.13,.10,-.07,.07)),
    ("coccygeus", 0, .046, (.08,.08,-.04,.04)),
    ("perineal-membrane", 1, .048, (.06,.06,-.03,.03)),
    ("external-urethral-sphincter", 6, .022, (.05,.06,-.02,.02)),
    ("external-anal-sphincter", 2, .028, (.07,.06,-.02,.02)),
    ("perineal-body", 6, .024, (.06,.06,-.02,.02)),
]
for side in ("left", "right"):
    JOINTS += [(side+"-"+part, parent, size, angles) for part,parent,size,angles in (
        ("obturator-internus", 0, .070, (.07,.06,-.05,.05)),
        ("tendinous-arch", 4, .067, (.04,.04,-.02,.02)),
        ("superficial-perineal-pouch", 6, .046, (0,0,0,0)),
        ("deep-perineal-pouch", 6, .050, (0,0,0,0)),
        ("ischioanal-adipose", 1, .052, (0,0,0,0)),
    )]
JOINTS += [(iri, parent, .030, (0,0,0,0)) for iri,parent in zip(CAVITIES, (7,8,1))]
def vec(xs):
    return "[" + ",".join(n.fmt(float(x)) for x in xs) + "]"
def loft(var, rings, curved=False):
    return lineage.loft_block(var, lineage.vibe_sections(rings), "cubic" if curved else "linear")
def open_loft(var, rings):
    return loft(var,rings).replace("caps: true","caps: false").replace("samples: 2","samples: 1")
def diff(var, positive, negative):
    return lineage.difference_block(var, positive, negative)
def merge(var, meshes):
    parts = ",".join(f'{{key:"{part}",mesh:{part}}}' for part in meshes)
    return f'let {var}_parts=capability.invoke("hypermedia.manifold.sweep_assembly_profile",{{title:"{var}",parts:[{parts}]}});\n'+\
           f'let {var}=capability.invoke("hypermedia.manifold.realize_instances",{{instances:{{prototype:{var}_parts.mesh,points:[[0,0,0]]}}}});'
def compile_leaf(var, mesh, target):
    return f'let {var}=capability.invoke("hypermedia.manifold.compile_10d",{{mesh:{mesh},entity_iri:"{target}"}});'
def pbr(var,mesh,color,roughness):
    return f'let {var}_graph=capability.invoke("hypermedia.surface.compile_bsdf_graph",{{closure:"principled_v2",base_color:{vec(color)},roughness:{roughness},metallic:0.0,ior:1.5,coat_weight:0.0,thin_film_nm:0.0}});\n'+\
           f'let {var}=capability.invoke("hypermedia.manifold.compile_10d_pbr",{{mesh:{mesh},entity_iri:"{ASSET}",bsdf_graph:{var}_graph.bsdf_json,topology:true,spatial_index:true}});'
def seal(var, mesh, res, iri, wall=WALL, padding=.004,base=None,refine=False):
    material=f",base_10d:{base}" if base else ""
    entity="" if base else f',entity_iri:"{ASSET}"'
    bounds=f",refinement_bounds:[{vec(refine[0])},{vec(refine[1])}]" if refine else ""
    return f'let {var}=capability.invoke("hypermedia.manifold.seal_sdf_brick_10d",{{mesh:{mesh}{entity},wall_iri:"{wall}",lumen_iri:"{iri}",resolution:{res},padding:{padding},narrow_band_voxels:4.0{material}{bounds}}});'
def cut(var, scope, plane):
    return f'let {var}=capability.invoke("hypermedia.manifold.configure_interactive_cutaway",{{source:{scope}.asset,plane_abcd:{vec(plane)}}});'
def tissue_cut(var, mesh, plane):
    p = [-plane[3]*axis for axis in plane[:3]]
    return f'let {var}=capability.invoke("hypermedia.manifold.bisect_plane",{{mesh:{mesh},plane_origin:{vec(p)},plane_normal:{vec(plane[:3])},clear_inner:false,clear_outer:true,fill_cap:false}});'
def rig():
    rows=[]
    for key,parent,length,angles in JOINTS:
        iri=key if key.startswith("urn:") else ASSET+"#"+key
        p="" if parent is None else f"parent:{parent},"
        rows.append(f'{{iri:"{iri}",{p}swing_twist_rad:{vec(angles)},solver_regime:0,bone_length_m:{length},segment_mass_kg:0,epistemic_tier:6,observation_method:0,confidence_q8:150,flags:0,provenance_assertion_idx:0}}')
    return 'let rigged=capability.invoke("hypermedia.kinetics.compile_skl2_rig",{source:sealed.asset,joints:['+",".join(rows)+']});'

def elliptical_rows(columns, axis=1, side=1, samples=64, relief=0):
    """Profile rows in mm. Mirror directions while maintaining outward mesh winding."""
    rings=[]
    for station, a, b, ra, rb in columns:
        row=[]
        for i in range(samples):
            k=side*i
            q=2*pi*k/samples
            gain=1+relief*(.67*cos(3*q)+.33*cos(5*q))
            x=side*(a+ra*gain*cos(q))
            second=b+rb*gain*sin(q)
            xyz=(x,station,second) if axis==1 else (x,second,station)
            row.append(tuple(v*.001 for v in xyz))
        rings.append(row if axis==1 else row[::-1])
    return rings

def floor_profiles():
    result=[]
    for ring in lineage.pelvic_bowl_sections():
        shaped=[]
        for i,(x,y,z) in enumerate(ring):
            opposite=ring[-i % len(ring)][1]
            center=(y+opposite)/2
            # Keep the full open lumen collar geometry while thinning the
            # fascial wings toward the wall rather than flattening the bowl.
            lateral=1-exp(-(max(abs(x)-.018,0)/.023)**2)
            shaped.append((x,center+(y-center)*(1-.68*lateral),z))
        result.append(shaped)
    return result

def conduit(which):
    if which=="urogenital":
        return lineage.hiatus_sections(.023,.012,.016,-.025,.007,.009)
    return lineage.hiatus_sections(-.021,.012,.013,-.025,.010,-.007)

# Crown-to-base changes are directed inferiorly, with the anterior process
# shifting superiorly along the deep pouch at the back of the membrane.
FOSSA_ROWS=(
    (-70,38,-25,7,13), (-68,39,-25,12,22), (-65,39,-24,15.5,25),
    (-59,40,-22,17,28), (-53,42,-20,17,31), (-47,44,-17,15.5,32),
    (-41,46,-15,13,32), (-36,49,-12,9,28), (-32,52,-9,6,24),
    (-29,54,-7,3.5,18), (-27,55,-5,1.7,8))
FASCIA_APERTURE = .053
FAT_SCALE = .977

def fossa_rows(side, kind):
    scale=FAT_SCALE if kind=="fat" else 1
    thickness={"inner":0, "fat":0, "outer":3.6}[kind]
    rows=[]
    for i,(y,x,z,rx,rz) in enumerate(FOSSA_ROWS):
        term=(-3.5 if i==0 else 3.5 if i==len(FOSSA_ROWS)-1 else 0) if kind=="outer" else 0
        if kind=="fat":
            term=.45 if i==0 else -.28 if i==len(FOSSA_ROWS)-1 else 0
        rows.append((y+term,x,z,rx*scale+thickness,rz*scale+thickness))
    return elliptical_rows(rows,side=side,relief=.065)

OBTURATOR=(
    (-50,61,7,3.0,17),(-44,64,1,4.2,26),(-38,70,-4,4.7,32),
    (-29,73,-8,4.2,43),(-21,71,-9,5.8,46),(-13,72,-8,5.6,45),
    (-4,71,-4,5.3,42),(7,68,0,5.1,37),(16,64,4,4.7,33),
    (24,59,7,4.2,29),(33,54,9,3.8,22),(42,48,10,3.4,17),
    (49,42,11,2.5,12),(54,37,12,1.5,7))
ARCH=(
    (-42,56,16.5,1.15,1.2),(-37,64,19,1.2,1.25),(-30,67,19.5,1.2,1.35),
    (-23,63.5,19,1.25,1.45),(-16,61.7,18,1.25,1.4),
    (-8,63.6,17,1.25,1.25),(0,64.6,17,1.15,1.22),(8,63.5,17,1.15,1.25),
    (16,59.8,17.5,1.05,1.2),(24,55.4,18,1,1.15),
    (32,51.0,18.2,.95,1.1),(40,46.3,17.5,.9,1.0),(48,39.2,15,.8,.9),
    (52,34.7,13.5,.7,.8))
MEMBRANE=(
    (19,20,-41,12,1.0),(27,22,-40,12,1.6),(36,24,-39,13,1.6),
    (45,23,-38,12,1.6),(54,22,-37,11,1.3),(61,21,-36,7,1.0))
SUPERFICIAL=(
    (23,22,-54,4,3),(29,24,-56,6,4),(38,27,-58,7,5),
    (48,29,-58,7,5),(57,29,-55,5,4),(65,27,-51,3,2))
DEEP=(
    (29,26,-32,4,2),(38,29,-31,7,3),(48,30,-31,7,3),(56,30,-31,5,3),(62,28,-32,3,2))
PERINEAL_BODY=(
    (-57,0,2,3.0,3.3),(-53,0,1,6.0,5.6),(-49,0,0,7.5,7.2),
    (-44,0,0,7.3,7.5),(-40,0,1,5.2,5.5),(-37,0,2,3.2,3.4))
SPHINCTERS={
    "anal":(-22,-64,-39,13.4,12.5,7.2,7.7),
    "urethral":(41,-54,-32,7.6,7.2,2.3,2.8),
}

def sphincter_rows(key, inner=False):
    center, y0, y1, rx, rz, smallx, smallz=SPHINCTERS[key]
    if inner:
        rx,rz=smallx,smallz
    rows=[]
    for k,scale in ((0,.75),(.10,.9),(.25,1),(.50,1.04),(.75,1),(.90,.9),(1,.75)):
        rows.append((y0+k*(y1-y0),0,center+(k-.5)*(4 if key=="anal" else -5),rx*scale,rz*scale))
    return elliptical_rows(rows,relief=.03 if inner else .09)

def layout():
    yield "pelvic_diaphragm", floor_profiles(), True
    for side,sign in (("left",1),("right",-1)):
        for name,stations,axis in (
            ("obturator",OBTURATOR,2),("arch",ARCH,2),("membrane",MEMBRANE,2),
            ("superficial_pouch_muscle",SUPERFICIAL,2),("deep_pouch_muscle",DEEP,2)):
            shift={"obturator":5.8,"arch":2.35}.get(name,0)
            stations=[(a,b+shift,c,d,e) for a,b,c,d,e in stations]
            profile=elliptical_rows(stations,axis,sign,relief=.04)
            if name=="obturator":
                profile=[[(x+sign*.0042*max(-y/.052,0)**1.6,y,z) for x,y,z in ring] for ring in profile]
            yield side+"_"+name, profile, False
    yield "perineal_body",elliptical_rows(PERINEAL_BODY,relief=.04),False

def build(case):
    rows=[n.HEADER.replace("# ","// "), 'requires [capability("capability.invoke")];']
    outputs=[]
    def out(key, res):
        outputs.append(f'{{key:"{key}",resource:{res}}}')
    def leaf(name,mesh,identity,key):
        rows.append(compile_leaf(name,mesh,identity))
        out(key,name)
    if case in ("geometry","whole","both-controls","urogenital","anorectal"):
        rows.extend((loft("pelvic_diaphragm",floor_profiles(),True),loft("uro_bore",conduit("urogenital"),True),
                     loft("anal_bore",conduit("anorectal"),True)))
        rows.extend((diff("floor_uro","pelvic_diaphragm","uro_bore"),diff("diaphragm","floor_uro","anal_bore")))
    if case in ("geometry","whole"):
        parts=["diaphragm"]
        for key,rings,curved in layout():
            if key=="pelvic_diaphragm":
                continue
            rows.append(loft(key,rings,curved))
            if "_sphincter" not in key:
                parts.append(key)
            if case=="geometry" and "_sphincter" not in key:
                leaf(key+"_leaf",key,ASSET+"#"+key.replace("_","-"),"parts/"+key+".10d")
        for k in SPHINCTERS:
            piece=k+"_sphincter_wall"
            outer=sphincter_rows(k)
            inner=sphincter_rows(k,inner=True)
            rows.append(open_loft(piece+"_unwelded",outer+list(reversed(inner))+outer[:1]))
            rows.append(merge(piece,[piece+"_unwelded"]))
            parts.append(piece)
            if case=="geometry":
                leaf(k+"_leaf",piece,ASSET+"#external-"+k+"-sphincter","parts/"+piece+".10d")
        for side,sign in (("left",1),("right",-1)):
            outer=side+"_fossa_outer"
            inner=side+"_fossa_interface"
            fascia=side+"_fossa_fascia"
            fat=side+"_fossa_adipose"
            rows.extend((loft(outer,fossa_rows(sign,"outer")),loft(inner,fossa_rows(sign,"inner")),
                         diff(fascia,outer,inner),loft(fat,fossa_rows(sign,"fat"))))
            parts.extend((fascia,fat))
            if case=="geometry":
                for key,target in ((outer,"fossa-extent"),(fascia,"fossa-fascia"),(fat,"ischioanal-adipose")):
                    leaf(key+"_leaf",key,ASSET+"#"+side+"-"+target,"parts/"+key+".10d")
        rows.append(merge("whole",parts))
        if case=="geometry":
            leaf("primary","whole",ASSET,"anatomy/pelvis.10d")
            leaf("floor","diaphragm",ASSET+"#pelvic-diaphragm","parts/pelvic-diaphragm.10d")
            for i,(name,plane) in enumerate(PLANES.items()):
                rows.append(tissue_cut("ref_"+str(i),"whole",plane))
                leaf("ref_vis_"+str(i),"ref_"+str(i),ASSET+"#"+name,"controls/"+name+".10d")
            for k in ("uro","anal"):
                leaf(k+"_vis",k+"_bore",CAVITIES[0 if k=="uro" else 1],"parts/"+k+"-conduit-boundary.10d")
        else:
            rows.extend((pbr("optical","whole",(.55,.24,.20),.61),seal("sealed","whole",56,CAVITIES[0],base="optical"),rig()))
            out(SLUG+".10d","rigged.container_10d")
            out(SLUG+".sdfb","sealed.field")
            out("materials/pelvic-soft-tissue.bsdf.json","optical_graph.bsdf_json")
    if case in ("urogenital","anorectal"):
        idx=0 if case=="urogenital" else 1
        cavity=conduit(case)
        ext=[]
        for j,ring in enumerate(cavity):
            y=ring[0][1]
            center=sum(p[2] for p in ring)/len(ring)
            # An isolated window shares the exact dissection chart bore.
            # Detached from the neighboring conduit at the same cut level.
            rx=max(p[0] for p in ring)
            rz=max(p[2] for p in ring)-center
            ext.append([( (rx+.006)*cos(2*pi*i/48), y+(-.005 if j==0 else .005 if j==len(cavity)-1 else 0),
                           center+(rz+.006)*sin(2*pi*i/48)) for i in range(48)])
        rows.extend((loft("chart_outer",ext,True),diff("chart_wall","chart_outer","uro_bore" if idx==0 else "anal_bore"),
                     seal("named","chart_wall",48,CAVITIES[idx],padding=.003)))
        out(case+"-hiatus.10d","named.asset")
        out(case+"-hiatus.sdfb","named.field")
        name="axial-transverse-"+case+"-hiatus"
        rows.append(cut("section","named",(0,1,0,.012)))
        out("sections/"+name+".json","section.descriptor")
    if case.startswith(("dissection-","intact-")):
        member,side,*candidate=case.split("-")
        sign=1 if side=="left" else -1
        if member=="dissection":
            x=(.017,.068) if sign>0 else (-.068,-.017)
            bounds=((x[0],-.074,-.058),(x[1],-.023,.022)) if candidate==["refine"] else False
            rows.extend((loft("local_outer",fossa_rows(sign,"outer")),loft("interface",fossa_rows(sign,"inner")),
                         diff("chart","local_outer","interface"),seal("named","chart",48,CAVITIES[2],padding=.004 if candidate else .003,refine=bounds)))
        else:
            rows.extend((loft("fat",fossa_rows(sign,"fat")),pbr("optical","fat",(.78,.62,.30),.56),
                         seal("named","fat",48,CAVITIES[2],wall=FAT,padding=.003,base="optical")))
            out("materials/"+side+"-ischioanal-adipose.bsdf.json","optical_graph.bsdf_json")
        if member=="dissection":
            leaf("removed","interface",FAT,"proof/"+side+"-removed-fat-boundary.10d")
        out(member+"-"+side+"-ischioanal.10d","named.asset")
        out(member+"-"+side+"-ischioanal.sdfb","named.field")
        name="axial-"+side+"-ischioanal-"+("fascial-interface" if member=="dissection" else "intact-adipose")
        rows.append(cut("section","named",(0,1,0,FASCIA_APERTURE)))
        out("sections/"+name+".json","section.descriptor")
    rows.append("let mut asset={files:[\n"+",\n".join(outputs)+"\n]};")
    return "\n".join(rows)+"\n"

def run(case, attempt="native-a"):
    work=ROOT/attempt/case
    work.mkdir(parents=True,exist_ok=True)
    source=work/"source.vibe"
    n.write_text(source,build(case))
    n.native(work,["produce","--profile","files","--quality-profile","production16","--source",source,
                   "--out",work/"native.hmc","--export-dir",work/"export"],work/"produce.log",timeout=2200)

if __name__=="__main__":
    run(argv[1],argv[2] if len(argv)>2 else "native-a")
