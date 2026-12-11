# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Seal the pelvic-floor golden native handoff."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
import json
import sys
from shutil import copyfile

import native_pipeline as n
from author import ROOT,SLUG,ASSET,CAVITIES,FAT,JOB,PRODUCER,JOINTS,PLANES
from physical import CANON,EXACT,GEOM,PRIMARY,SOURCES,SIDES,sources
from semantics import SCOPE,OPEN,RIGHTS,validate

DISPATCH=Path("C:/github/anatomy/working/medical-atlas/production-wave-80-dispatch")
sys.path.insert(0,str(DISPATCH))
from target_review import check_targets
from named_planes import named_planes
from release_sections import examine

def physical_path(p):
    path=Path(p).absolute()
    actual=str(path)
    escaped=chr(92)*2+"?"+chr(92)
    return Path(escaped+actual) if len(actual)>244 and not actual.startswith(escaped) else path

def pin(path,expected=None):
    p=physical_path(path)
    blob=p.read_bytes()
    digest=sha256(blob).hexdigest()
    if expected:
        assert digest==expected,(p,digest,expected)
    return {"path":str(p) if str(p).startswith(chr(92)*2+"?") else p.as_posix(),"sha256":digest,"bytes":len(blob)}

def read(path):
    return json.loads(physical_path(path).read_bytes())

n.pin=pin
n.sha=lambda p:pin(p)["sha256"]

def inventory():
    items={PRIMARY.name:PRIMARY,PRIMARY.with_suffix(".sdfb").name:PRIMARY.with_suffix(".sdfb")}
    for p in sorted(GEOM.rglob("*.10d")):
        items[p.relative_to(GEOM).as_posix()]=p
    optic=PRIMARY.parent/"materials"
    for mat in optic.glob("*.json"):
        items["materials/"+mat.name]=mat
    for d in (PRIMARY.parent.parent,GEOM.parent,EXACT):
        items["source/"+d.parent.name+"-"+d.name+".vibe"]=d/"source.vibe"
    for name in PLANES:
        items["history/unscored-exact-primary/"+name+".json"]=EXACT/"export"/(name+".json")
    for name,d in SOURCES.items():
        leaf,field,descriptor=sources(name)
        items["windows/"+leaf.name]=leaf
        items["windows/"+field.name]=field
        items["sections/"+descriptor.name]=descriptor
        items["source/"+name+".vibe"]=d.parent/"source.vibe"
        for folder in ("materials","proof"):
            for p in (d/folder).glob("*"):
                items[folder+"/"+p.name]=p
    for name in ("element.n3","element.q42",SLUG+".q42","element.shacl.ttl","element.shex","manifest.q42.yaml",
                 "species.md","native-vault-readback.json","spatial-rules.n3","source-register.json",
                 "canonical-native-topology.json","registered-cavity-proof.json",
                 "left-registered-occupied-interface.json","right-registered-occupied-interface.json",
                 "layer-and-sphincter-proof.json"):
        items[name]=CANON/name
    for name in ("author.py","native_pipeline.py","crossings.py","semantics.py","native_cap.py","physical.py","release.py","layer_proof.py"):
        items["source/"+name]=ROOT/name
    return items

def pack(items):
    bundle=CANON/(SLUG+".hmc")
    if not bundle.exists():
        entries=[]
        args=[]
        for i,(key,path) in enumerate(items.items()):
            kind={".sdfb":"binary",".py":"text"}.get(path.suffix,path.suffix[1:])
            handle=f"asset-{i:03d}"
            entries.append(f'{{key:"{key}",kind:"{kind}",input:"{handle}"}}')
            args.extend(("--input",handle,kind,path))
        deck=CANON/"canonical-pack.vibe"
        if not deck.exists():
            n.write_text(deck,n.HEADER.replace("# ","// ")+"let mut asset={files:[\n"+",\n".join(entries)+"\n]};\n")
        n.native(CANON,["produce","--profile","files","--quality-profile","production16","--source",deck,
                 "--out",bundle,"--export-dir",CANON/"export","--present",CANON/(SLUG+".html"),*args],CANON/"pack.log")
    return bundle

