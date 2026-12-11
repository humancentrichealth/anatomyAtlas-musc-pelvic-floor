# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Author pelvic anatomy semantics and verify both sealed native vaults."""
from pathlib import Path
import json
import os
import subprocess

from author import ASSET, CAVITIES, FAT, JOB, JOINTS, PLANES, PREVIOUS, ROOT, SLUG, WALL
import native_pipeline as n

NS="https://schema.qualiadb.org/medical-atlas#"
Q="https://schema.qualiadb.org/ontology/qualia#"
FMA="http://purl.org/sig/ont/fma/fma"
UB="http://purl.obolibrary.org/obo/UBERON_"
RDFS="http://www.w3.org/2000/01/rdf-schema#label"
PREVIOUS_ID="urn:qualia:anatomy:medical-atlas:muscular:adult-reference:female-levator-ani-coccygeus-urogenital-anal-hiatus-skl2:r2"
BRIEF="C:/github/anatomy/working/medical-atlas/production-wave-80-dispatch/producer-briefs.md"
SCOPE=("Synthetic adult female pelvic diaphragm and perineal teaching preparation in registered metric coordinates. "
       "Bilateral levator relief, coccygeus, obturator internus and tendinous arch, perineal membrane, "
       "superficial and deep pouch tissue, perineal body, external urethral and anal sphincters, and intact paired ischioanal adipose.")
OPEN=("Supports illustrative anatomical relationships and registered transverse sections. The urogenital preparation "
      "shows the anterior vaginal/levator conduit, with a separate urethral sphincter sleeve. Finite local windows do not "
      "model full organ courses, innervation, active recruitment, continence pressure or donor variation. The fat-occupied "
      "fossa sections show surfaces exposed by a registered teaching removal. They do not label living ischioanal tissue as a fluid lumen.")
RIGHTS={"copyright":n.RIGHTS,"license":n.LICENSE,"licenseUrl":n.LICENSE_IRI}
AUTHORS=(n.VAULT_FMA,n.VAULT_UBERON)
PARTS=(
    ("levator-ani","Levator ani",((FMA,"19087","levator ani"),(UB,"0001326","levator ani"))),
    ("puborectalis","Puborectalis",((FMA,"19091","puborectalis"),(UB,"0011512","puborectalis"))),
    ("pubococcygeus","Pubococcygeus",((FMA,"19090","pubococcygeus"),(UB,"0011528","pubococcygeus"))),
    ("iliococcygeus","Iliococcygeus",((FMA,"19092","iliococcygeus"),(UB,"0011511","iliococcygeus"))),
    ("coccygeus","Coccygeus",((FMA,"19088","coccygeus"),(UB,"0001327","coccygeus"))),
    ("perineal-body","Perineal body",((UB,"0006654","perineal body"),)),
    ("external-urethral-sphincter","External urethral sphincter",((UB,"0004919","external urethral sphincter"),)),
    ("external-anal-sphincter","External anal sphincter",((UB,"0001367","external anal sphincter"),)),
)
for side in ("left","right"):
    PARTS+=((side+"-obturator-internus",side.title()+" obturator internus",((UB,"0011048","obturator internus"),)),)
    PARTS+=((side+"-ischioanal-adipose",side.title()+" ischioanal adipose",((UB,"0001013","adipose tissue"),)),)
HEAD=n.HEADER+f"""@prefix a: <{NS}> .
@prefix qualia: <{Q}> .
@prefix dc: <http://purl.org/dc/elements/1.1/> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
"""

def query(vault,statement):
    result=n.native(ROOT,["sparql","--vault",vault,"--query",statement,"--limit",1000,"--format","json"])
    return json.loads(result.stdout)["bindings"]

def lexical(row,key):
    return str(row[key]).split("^^",1)[0].strip('"').strip("<>").removesuffix("@en")

def source_term(base,num,wanted):
    iri=base+num
    source=AUTHORS[base==UB]
    labels=query(source,f"SELECT ?label WHERE {{ <{iri}> <{RDFS}> ?label . }}")
    names={lexical(row,"?label") for row in labels}
    exact=next((name for name in names if wanted.casefold() in name.casefold()),None)
    assert exact,(iri,wanted,names)
    return iri,exact,{"authority":str(source),"preferredLabel":exact,"requiredAnatomy":wanted,"bindings":labels}