def strict_reopen(bundle,items):
    strict=CANON/"strict"/bundle.name
    strict.parent.mkdir(exist_ok=True)
    if not strict.exists():
        n.native(CANON,["produce","--reopen",bundle,"--out",strict,"--export-dir",strict.parent/"export"],CANON/"strict.log")
    assert n.sha(bundle)==n.sha(strict)
    members=[]
    for key,path in items.items():
        digest=n.sha(path)
        assert n.sha(CANON/"export"/key)==n.sha(strict.parent/"export"/key)==digest,key
        members.append({"memberKey":"outputs/"+key,"sha256":digest})
    return strict,n.write_json(CANON/"strict-members.json",{**RIGHTS,"pass":True,"bundle":pin(bundle),
        "strict":pin(strict),"memberCount":len(members),"members":members})

def read_rig(leaf):
    raw=n.section_bytes(leaf,16)
    cbld=n.section_bytes(leaf,8)
    assert raw[:4]==b"SKL2"
    assert unpack_from("<HHH",raw,4)[::2]==(2,len(JOINTS))
    parts=[]
    for i,(name,parent,length,bounds) in enumerate(JOINTS):
        iri=name if name.startswith("urn:") else ASSET+"#"+name
        off=32+64*i
        ident,p=unpack_from("<QH",raw,off)
        bb=unpack_from("<4f",raw,off+16)
        assert ident==n.q_hash(iri) and p==(65535 if parent is None else parent)
        assert all(abs(a-b)<1e-6 for a,b in zip(bounds,bb))
        if iri in CAVITIES or iri.endswith("-ischioanal-adipose"):
            assert iri.encode("utf-8") in cbld
        parts.append({"iri":iri,"parentIndex":p,"bounds":bb,"lengthM":length})
    return parts

def previews(leaf,bundle):
    directory=CANON/"preview"
    if not directory.exists():
        n.native(CANON,["preview","--asset",leaf,"--out",directory,"--hmc",bundle,
                        "--asset-key","outputs/"+leaf.name],CANON/"preview.log",gpu=True)
    return {k:pin(directory/(j+"-view-assumed.png")) for k,j in (
        ("front","front"),("side","side"),("threeQuarter","three-quarter"))}

def verify_native():
    receipt=CANON/"native-verify.json"
    if receipt.exists():
        return n.pin(receipt)
    result=json.loads(n.native(CANON,["verify-outputs",CANON/"export"],timeout=500).stdout)
    assert result["overall_technical_status"]=="pass",result
    return n.write_json(receipt,{**RIGHTS,**result})

def key_for(case):
    *_,desc=sources(case)
    return "outputs/sections/"+desc.name

def target_entry(case,report,proof):
    r=report["targets"][case]
    b=r["exactNativeSection"]
    return {"mode":"enclosed","member":key_for(case),"sourceSha256":b["leaf"]["sha256"],
          "nativeFieldSha256":b["field"]["sha256"],"genuineLumenTriangles":b["trianglesWithAllVerticesInRealLumen"],
          "excludedBoundaryTriangles":b["excludedBoundaryTriangles"],"offTargetComponents":b["offTargetComponents"],
          "boundaryComparison":b,"artifacts":[proof]}

def occupied(side,report,proof,leaf):
    q=report["targets"]["intact-"+side]["exactNativeSection"]
    receipt=pin(CANON/(side+"-registered-occupied-interface.json"))
    rec=target_entry("dissection-"+side,report,proof)
    rec.update({"mode":"occupied-interface","side":side,"intactPrimarySha256":n.sha(leaf),
                "intactTissueSection":key_for("intact-"+side),"intactTissueSourceSha256":q["leaf"]["sha256"],"intactTissueIri":FAT,
                "intactRegistrationEvidence":receipt,"qualifiedIntactTissueTriangles":q["qualifiedIntactTissueTriangles"],
                "sameCoordinateInterfaceProof":receipt,"cutawayReceipt":receipt,"radialDepth":[.76,.90],
                "primaryTissueConstituentIri":ASSET+"#"+side+"-ischioanal-adipose",
                "primaryTissueFaces":report["registeredInterfaces"][side]["actualCanonicalPositiveFat"]["physicalIndexedFaceCount"],
                "primaryOccupiedNativeVolumeMm3":report["registeredInterfaces"][side]["intactFatVolumeMm3"]})
    rec["artifacts"].append(receipt)
    return rec

def finish():
    items=inventory()
    bundle=pack(items)
    leaf=CANON/"export"/PRIMARY.name
    rig=read_rig(leaf)
    report=read(CANON/"registered-cavity-proof.json")
    proof=pin(CANON/"registered-cavity-proof.json")
    with ThreadPoolExecutor(max_workers=4) as pool:
        callable_items=(lambda:strict_reopen(bundle,items),lambda:previews(leaf,bundle),verify_native,
                        lambda:pin(CANON/"native-model-validation.json") if (CANON/"native-model-validation.json").exists() else validate(CANON,leaf,rig))
        (strict,members),views,technical,model=[f.result() for f in [pool.submit(fn) for fn in callable_items]]
    thresholds={iri:target_entry(case,report,proof) for iri,case in zip(CAVITIES[:2],("urogenital","anorectal"))}
    thresholds[CAVITIES[2]]=occupied("left",report,proof,leaf)
    thresholds[CAVITIES[2]]["counterparts"]=[occupied("right",report,proof,leaf)]
    planes={name:{"member":"outputs/history/unscored-exact-primary/"+name+".json","planeABCD":plane,
        "sourceSha256":n.sha(leaf),"activeTissueMember":"outputs/controls/"+name+".10d",
        "reason":"Native exact whole-model section archived as a diagnostic. Published exact tissue clip avoids false shared lumen labeling. Physically isolated same-frame region cuts qualify picks."}
        for name,plane in PLANES.items()}
    files={"leaf":leaf,"field":leaf.with_suffix(".sdfb"),"bundle":bundle,"elementVault":CANON/"element.q42","structureVault":CANON/(SLUG+".q42")}
    file_pins={k:pin(p) for k,p in files.items()}
    model_scope=OPEN+" Both levator teaching windows are bounded registered samples. The intact canonical MESH has explicit bilateral adipose and inward fascia constituents, with measured thin interface gaps. Separate exact same-frame native MAT4 adipose leaves retain tissue-specific rendering, while the primary overview uses one soft-tissue material."
    handoff={**RIGHTS,"schema":"qualia.anatomy.producer-handoff/v1","job":JOB,"assetId":ASSET,"producer":PRODUCER,
         "memberKey":"outputs/"+leaf.name,"scope":SCOPE,"openScope":model_scope,"reopenMatch":True,
         "primarySha256":n.sha(leaf),"threeViews":views,"strictHmc":pin(strict),"targetReviews":thresholds,"planeReviews":planes}
    rows=read(DISPATCH/"wave-roster.json")["rows"]
    packet=next(r for r in rows if r["job"]==JOB)
    native=examine(bundle)
    claimed={*items.values()}
    claimed.update(p for p in CANON.rglob("*") if p.is_file() and p.suffix!=".lock" and "/strict/export/" not in p.as_posix())
    pins=[pin(p) for p in sorted(claimed)]
    matching={str(Path(p["path"]).resolve()):p["sha256"] for p in pins}
    targets=check_targets(packet,handoff,native,matching,350,bundle,files,[handoff])
    checked_planes=named_planes(packet,native,handoff)
    qualification=n.write_json(CANON/"native-target-and-plane-qualification.json",{
        **RIGHTS,"pass":True,"exactNativeBundle":pin(bundle),"targets":targets,"prescribedPlanes":checked_planes})
    evidence=[proof,technical,model,members,qualification,pin(CANON/"layer-and-sphincter-proof.json"),
              pin(CANON/"native-vault-readback.json"),pin(CANON/"source-register.json"),pin(CANON/"canonical-native-topology.json"),
              pin(CANON/"left-registered-occupied-interface.json"),pin(CANON/"right-registered-occupied-interface.json")]
    previous=ROOT/"history"/"before-indexed-adipose"
    previous.mkdir(parents=True,exist_ok=True)
    for filename in ("producer-handoff.json","selection.json"):
        original=ROOT/filename
        archived=previous/filename
        if original.exists() and not archived.exists():
            copyfile(original,archived)
            pins.append(pin(archived,n.sha(original)))
    selection=n.write_json(ROOT/"selection.json",{**RIGHTS,"job":JOB,"assetId":ASSET,"producer":PRODUCER,
         "scope":SCOPE,"openScope":model_scope,"mode":"repaired","packageRoot":ROOT.as_posix(),
         "files":file_pins,"threeViews":views,"strictHmc":pin(strict),"reviewEvidence":evidence},overwrite=True)
    handoff["artifacts"]=pins+[qualification,selection]
    for p in handoff["artifacts"]:
        pin(p["path"],p["sha256"])
    final=n.write_json(ROOT/"producer-handoff.json",handoff,overwrite=True)
    print(json.dumps({"selection":selection,"handoff":final,"bundle":file_pins["bundle"],"artifactCount":len(handoff["artifacts"])}),flush=True)

if __name__=="__main__":
    finish()