def prepare(c):
    graph=[HEAD,f'<{ASSET}> a a:FemalePelvicFloorReference ; dc:rights "{n.RIGHTS}" ; dct:rights "{n.RIGHTS}" ; '
        f'dct:creator "Timothy Charles Holborn" ; dct:license <{n.LICENSE_IRI}> ; '
        'a:frame "metre; X patient left; Y superior; Z anterior" .',
        f"<{PREVIOUS_ID}> dct:isReplacedBy <{ASSET}> ."]
    ontology={}
    edges=[]
    for short,name,terms in PARTS:
        subject=ASSET+"#"+short
        graph.append(f'<{subject}> a a:PelvicStructure ; <{RDFS}> "{name}" .')
        for base,num,wanted in terms:
            iri,label,record=source_term(base,num,wanted)
            if iri not in ontology:
                graph.append(f'<{iri}> <{RDFS}> {json.dumps(label,ensure_ascii=False)} .')
                ontology[iri]=record
            graph.append(f"<{subject}> a:anatomicalReference <{iri}> .")
            edges.append((subject,iri,label))
    for side in ("left","right"):
        for item in ("obturator-internus","tendinous-arch","superficial-perineal-pouch","deep-perineal-pouch","ischioanal-adipose"):
            graph.append(f'<{ASSET}#{side}-{item}> a:side "{side}" .')
        adipose=ASSET+"#"+side+"-ischioanal-adipose"
        graph.append(f'<{ASSET}> a:hasNativePrimaryConstituent <{adipose}> .')
        graph.append(f'<{adipose}> a:occupiesInVivo <{CAVITIES[2]}> ; '
                     'a:nativeSurfaceOrientation "positive enclosed adipose component" ; '
                     'a:radialDepthMin 0.76 ; a:radialDepthMax 0.90 .')
    for k in CAVITIES:
        graph.append(f'<{ASSET}> a:registeredCavity <{k}> .')
        graph.append(f'<{k}> a a:RegisteredSectionTarget .')
    graph.append(f'<{CAVITIES[2]}> qualia:compartmentOccupancy "tissue-occupied-dissection-interface" ; '
                 f'a:occupant <{FAT}> ; a:nativePreparation "registered left and right adipose-only removal" .')
    for key,_,_,_ in JOINTS:
        iri=key if key.startswith("urn:") else ASSET+"#"+key
        graph.append(f'<{ASSET}> a:nativeJointNode <{iri}> .')
    for name,plane in PLANES.items():
        graph.append(f'<{ASSET}#{name}> a a:ExactReferenceCut ; a:planeABCD "{plane}" .')
    shape=HEAD+"""a:FloorShape a sh:NodeShape ; sh:targetClass a:FemalePelvicFloorReference ;
    sh:property a:ThreeTargets .
a:ThreeTargets a sh:PropertyShape ; sh:path a:registeredCavity ; sh:minCount 3 ; sh:maxCount 3 ; sh:nodeKind sh:IRI .
"""
    shex=n.HEADER+f"""PREFIX a: <{NS}>
<FemalePelvicFloorReference> {{ a:registeredCavity IRI {{3}} }}
<RegisteredSectionTarget> {{ a:nativePreparation xsd:string ? }}
""".replace("PREFIX a:", "PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>\nPREFIX a:")
    model=n.HEADER+f"""schema: yaml-ld-q42/v2
asset_id: "{ASSET}"
type: FemalePelvicFloorReference
geometry: {SLUG}.10d
field: {SLUG}.sdfb
clinicalStatus: held-pending-qualified-review
frame: {{units: metre, axes: [patient left, superior, anterior]}}
strata:
  L0: Signed sectional wall fields
  L1: Pelvic-floor native SKL2
  L2: Skeletal muscle and connective tissue
  L3: Molecular scale outside specimen
  L4: Perineal tissue preparation
  L5: Teaching anatomy context
  L6: L6QuantumPhysics
  L6QuantumPhysics: Outside specimen
rights:
  copyright: "{n.RIGHTS}"
  license: "{n.LICENSE}"
  licenseIri: "{n.LICENSE_IRI}"
"""
    n.write_text(c/"element.n3","\n".join(graph)+"\n")
    n.write_text(c/"element.shacl.ttl",shape)
    n.write_text(c/"element.shex",shex)
    n.write_text(c/"manifest.q42.yaml",model)
    n.write_text(c/"species.md",n.HEADER+f"# Female pelvic floor and perineum\n\n{SCOPE}\n\n{OPEN}\n")
    n.write_text(c/"spatial-rules.n3",HEAD+"{ ?x a:occupiesInVivo ?r . ?r a:occupant ?t . } => { ?x a:occupancyTissueType ?t . } .\n")
    reads=[]
    for name in ("element",SLUG):
        vault=c/(name+".q42")
        if not vault.exists():
            n.native(c,["compile","--source",c/"element.n3","--out",vault,"--format","n3"],c/(name+".compile.log"))
        rows=query(vault,f"SELECT ?s ?term ?label WHERE {{ ?s <{NS}anatomicalReference> ?term . ?term <{RDFS}> ?label . }}")
        assert {(lexical(row,"?s"),lexical(row,"?term"),lexical(row,"?label")) for row in rows}==set(edges)
        occ=query(vault,f"SELECT ?o WHERE {{ <{CAVITIES[2]}> <{Q}compartmentOccupancy> ?o . }}")
        assert [lexical(row,"?o") for row in occ]==["tissue-occupied-dissection-interface"]
        sides=query(vault,f"SELECT ?s ?side WHERE {{ ?s <{NS}side> ?side . }}")
        assert len(sides)==10 and all(lexical(row,"?s").split("#")[-1].startswith(lexical(row,"?side")+"-") for row in sides)
        rights=query(vault,f"SELECT ?o WHERE {{ <{ASSET}> <http://purl.org/dc/elements/1.1/rights> ?o . }}")
        assert [lexical(row,"?o") for row in rights]==[n.RIGHTS]
        constituents=query(vault,f"SELECT ?s ?d0 ?d1 WHERE {{ <{ASSET}> <{NS}hasNativePrimaryConstituent> ?s . "
                           f"?s <{NS}radialDepthMin> ?d0 . ?s <{NS}radialDepthMax> ?d1 . }}")
        assert {lexical(row,"?s") for row in constituents}=={ASSET+"#"+s+"-ischioanal-adipose" for s in ("left","right")}
        assert all(float(lexical(row,"?d0"))==.76 and float(lexical(row,"?d1"))==.90 for row in constituents)
        reads.append({"vault":n.pin(vault),"nativeOntologyEdges":rows,"laterality":sides,"occupancy":occ,"rights":rights,
                      "primaryAdiposeAndRadialStrata":constituents})
    n.write_json(c/"native-vault-readback.json",{**RIGHTS,"pass":True,"authorityTerms":ontology,"nativeReadbacks":reads})
    studies=["https://doi.org/10.1097/aog.0000000000006065","https://pmc.ncbi.nlm.nih.gov/articles/PMC2775042/",
             "https://pmc.ncbi.nlm.nih.gov/articles/PMC3353407/","https://pmc.ncbi.nlm.nih.gov/articles/PMC4086924/"]
    n.write_json(c/"source-register.json",{**RIGHTS,"previousNativeLoftLineage":n.pin(PREVIOUS),"rosterBrief":n.pin(Path(BRIEF)),
                 "anatomicLandmarksOnly":studies,"modelData":"Synthetic reference rather than subject-specific replication.",
                 "pinnedSynth":n.pin(n.SYNTH,n.SYNTH_SHA)})

def validate(c,leaf,rig):
    _,_,lo,hi=n.mesh_sections(leaf)
    values={
        "height_or_length_m":(hi[1]-lo[1],"Derived"),
        "body_mass_kg":("Unmeasured","ModelAssumption"),
        "cortical_bmd_g_cm3":("Outside the soft tissue specimen","ModelAssumption"),
        "kinematic_solver_regime":("Prescribed model state poses","ModelAssumption"),
        "joint_swing_twist_limits":([v["bounds"] for v in rig],"Derived"),
        "musculotendon_actuation_pathways":("Outside specimen","ModelAssumption"),
        "multiscale_strata_l0_l6":(["L0","L1","L2","L3","L4","L5","L6QuantumPhysics"],"Derived"),
    }
    fields=[{"name":k,"value":v,"claim_basis":b} for k,(v,b) in values.items()]
    n.write_json(c/"parameter-ledger.json",{**RIGHTS,"subjectClass":"HumanAnatomy","fields":fields})
    args={"subject_class":"HumanAnatomy","asset_10d_path":str(leaf),"fields":fields,
          "data_ttl":(c/"element.n3").read_text(encoding="utf-8"),"shapes_ttl":(c/"element.shacl.ttl").read_text(encoding="utf-8")}
    rows=(
       {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"w80-p5","version":"1"}}},
       {"jsonrpc":"2.0","method":"notifications/initialized"},
       {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"synth_validate_model","arguments":args}},
    )
    env=dict(os.environ,SYNTH_INPUT_ROOT="C:/github",SYNTH_OUTPUT_ROOT=str(ROOT))
    p=subprocess.run([n.SYNTH,"mcp"],cwd=c,env=env,input="\n".join(map(json.dumps,rows))+"\n",
                     capture_output=True,encoding="utf-8",timeout=180,check=True)
    response=next(x["result"] for line in p.stdout.splitlines() if line.startswith("{") and (x:=json.loads(line)).get("id")==2)
    doc=response.get("structuredContent") or json.loads(response["content"][0]["text"])
    assert doc["status"]=="pass" and doc["shacl_extension_validation"]["conforms"],doc
    return n.write_json(c/"native-model-validation.json",{**RIGHTS,**doc})

if __name__=="__main__":
    c=ROOT/"canonical"
    c.mkdir(exist_ok=True)
    prepare(c)
